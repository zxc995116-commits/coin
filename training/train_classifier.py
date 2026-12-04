"""訓練第二階段硬幣面額分類器（Detector + Classifier）。

YOLO 偵測器負責找出硬幣位置，這個分類器負責看放大後的硬幣細節與
相對尺寸，修正 1／5／10／50 元之間的混淆。

用法（專案根目錄）：
    .venv\\Scripts\\python.exe training\\train_classifier.py --epochs 12

輸出：
    models/coin_classifier.pt
    models/coin_classifier_metrics.json
"""

from __future__ import annotations

import argparse
import json
import math
import random
import time
from collections import Counter
from pathlib import Path
from statistics import median

import cv2
import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset
from torchvision import models
from torchvision.transforms import v2

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "taiwan_coin_final_backup" / "detection_dataset"
OUT_DIR = ROOT / "models"
CLASS_NAMES = ["1 yuan", "10 yuan", "5 yuan", "50 yuan", "coin"]
INPUT_SIZE = 160
FEATURE_COUNT = 9
IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)


def box_from_label(values: list[float], width: int, height: int) -> list[float]:
    _, cx, cy, bw, bh = values[:5]
    return [
        (cx - bw / 2) * width,
        (cy - bh / 2) * height,
        (cx + bw / 2) * width,
        (cy + bh / 2) * height,
    ]


def square_crop(image: np.ndarray, bbox: list[float], padding: float = 0.14):
    height, width = image.shape[:2]
    x1, y1, x2, y2 = bbox
    side = max(x2 - x1, y2 - y1) * (1 + padding * 2)
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    left = int(round(cx - side / 2))
    top = int(round(cy - side / 2))
    right = left + int(round(side))
    bottom = top + int(round(side))

    pad_left = max(0, -left)
    pad_top = max(0, -top)
    pad_right = max(0, right - width)
    pad_bottom = max(0, bottom - height)
    if any((pad_left, pad_top, pad_right, pad_bottom)):
        image = cv2.copyMakeBorder(
            image,
            pad_top,
            pad_bottom,
            pad_left,
            pad_right,
            cv2.BORDER_REFLECT_101,
        )
        left += pad_left
        right += pad_left
        top += pad_top
        bottom += pad_top

    crop = image[top:bottom, left:right]
    if crop.size == 0:
        crop = image
    return cv2.resize(crop, (INPUT_SIZE, INPUT_SIZE), interpolation=cv2.INTER_AREA)


