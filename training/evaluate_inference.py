"""在驗證集上比較不同推論設定的召回率、精確率與面額正確率。

用法（專案根目錄）：
    .venv\\Scripts\\python.exe training\\evaluate_inference.py --limit 120

此腳本只讀取資料集，不會修改模型或資料庫。
"""

from __future__ import annotations

import argparse
import math
import time
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

import cv2
import numpy as np
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "taiwan_coin_final_backup" / "detection_dataset"
MODEL = ROOT / "best.pt"
CLASS_NAMES = ["1 yuan", "10 yuan", "5 yuan", "50 yuan", "coin"]


def load_gt(label_path: Path, width: int, height: int) -> list[dict]:
    rows = []
    if not label_path.exists():
        return rows
    for line in label_path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) < 5:
            continue
        cls, cx, cy, bw, bh = (float(value) for value in parts[:5])
        rows.append(
            {
                "class_id": int(cls),
                "bbox": [
                    (cx - bw / 2) * width,
                    (cy - bh / 2) * height,
                    (cx + bw / 2) * width,
                    (cy + bh / 2) * height,
                ],
            }
        )
    return rows


def iou(a, b) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    inter = max(ix2 - ix1, 0.0) * max(iy2 - iy1, 0.0)
    union = (ax2 - ax1) * (ay2 - ay1) + (bx2 - bx1) * (by2 - by1) - inter
    return inter / union if union > 0 else 0.0


def bbox_size(box) -> float:
    return math.sqrt(max(box[2] - box[0], 1.0) * max(box[3] - box[1], 1.0))


def merge_duplicates(detections: list[dict], threshold: float = 0.60) -> list[dict]:
    """合併同一枚硬幣的重複框；跨類別時用同類硬幣尺寸投票。"""
    ordered = sorted(detections, key=lambda item: item["confidence"], reverse=True)
    kept: list[dict] = []
    for candidate in ordered:
        duplicate_index = next(
            (
                index
                for index, existing in enumerate(kept)
                if iou(candidate["bbox"], existing["bbox"]) >= threshold
            ),
            None,
        )
        if duplicate_index is None:
            kept.append(candidate)
            continue

        duplicate = kept[duplicate_index]
        if duplicate["class_id"] == candidate["class_id"]:
            continue

        peers = [item for item in detections if item is not candidate and item is not duplicate]
        scores: dict[int, float] = {}
        for option in (candidate, duplicate):
            peer_sizes = [
                bbox_size(item["bbox"])
                for item in peers
                if item["class_id"] == option["class_id"]
                and item["confidence"] >= 0.75
            ]
            if peer_sizes:
                peer_median = median(peer_sizes)
                scores[option["class_id"]] = abs(
                    bbox_size(option["bbox"]) - peer_median
                ) / peer_median

        if scores:
            best_class = min(scores, key=scores.get)
            if scores[best_class] <= 0.25:
                kept[duplicate_index] = (
                    duplicate if duplicate["class_id"] == best_class else candidate
                )
    return kept


def correct_one_yuan(detections: list[dict]) -> list[dict]:
    for detection in detections:
        if detection["class_id"] != 0:
            continue
        if not (0.50 <= detection["confidence"] <= 0.95):
            continue
        others = [
            item
            for item in detections
            if item is not detection and item["confidence"] >= 0.50
        ]
        one_sizes = [bbox_size(item["bbox"]) for item in others if item["class_id"] == 0]
        ten_sizes = [bbox_size(item["bbox"]) for item in others if item["class_id"] == 1]
        if not ten_sizes:
            continue
        one_median = median(one_sizes) if one_sizes else None
        ten_median = median(ten_sizes)
        size = bbox_size(detection["bbox"])
        ten_error = abs(size - ten_median) / ten_median
        one_error = abs(size - one_median) / one_median if one_median else None
        if ten_error <= 0.12 and (one_error is None or ten_error < one_error * 0.7):
            detection["class_id"] = 1
    return detections


