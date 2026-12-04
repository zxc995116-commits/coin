"""在驗證集上量測「YOLO 偵測 + 第二階段分類器」的端到端準確率。

用法：
    .venv\\Scripts\\python.exe training\\evaluate_end_to_end.py

輸出：
    models/evaluation_summary.json
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from coin_classifier import CLASS_NAMES, CoinClassifierRunner  # noqa: E402
from training.evaluate_inference import (  # noqa: E402
    correct_one_yuan,
    evaluate,
    load_gt,
    merge_duplicates,
    parse_result,
)

DATASET = ROOT / "taiwan_coin_final_backup" / "detection_dataset"
MODEL = ROOT / "best.pt"
CLASSIFIER = ROOT / "models" / "coin_classifier.pt"


def clone(detections: list[dict]) -> list[dict]:
    return [dict(item, bbox=list(item.get("bbox") or [])) for item in detections]


def metrics(stats: Counter) -> dict:
    precision = stats["tp"] / max(stats["tp"] + stats["fp"] + stats["wrong_class"], 1)
    recall = stats["tp"] / max(stats["gt"], 1)
    class_accuracy = stats["tp"] / max(stats["tp"] + stats["wrong_class"], 1)
    f1 = 2 * precision * recall / max(precision + recall, 1e-9)
    return {
        "tp": stats["tp"],
        "fp": stats["fp"],
        "fn": stats["fn"],
        "wrong_class": stats["wrong_class"],
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "class_accuracy": round(class_accuracy, 4),
        "f1": round(f1, 4),
    }


def main() -> None:
    model = YOLO(str(MODEL))
    runner = CoinClassifierRunner(CLASSIFIER, device="cpu")
    thresholds = [0.40, 0.50, 0.55, 0.60, 0.65, 0.70, 0.80, 0.90]

    totals = {"detector": Counter(), "oracle_classifier": Counter()}
    threshold_totals = {threshold: Counter() for threshold in thresholds}
    oracle_confusion = np.zeros((len(CLASS_NAMES), len(CLASS_NAMES)), dtype=np.int64)

    image_dir = DATASET / "valid" / "images"
    label_dir = DATASET / "valid" / "labels"
    images = sorted(image_dir.glob("*.jpg"))

    for index, image_path in enumerate(images, 1):
        image = cv2.imread(str(image_path))
        if image is None:
            continue
        height, width = image.shape[:2]
        gt = load_gt(label_dir / f"{image_path.stem}.txt", width, height)

        result = model.predict(
            image, imgsz=640, conf=0.20, iou=0.45, device="cpu", verbose=False
        )[0]
        detections = correct_one_yuan(merge_duplicates(parse_result(result, 0.20)))
        totals["detector"].update(evaluate(detections, gt, 0.20))

        # 上限測試：直接使用 GT 框裁切，確認分類器本身的能力。
        oracle = [
            {
                "class_id": target["class_id"],
                "confidence": 1.0,
                "bbox": target["bbox"],
            }
            for target in gt
        ]
        oracle = runner.classify_detections(image, clone(oracle), min_confidence=0.0)
        totals["oracle_classifier"].update(evaluate(oracle, gt, 0.0))
        for target, prediction in zip(gt, oracle):
            oracle_confusion[target["class_id"], prediction["class_id"]] += 1

        # 端到端：先套用所有分類器結果，再用不同門檻決定是否採用。
        classified = runner.classify_detections(image, clone(detections), min_confidence=0.0)
        for threshold in thresholds:
            candidate = []
            for detection in classified:
                item = dict(detection)
                confidence = item.get("classifier_confidence") or 0.0
                if confidence < threshold:
                    item["class_id"] = item.get("detector_class_id", item["class_id"])
                candidate.append(item)
            threshold_totals[threshold].update(evaluate(candidate, gt, 0.20))

        if index % 50 == 0:
            print(f"[{index}/{len(images)}]", flush=True)

    summary = {
        "validation_images": len(images),
        "ground_truth_coins": totals["detector"]["gt"],
        "detector": metrics(totals["detector"]),
        "oracle_classifier": metrics(totals["oracle_classifier"]),
        "oracle_confusion": oracle_confusion.tolist(),
        "thresholds": {
            str(threshold): metrics(stats)
            for threshold, stats in threshold_totals.items()
        },
    }
    best_threshold, best_stats = max(
        summary["thresholds"].items(),
        key=lambda item: (item[1]["class_accuracy"], item[1]["f1"]),
    )
    summary["best_threshold"] = float(best_threshold)
    summary["best_threshold_metrics"] = best_stats

    (ROOT / "models" / "evaluation_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