def crop_features(crop: np.ndarray, diameter: float, image_diag: float, peers: list[float]):
    """尺寸、長寬比與硬幣中央區域的顏色統計。"""
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    lab = cv2.cvtColor(crop, cv2.COLOR_BGR2LAB)
    mask = np.zeros(crop.shape[:2], dtype=np.uint8)
    cv2.ellipse(
        mask,
        (crop.shape[1] // 2, crop.shape[0] // 2),
        (int(crop.shape[1] * 0.40), int(crop.shape[0] * 0.40)),
        0,
        0,
        360,
        255,
        -1,
    )
    mean_hsv = cv2.mean(hsv, mask=mask)
    mean_lab = cv2.mean(lab, mask=mask)
    peer_median = median(peers) if peers else diameter
    peer_max = max(peers) if peers else diameter
    return [
        diameter / max(image_diag, 1.0),
        diameter / max(peer_median, 1.0),
        diameter / max(peer_max, 1.0),
        (crop.shape[1] / max(crop.shape[0], 1)) - 1.0,
        mean_hsv[1] / 255.0,
        mean_hsv[2] / 255.0,
        mean_lab[0] / 255.0,
        mean_lab[1] / 255.0,
        mean_lab[2] / 255.0,
    ]


def build_split(split: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    image_dir = DATASET / split / "images"
    label_dir = DATASET / split / "labels"
    crops: list[np.ndarray] = []
    features: list[list[float]] = []
    labels: list[int] = []

    for image_path in sorted(image_dir.glob("*.jpg")):
        image = cv2.imread(str(image_path))
        if image is None:
            continue
        height, width = image.shape[:2]
        label_path = label_dir / f"{image_path.stem}.txt"
        rows = []
        if label_path.exists():
            for line in label_path.read_text(encoding="utf-8").splitlines():
                values = [float(value) for value in line.split()]
                if len(values) >= 5:
                    rows.append((int(values[0]), box_from_label(values, width, height)))
        if not rows:
            continue

        diameters = [
            math.sqrt(max(box[2] - box[0], 1.0) * max(box[3] - box[1], 1.0))
            for _, box in rows
        ]
        image_diag = math.hypot(width, height)
        for (class_id, box), diameter in zip(rows, diameters):
            crop = square_crop(image, box)
            crops.append(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
            features.append(crop_features(crop, diameter, image_diag, diameters))
            labels.append(class_id)

    return (
        np.stack(crops).astype(np.uint8),
        np.asarray(features, dtype=np.float32),
        np.asarray(labels, dtype=np.int64),
    )


class CoinCropDataset(Dataset):
    def __init__(self, images, features, labels, transform):
        self.images = images
        self.features = features
        self.labels = labels
        self.transform = transform

    def __len__(self):
        return len(self.labels)

    def __getitem__(self, index):
        image = torch.from_numpy(self.images[index]).permute(2, 0, 1)
        image = self.transform(image)
        return image, torch.from_numpy(self.features[index]), int(self.labels[index])


class CoinClassifier(nn.Module):
    def __init__(self, num_classes: int, feature_count: int):
        super().__init__()
        weights = models.ResNet18_Weights.DEFAULT
        self.backbone = models.resnet18(weights=weights)
        self.backbone.fc = nn.Identity()
        self.head = nn.Sequential(
            nn.Linear(512 + feature_count, 256),
            nn.BatchNorm1d(256),
            nn.ReLU(inplace=True),
            nn.Dropout(0.25),
            nn.Linear(256, num_classes),
        )

    def forward(self, image, features):
        embedding = self.backbone(image)
        return self.head(torch.cat([embedding, features], dim=1))


def evaluate(model, loader, device):
    model.eval()
    correct = total = 0
    confusion = np.zeros((len(CLASS_NAMES), len(CLASS_NAMES)), dtype=np.int64)
    with torch.inference_mode():
        for images, features, labels in loader:
            images = images.to(device)
            features = features.to(device)
            logits = model(images, features)
            predictions = logits.argmax(dim=1).cpu()
            for target, prediction in zip(labels, predictions.tolist()):
                confusion[target, prediction] += 1
                correct += int(target == prediction)
                total += 1
    return correct / max(total, 1), confusion


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=12)
    parser.add_argument("--batch", type=int, default=64)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--resume", action="store_true", help="從既有 checkpoint 繼續訓練")
    args = parser.parse_args()

    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("loading crops...")
    start = time.time()
    train_x, train_f, train_y = build_split("train")
    val_x, val_f, val_y = build_split("valid")
    print(
        f"train={len(train_y)} val={len(val_y)} "
        f"classes={dict(sorted(Counter(train_y.tolist()).items()))} "
        f"({time.time() - start:.0f}s)"
    )

    feature_mean = train_f.mean(axis=0)
    feature_std = train_f.std(axis=0)
    feature_std[feature_std < 1e-6] = 1.0
    train_f = (train_f - feature_mean) / feature_std
    val_f = (val_f - feature_mean) / feature_std

    train_transform = v2.Compose(
        [
            v2.RandomHorizontalFlip(),
            v2.RandomAffine(
                degrees=12,
                translate=(0.05, 0.05),
                scale=(0.90, 1.10),
                shear=5,
            ),
            v2.ColorJitter(brightness=0.35, contrast=0.35, saturation=0.25, hue=0.03),
            v2.RandomApply([v2.GaussianBlur(3)], p=0.2),
            v2.ToDtype(torch.float32, scale=True),
            v2.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
        ]
    )
    val_transform = v2.Compose(
        [
            v2.ToDtype(torch.float32, scale=True),
            v2.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
        ]
    )

    train_loader = DataLoader(
        CoinCropDataset(train_x, train_f, train_y, train_transform),
        batch_size=args.batch,
        shuffle=True,
        num_workers=0,
        drop_last=True,
    )
    val_loader = DataLoader(
        CoinCropDataset(val_x, val_f, val_y, val_transform),
        batch_size=args.batch,
        shuffle=False,
        num_workers=0,
    )

    model = CoinClassifier(len(CLASS_NAMES), FEATURE_COUNT).to(device)
    if args.resume and (OUT_DIR / "coin_classifier.pt").exists():
        checkpoint = torch.load(OUT_DIR / "coin_classifier.pt", map_location=device)
        model.load_state_dict(checkpoint["state_dict"])
        print(f"resumed from checkpoint (val_acc={checkpoint.get('val_accuracy', 0):.4f})")
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.02)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
        optimizer, T_max=args.epochs, eta_min=args.lr * 0.05
    )
    criterion = nn.CrossEntropyLoss(label_smoothing=0.05)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    best_path = OUT_DIR / "coin_classifier.pt"
    best_accuracy = 0.0
    history = []
    if args.resume and best_path.exists():
        checkpoint = torch.load(best_path, map_location="cpu")
        best_accuracy = float(checkpoint.get("val_accuracy", 0.0))
        history = list(checkpoint.get("history", []))

    for epoch in range(1, args.epochs + 1):
        model.train()
        epoch_start = time.time()
        running_loss = 0.0
        seen = 0
        for images, features, labels in train_loader:
            images = images.to(device)
            features = features.to(device)
            labels = labels.to(device)
            optimizer.zero_grad(set_to_none=True)
            logits = model(images, features)
            loss = criterion(logits, labels)
            loss.backward()
            optimizer.step()
            running_loss += float(loss.detach()) * len(labels)
            seen += len(labels)
        scheduler.step()

        accuracy, confusion = evaluate(model, val_loader, device)
        history.append({"epoch": epoch, "loss": running_loss / max(seen, 1), "val_acc": accuracy})
        print(
            f"epoch {epoch:02d}/{args.epochs} loss={running_loss / max(seen, 1):.4f} "
            f"val_acc={accuracy:.4f} ({time.time() - epoch_start:.0f}s)",
            flush=True,
        )

        if accuracy >= best_accuracy:
            best_accuracy = accuracy
            torch.save(
                {
                    "state_dict": model.state_dict(),
                    "class_names": CLASS_NAMES,
                    "input_size": INPUT_SIZE,
                    "feature_mean": feature_mean.tolist(),
                    "feature_std": feature_std.tolist(),
                    "imagenet_mean": IMAGENET_MEAN,
                    "imagenet_std": IMAGENET_STD,
                    "val_accuracy": best_accuracy,
                    "history": history,
                },
                best_path,
            )
            np.savetxt(OUT_DIR / "coin_classifier_confusion.csv", confusion, fmt="%d", delimiter=",")

    metrics = {
        "best_val_accuracy": best_accuracy,
        "train_samples": int(len(train_y)),
        "val_samples": int(len(val_y)),
        "class_names": CLASS_NAMES,
        "history": history,
        "confusion": confusion.tolist(),
    }
    (OUT_DIR / "coin_classifier_metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"saved {best_path} best_val_acc={best_accuracy:.4f}")


if __name__ == "__main__":
    main()