def parse_result(result, min_conf: float) -> list[dict]:
    detections = []
    boxes = result.boxes
    if boxes is None:
        return detections
    for box in boxes:
        confidence = float(box.conf[0].item())
        if confidence < min_conf:
            continue
        detections.append(
            {
                "class_id": int(box.cls[0].item()),
                "confidence": confidence,
                "bbox": [float(value) for value in box.xyxy[0].tolist()],
            }
        )
    return detections


def fuse_passes(passes: list[list[dict]], iou_threshold: float = 0.55) -> list[dict]:
    """以信心分數加權，融合多尺度／增強影像的偵測結果。"""
    flat = sorted(
        (dict(item) for chunk in passes for item in chunk),
        key=lambda item: item["confidence"],
        reverse=True,
    )
    clusters: list[list[dict]] = []
    for item in flat:
        for cluster in clusters:
            if iou(item["bbox"], cluster[0]["bbox"]) >= iou_threshold:
                cluster.append(item)
                break
        else:
            clusters.append([item])

    fused = []
    for cluster in clusters:
        weight = sum(item["confidence"] for item in cluster)
        boxes = np.array([item["bbox"] for item in cluster], dtype=float)
        confs = np.array([item["confidence"] for item in cluster], dtype=float)
        bbox = (boxes * confs[:, None]).sum(axis=0) / confs.sum()
        class_votes: dict[int, float] = defaultdict(float)
        for item in cluster:
            class_votes[item["class_id"]] += item["confidence"]
        class_id = max(class_votes, key=class_votes.get)
        fused.append(
            {
                "class_id": class_id,
                "confidence": min(0.99, weight / len(cluster) * (1 + 0.05 * (len(cluster) - 1))),
                "bbox": bbox.tolist(),
            }
        )
    return fused


def enhance_low_light(image: np.ndarray) -> np.ndarray:
    """只針對偏暗／低對比圖片做 CLAHE + gamma，避免正常圖片被過度處理。"""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    if gray.mean() >= 105 and gray.std() >= 45:
        return image

    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
    l_channel, a_channel, b_channel = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
    l_channel = clahe.apply(l_channel)

    mean = float(l_channel.mean()) / 255.0
    gamma = max(0.65, min(1.35, math.log(0.5) / math.log(max(mean, 0.05))))
    table = np.array(
        [((value / 255.0) ** gamma) * 255 for value in range(256)], dtype=np.uint8
    )
    l_channel = cv2.LUT(l_channel, table)
    return cv2.cvtColor(cv2.merge([l_channel, a_channel, b_channel]), cv2.COLOR_LAB2BGR)


def predict_variant(model, image, variant: str, conf: float) -> list[dict]:
    if variant in {"baseline", "lowconf"}:
        result = model.predict(image, imgsz=640, conf=conf, iou=0.45, device="cpu", verbose=False)[0]
        return parse_result(result, conf)

    if variant.startswith("img"):
        size = int(variant[3:])
        result = model.predict(
            image, imgsz=size, conf=conf, iou=0.5, device="cpu", verbose=False
        )[0]
        return parse_result(result, conf)

    if variant.startswith("nms"):
        nms_iou = int(variant[3:]) / 100
        result = model.predict(
            image, imgsz=640, conf=conf, iou=nms_iou, device="cpu", verbose=False
        )[0]
        return parse_result(result, conf)

    if variant.startswith("tta"):
        size = int(variant[3:] or 640)
        result = model.predict(
            image,
            imgsz=size,
            conf=conf,
            iou=0.5,
            augment=True,
            device="cpu",
            verbose=False,
        )[0]
        return parse_result(result, conf)

    if variant == "multiscale":
        passes = []
        for size in (640, 960):
            result = model.predict(image, imgsz=size, conf=conf, iou=0.5, device="cpu", verbose=False)[0]
            passes.append(parse_result(result, conf))
        return fuse_passes(passes)

    if variant == "enhanced":
        passes = []
        for source in (image, enhance_low_light(image)):
            result = model.predict(source, imgsz=640, conf=conf, iou=0.45, device="cpu", verbose=False)[0]
            passes.append(parse_result(result, conf))
        return fuse_passes(passes)

    if variant == "full":
        passes = []
        enhanced = enhance_low_light(image)
        for source in (image, enhanced):
            for size in (640, 960):
                result = model.predict(
                    source,
                    imgsz=size,
                    conf=conf,
                    iou=0.5,
                    device="cpu",
                    verbose=False,
                )[0]
                passes.append(parse_result(result, conf))
        return fuse_passes(passes)

    raise ValueError(variant)


