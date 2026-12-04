"""第二階段硬幣面額分類器（推論用）。

YOLO 偵測器找出硬幣框後，這個模組會把每枚硬幣放大，並結合相對尺寸、
顏色統計與 ResNet18 特徵，修正 1／5／10／50 元之間的混淆。
"""

from __future__ import annotations

import math
from pathlib import Path
from statistics import median

import cv2
import numpy as np
import torch
from torch import nn
from torchvision import models
from torchvision.transforms import v2

ROOT = Path(__file__).resolve().parent
DEFAULT_MODEL_PATH = ROOT / "models" / "coin_classifier.pt"
INPUT_SIZE = 160
FEATURE_COUNT = 9
CLASS_NAMES = ["1 yuan", "10 yuan", "5 yuan", "50 yuan", "coin"]


class CoinClassifier(nn.Module):
    def __init__(self, num_classes: int = 5, feature_count: int = FEATURE_COUNT):
        super().__init__()
        self.backbone = models.resnet18(weights=None)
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


def crop_features(
    crop: np.ndarray,
    diameter: float,
    image_diag: float,
    peers: list[float],
) -> list[float]:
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


def bbox_diameter(bbox: list[float]) -> float:
    return math.sqrt(
        max(bbox[2] - bbox[0], 1.0) * max(bbox[3] - bbox[1], 1.0)
    )


class CoinClassifierRunner:
    """載入 checkpoint，對偵測框批次推論面額。"""

    def __init__(self, model_path: Path | str = DEFAULT_MODEL_PATH, device: str = "cpu"):
        checkpoint = torch.load(model_path, map_location=device)
        self.device = torch.device(device)
        self.class_names = checkpoint.get("class_names", CLASS_NAMES)
        self.input_size = int(checkpoint.get("input_size", INPUT_SIZE))
        self.feature_mean = np.asarray(checkpoint["feature_mean"], dtype=np.float32)
        self.feature_std = np.asarray(checkpoint["feature_std"], dtype=np.float32)
        self.imagenet_mean = tuple(checkpoint.get("imagenet_mean", (0.485, 0.456, 0.406)))
        self.imagenet_std = tuple(checkpoint.get("imagenet_std", (0.229, 0.224, 0.225)))
        self.val_accuracy = float(checkpoint.get("val_accuracy", 0.0))

        self.model = CoinClassifier(
            num_classes=len(self.class_names),
            feature_count=len(self.feature_mean),
        )
        self.model.load_state_dict(checkpoint["state_dict"])
        self.model.to(self.device).eval()
        self.transform = v2.Compose(
            [
                v2.ToDtype(torch.float32, scale=True),
                v2.Normalize(mean=self.imagenet_mean, std=self.imagenet_std),
            ]
        )

    @torch.inference_mode()
    def classify_detections(
        self,
        image: np.ndarray,
        detections: list[dict],
        min_confidence: float = 0.55,
    ) -> list[dict]:
        targets = [item for item in detections if item.get("bbox")]
        if not targets:
            return detections

        height, width = image.shape[:2]
        image_diag = math.hypot(width, height)
        diameters = [bbox_diameter(item["bbox"]) for item in targets]

        crops = []
        features = []
        for detection, diameter in zip(targets, diameters):
            crop = square_crop(image, detection["bbox"])
            crops.append(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
            features.append(crop_features(crop, diameter, image_diag, diameters))

        tensor = torch.from_numpy(np.stack(crops)).permute(0, 3, 1, 2)
        tensor = self.transform(tensor).to(self.device)
        feature_tensor = torch.from_numpy(
            (np.asarray(features, dtype=np.float32) - self.feature_mean)
            / self.feature_std
        ).to(self.device)

        probabilities = torch.softmax(self.model(tensor, feature_tensor), dim=1)
        confidences, indexes = probabilities.max(dim=1)
        confidences = confidences.cpu().tolist()
        indexes = indexes.cpu().tolist()

        for detection, class_id, confidence in zip(targets, indexes, confidences):
            detection["classifier_confidence"] = round(float(confidence), 4)
            if confidence < min_confidence:
                continue
            detection["detector_class_name"] = detection.get("class_name")
            detection["detector_class_id"] = detection.get("class_id")
            detection["class_name"] = self.class_names[class_id]
            detection["class_id"] = class_id
            detection["classifier_applied"] = True

        return detections