def evaluate(detections: list[dict], gt: list[dict], min_conf: float) -> Counter:
    stats = Counter()
    detections = sorted(detections, key=lambda item: item["confidence"], reverse=True)
    remaining = list(gt)
    for detection in detections:
        if detection["confidence"] < min_conf:
            continue
        best = None
        best_index = -1
        for index, target in enumerate(remaining):
            overlap = iou(detection["bbox"], target["bbox"])
            if overlap >= 0.5 and (best is None or overlap > best):
                best, best_index = overlap, index
        if best_index < 0:
            stats["fp"] += 1
            continue
        target = remaining.pop(best_index)
        if target["class_id"] == detection["class_id"]:
            stats["tp"] += 1
        else:
            stats["wrong_class"] += 1
            stats["localization_tp"] += 1
    stats["fn"] = len(remaining)
    stats["gt"] = len(gt)
    return stats


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0, help="只跑前 N 張，0 表示全部")
    parser.add_argument("--conf", type=float, default=0.20)
    parser.add_argument(
        "--variants",
        default="baseline,lowconf,multiscale,enhanced,tta,full",
        help="逗號分隔的比較項目",
    )
    args = parser.parse_args()

    image_dir = DATASET / "valid" / "images"
    label_dir = DATASET / "valid" / "labels"
    images = sorted(image_dir.glob("*.jpg"))
    if args.limit:
        images = images[: args.limit]

    model = YOLO(str(MODEL))
    variants = [item.strip() for item in args.variants.split(",") if item.strip()]
    totals = {variant: Counter() for variant in variants}

    start = time.time()
    for index, image_path in enumerate(images, 1):
        image = cv2.imread(str(image_path))
        if image is None:
            continue
        grouped: dict[str, list[dict]] = {}
        for variant in variants:
            detections = predict_variant(model, image, variant, args.conf)
            detections = correct_one_yuan(merge_duplicates(detections))
            grouped[variant] = detections

        height, width = image.shape[:2]
        gt = load_gt(label_dir / f"{image_path.stem}.txt", width, height)
        for variant, detections in grouped.items():
            totals[variant].update(evaluate(detections, gt, args.conf))

        if index % 20 == 0:
            elapsed = time.time() - start
            print(f"[{index}/{len(images)}] {elapsed:.0f}s", flush=True)

    print(f"\n驗證圖片：{len(images)} 張，conf={args.conf}")
    header = f"{'variant':<12}{'TP':>6}{'FP':>6}{'FN':>6}{'wrong':>7}{'precision':>11}{'recall':>9}{'class_acc':>11}{'F1':>8}"
    print(header)
    print("-" * len(header))
    for variant in variants:
        stats = totals[variant]
        precision = stats["tp"] / max(stats["tp"] + stats["fp"] + stats["wrong_class"], 1)
        recall = stats["tp"] / max(stats["gt"], 1)
        class_acc = stats["tp"] / max(stats["tp"] + stats["wrong_class"], 1)
        f1 = 2 * precision * recall / max(precision + recall, 1e-9)
        print(
            f"{variant:<12}{stats['tp']:>6}{stats['fp']:>6}{stats['fn']:>6}"
            f"{stats['wrong_class']:>7}{precision:>11.3f}{recall:>9.3f}"
            f"{class_acc:>11.3f}{f1:>8.3f}"
        )


if __name__ == "__main__":
    main()
