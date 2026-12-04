"""台幣硬幣 AI 智慧辨識與計數系統 - Flask 後端。

模型只在程式啟動時載入一次；上傳後執行 YOLO 偵測，必要時再做低光源
二次推論，最後由 ResNet18 面額分類器校正面額。金額統計完全在後端完成。
"""

from __future__ import annotations

import json
import math
import os
import sqlite3
import threading
import uuid
from collections import Counter
from contextlib import closing
from pathlib import Path
from statistics import median

import cv2
import numpy as np
from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from PIL import Image, UnidentifiedImageError
from ultralytics import YOLO
from werkzeug.utils import secure_filename

from coin_classifier import CoinClassifierRunner
from config import (
    ALLOWED_EXTENSIONS,
    CLASS_CONFIG,
    CLASSIFIER_ENABLED,
    CLASSIFIER_MIN_CONFIDENCE,
    CLASSIFIER_PATH,
    CONFIDENCE_THRESHOLD,
    DB_PATH,
    DEVICE,
    DUPLICATE_IOU_THRESHOLD,
    IOU_THRESHOLD,
    KNOWN_CLASS_NAMES,
    LOW_LIGHT_ENHANCEMENT,
    LOW_LIGHT_MEAN_THRESHOLD,
    LOW_LIGHT_STD_THRESHOLD,
    MAX_CONTENT_LENGTH,
    MODEL_PATH,
    ORIGINAL_DIR,
    ORIGINAL_REL_DIR,
    RESULT_DIR,
    RESULT_REL_DIR,
    SIZE_CORRECTION_MAX_CONFIDENCE,
    SIZE_CORRECTION_MIN_CONFIDENCE,
    SIZE_CORRECTION_RATIO,
    STATS_ORDER,
)

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "taiwan-coin-ai-local-secret")
app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH

# YOLO 推論不是執行緒安全，用鎖避免同時請求互相干擾。
INFERENCE_LOCK = threading.Lock()

# ---------------------------------------------------------------------------
# 模型載入：整個 Flask 行程只載入一次
# ---------------------------------------------------------------------------
MODEL_ERROR: str | None = None
try:
    yolo_model = YOLO(str(MODEL_PATH))
except Exception as exc:  # 模型遺漏或損毀時，網站仍可啟動並顯示錯誤提示
    yolo_model = None
    MODEL_ERROR = str(exc)

# 類別名稱 -> model.names 的 class id（手動修正時用來補回 class_id）
MODEL_CLASS_IDS = {
    name: class_id for class_id, name in (yolo_model.names.items() if yolo_model else [])
}

# 第二階段面額分類器：檔案不存在或載入失敗時，自動退回純 YOLO 結果。
CLASSIFIER_ERROR: str | None = None
classifier_runner: CoinClassifierRunner | None = None
if CLASSIFIER_ENABLED and CLASSIFIER_PATH.exists():
    try:
        classifier_runner = CoinClassifierRunner(CLASSIFIER_PATH, device=DEVICE)
    except Exception as exc:
        CLASSIFIER_ERROR = str(exc)
elif CLASSIFIER_ENABLED:
    CLASSIFIER_ERROR = f"找不到分類器檔案：{CLASSIFIER_PATH}"


# ---------------------------------------------------------------------------
# 資料庫
# ---------------------------------------------------------------------------
def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    ORIGINAL_DIR.mkdir(parents=True, exist_ok=True)
    RESULT_DIR.mkdir(parents=True, exist_ok=True)
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with closing(get_db()) as conn, conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS predictions (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at      TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
                original_image  TEXT    NOT NULL,
                result_image    TEXT    NOT NULL,
                count_1         INTEGER NOT NULL DEFAULT 0,
                count_5         INTEGER NOT NULL DEFAULT 0,
                count_10        INTEGER NOT NULL DEFAULT 0,
                count_50        INTEGER NOT NULL DEFAULT 0,
                count_other     INTEGER NOT NULL DEFAULT 0,
                total_coins     INTEGER NOT NULL DEFAULT 0,
                total_amount    INTEGER NOT NULL DEFAULT 0,
                detections_json TEXT    NOT NULL DEFAULT '[]'
            )
            """
        )


init_db()


# ---------------------------------------------------------------------------
# 工具函式
# ---------------------------------------------------------------------------
def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def validate_upload(file_storage) -> str:
    """檢查上傳檔案，回傳安全的副檔名；失敗時拋出 ValueError。"""
    filename = secure_filename(file_storage.filename or "")
    if not filename or not allowed_file(filename):
        raise ValueError("僅支援 JPG、JPEG、PNG 格式的圖片。")

    file_storage.stream.seek(0, os.SEEK_END)
    size = file_storage.stream.tell()
    file_storage.stream.seek(0)

    if size == 0:
        raise ValueError("上傳的檔案是空的，請重新選擇圖片。")
    if size > MAX_CONTENT_LENGTH:
        raise ValueError("圖片檔案過大，上限為 10 MB。")

    try:
        with Image.open(file_storage.stream) as image:
            image.verify()
            image_format = (image.format or "").lower()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValueError("無法讀取圖片內容，請確認檔案是有效的 JPG 或 PNG。") from exc

    if image_format not in {"jpeg", "png"}:
        raise ValueError("圖片格式不正確，請上傳 JPG、JPEG 或 PNG。")

    file_storage.stream.seek(0)
    return filename.rsplit(".", 1)[1].lower()


def class_setting(class_name: str) -> dict:
    return CLASS_CONFIG.get(
        class_name,
        {"label": class_name, "value": 0, "color": "#6c757d"},
    )


def parse_detections(result, names: dict) -> list[dict]:
    """把 YOLO 結果轉成可存入資料庫的 list。"""
    detections: list[dict] = []
    boxes = result.boxes

    if boxes is None or len(boxes) == 0:
        return detections

    for box in boxes:
        class_id = int(box.cls[0].item())
        class_name = names.get(class_id, str(class_id))
        setting = class_setting(class_name)
        x1, y1, x2, y2 = (float(value) for value in box.xyxy[0].tolist())

        detections.append(
            {
                "class_id": class_id,
                "class_name": class_name,
                "label": setting["label"],
                "value": setting["value"],
                "confidence": round(float(box.conf[0].item()), 4),
                "bbox": [round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)],
                "source": "model",
            }
        )

    return detections


def make_detection(
    class_name: str,
    *,
    bbox: list | None = None,
    confidence: float | None = None,
    source: str = "manual",
) -> dict:
    """建立一筆偵測資料，供手動修正或後處理使用。"""
    setting = class_setting(class_name)
    return {
        "class_id": MODEL_CLASS_IDS.get(class_name, -1),
        "class_name": class_name,
        "label": setting["label"],
        "value": setting["value"],
        "confidence": round(confidence, 4) if confidence is not None else None,
        "bbox": bbox or [],
        "source": source,
    }


def bbox_size(detection: dict) -> float:
    """以 bounding box 的等效直徑估算硬幣大小。"""
    x1, y1, x2, y2 = detection["bbox"]
    return math.sqrt(max(x2 - x1, 1.0) * max(y2 - y1, 1.0))


def bbox_iou(first: dict, second: dict) -> float:
    ax1, ay1, ax2, ay2 = first["bbox"]
    bx1, by1, bx2, by2 = second["bbox"]

    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    intersection = max(ix2 - ix1, 0.0) * max(iy2 - iy1, 0.0)
    union = (ax2 - ax1) * (ay2 - ay1) + (bx2 - bx1) * (by2 - by1) - intersection
    return intersection / union if union > 0 else 0.0


def merge_duplicate_detections(
    detections: list[dict],
    iou_threshold: float = DUPLICATE_IOU_THRESHOLD,
) -> list[dict]:
    """合併同一枚硬幣的重複框。

    YOLO 的 NMS 預設以類別為單位，因此同一枚硬幣可能同時出現
    「1 yuan」與「10 yuan」兩個框。這裡以 IoU 找出重複框，並優先保留
    尺寸與其他同類硬幣較一致的那一個。
    """
    ordered = sorted(
        (item for item in detections if item.get("bbox")),
        key=lambda item: item.get("confidence") or 0.0,
        reverse=True,
    )
    kept: list[dict] = []

    for candidate in ordered:
        duplicate_index = next(
            (
                index
                for index, existing in enumerate(kept)
                if bbox_iou(candidate, existing) >= iou_threshold
            ),
            None,
        )
        if duplicate_index is None:
            kept.append(candidate)
            continue

        duplicate = kept[duplicate_index]
        if duplicate["class_name"] == candidate["class_name"]:
            continue  # 同類重複框保留信心分數較高者

        peers = [item for item in detections if item is not candidate and item is not duplicate]
        scores: dict[str, float] = {}
        for option in (candidate, duplicate):
            peer_sizes = [
                bbox_size(item)
                for item in peers
                if item.get("bbox")
                and item["class_name"] == option["class_name"]
                and (item.get("confidence") or 0.0) >= 0.75
            ]
            if peer_sizes:
                peer_median = median(peer_sizes)
                scores[option["class_name"]] = (
                    abs(bbox_size(option) - peer_median) / peer_median
                )

        if scores:
            best_class = min(scores, key=scores.get)
            if scores[best_class] <= 0.25:
                kept[duplicate_index] = (
                    duplicate if duplicate["class_name"] == best_class else candidate
                )
                continue

        # 沒有足夠的同類尺寸參考時，保留信心分數較高者（已在 kept 中）。

    # 沒有 bbox 的手動資料原樣保留。
    kept.extend(item for item in detections if not item.get("bbox"))
    return kept


def correct_one_yuan_size(
    detections: list[dict],
    ratio: float = SIZE_CORRECTION_RATIO,
    min_confidence: float = SIZE_CORRECTION_MIN_CONFIDENCE,
    max_confidence: float = SIZE_CORRECTION_MAX_CONFIDENCE,
) -> list[dict]:
    """把明顯過大的「1 元」修正為「10 元」。

    10 元硬幣直徑約為 1 元的 1.3 倍。若畫面中已有高信心的 10 元硬幣，
    而某個 1 元框的尺寸與 10 元框相差在 ratio 以內，通常代表模型把
    10 元誤判成 1 元。此規則只做 1 元 -> 10 元的單向修正，避免來回誤改。

    門檻涵蓋中等至低信心：YOLO 對大 10 元誤判為 1 元時信心可能只有 ~0.55，
    仍由「尺寸明顯偏大」來判定，避免用信心粗略切割。
    """
    for detection in detections:
        if detection["class_name"] != "1 yuan" or not detection.get("bbox"):
            continue

        confidence = detection.get("confidence")
        if confidence is not None and not (
            min_confidence <= confidence <= max_confidence
        ):
            continue

        others = [
            item
            for item in detections
            if item is not detection
            and item.get("bbox")
            and (item.get("confidence") or 0.0) >= 0.8
        ]
        one_sizes = [bbox_size(item) for item in others if item["class_name"] == "1 yuan"]
        ten_sizes = [bbox_size(item) for item in others if item["class_name"] == "10 yuan"]
        if not ten_sizes:
            continue

        one_median = median(one_sizes) if one_sizes else None
        ten_median = median(ten_sizes)
        size = bbox_size(detection)
        ten_error = abs(size - ten_median) / ten_median
        one_error = abs(size - one_median) / one_median if one_median else None

        if ten_error <= ratio and (one_error is None or ten_error < one_error * 0.7):
            detection.update(
                make_detection(
                    "10 yuan",
                    bbox=detection["bbox"],
                    confidence=detection.get("confidence"),
                    source=detection.get("source", "model"),
                )
            )

    return detections


def size_reference(
    detections: list[dict], class_name: str
) -> float | None:
    """取得某面額的參考尺寸中位數。

    只採用「YOLO 與最終面額一致」的硬幣，避免把分類器剛改錯的硬幣
    也當成參考尺寸，造成錯誤互相強化。
    """
    sizes = [
        bbox_size(item)
        for item in detections
        if item.get("bbox")
        and item["class_name"] == class_name
        and item.get("detector_class_name") in (None, class_name)
        and (item.get("confidence") or 0.0) >= SIZE_CORRECTION_MIN_CONFIDENCE
    ]
    return median(sizes) if sizes else None


def reconcile_classifier_conflicts(
    detections: list[dict],
    ratio: float = SIZE_CORRECTION_RATIO,
) -> list[dict]:
    """分類器把 1 元／10 元互改時，用尺寸做最後仲裁。

    第二階段分類器偶爾會把 10 元誤判成 1 元（即使信心高達 0.87）。
    由於 10 元直徑約為 1 元的 1.3 倍，若同畫面已有可信任的同面額硬幣，
    且尺寸明確支持 YOLO 的原始面額，就改回 YOLO 的判定。
    """
    references = {
        name: size_reference(detections, name) for name in ("1 yuan", "10 yuan")
    }

    for detection in detections:
        detector_name = detection.get("detector_class_name")
        current_name = detection["class_name"]
        if (
            detector_name not in ("1 yuan", "10 yuan")
            or current_name == detector_name
            or current_name not in ("1 yuan", "10 yuan")
            or not detection.get("bbox")
        ):
            continue

        detector_reference = references.get(detector_name)
        if detector_reference is None:
            continue

        size = bbox_size(detection)
        detector_error = abs(size - detector_reference) / detector_reference
        if detector_error > ratio:
            continue

        current_reference = references.get(current_name)
        if current_reference is not None:
            current_error = abs(size - current_reference) / current_reference
            if detector_error >= current_error * 0.7:
                continue

        detection.update(
            make_detection(
                detector_name,
                bbox=detection["bbox"],
                confidence=detection.get("confidence"),
                source=detection.get("source", "model"),
            )
        )

    return detections


def apply_post_processing(detections: list[dict]) -> list[dict]:
    return correct_one_yuan_size(merge_duplicate_detections(detections))


def relabel_detections(detections: list[dict]) -> list[dict]:
    """面額被後處理或分類器改寫後，同步更新顯示名稱與金額。"""
    for detection in detections:
        setting = class_setting(detection["class_name"])
        detection["label"] = setting["label"]
        detection["value"] = setting["value"]
        if detection.get("class_id", -1) < 0:
            detection["class_id"] = MODEL_CLASS_IDS.get(detection["class_name"], -1)
    return detections


def enhance_low_light_image(image: np.ndarray) -> tuple[np.ndarray, bool]:
    """偏暗或低對比時套用 CLAHE + gamma；正常照片原樣回傳。"""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    if (
        gray.mean() >= LOW_LIGHT_MEAN_THRESHOLD
        and gray.std() >= LOW_LIGHT_STD_THRESHOLD
    ):
        return image, False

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
    enhanced = cv2.cvtColor(
        cv2.merge([l_channel, a_channel, b_channel]), cv2.COLOR_LAB2BGR
    )
    return enhanced, True


def apply_classifier(image: np.ndarray, detections: list[dict]) -> list[dict]:
    """用放大後的硬幣裁切與尺寸／顏色特徵修正面額混淆。"""
    if classifier_runner is None or not detections:
        return relabel_detections(detections)

    try:
        classifier_runner.classify_detections(
            image,
            detections,
            min_confidence=CLASSIFIER_MIN_CONFIDENCE,
        )
    except Exception:
        app.logger.exception("第二階段分類器推論失敗，改用 YOLO 面額")
    return relabel_detections(detections)


def hex_to_bgr(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    red, green, blue = (int(value[index : index + 2], 16) for index in (0, 2, 4))
    return blue, green, red


def draw_detections(source_path: Path, output_path: Path, detections: list[dict]) -> bool:
    """把（可能已調整的）偵測框重新畫回原圖。"""
    image = cv2.imread(str(source_path))
    if image is None:
        return False

    for detection in detections:
        bbox = detection.get("bbox") or []
        if len(bbox) != 4:
            continue

        x1, y1, x2, y2 = (int(round(value)) for value in bbox)
        color = hex_to_bgr(class_setting(detection["class_name"])["color"])
        cv2.rectangle(image, (x1, y1), (x2, y2), color, 2)

        text = detection["class_name"]
        confidence = detection.get("confidence")
        if confidence is not None:
            text += f" {confidence:.2f}"

        (text_width, text_height), baseline = cv2.getTextSize(
            text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2
        )
        label_top = max(0, y1 - text_height - baseline - 4)
        cv2.rectangle(
            image,
            (x1, label_top),
            (x1 + text_width + 6, label_top + text_height + baseline + 4),
            color,
            -1,
        )
        cv2.putText(
            image,
            text,
            (x1 + 3, label_top + text_height + 1),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )

    return bool(cv2.imwrite(str(output_path), image))


def build_stats(detections: list[dict]) -> list[dict]:
    """統計各面額數量與小計；未知類別追加在後面。"""
    counts = Counter(item["class_name"] for item in detections)
    stats: list[dict] = []
    seen: set[str] = set()

    for class_name in STATS_ORDER:
        setting = class_setting(class_name)
        count = counts.get(class_name, 0)
        stats.append(
            {
                "class_name": class_name,
                "label": setting["label"],
                "value": setting["value"],
                "color": setting["color"],
                "count": count,
                "subtotal": count * setting["value"],
            }
        )
        seen.add(class_name)

    for class_name, count in counts.items():
        if class_name in seen:
            continue
        setting = class_setting(class_name)
        stats.append(
            {
                "class_name": class_name,
                "label": setting["label"],
                "value": setting["value"],
                "color": setting["color"],
                "count": count,
                "subtotal": count * setting["value"],
            }
        )

    return stats


def count_columns(detections: list[dict]) -> dict:
    counts = Counter(item["class_name"] for item in detections)
    return {
        "count_1": counts.get("1 yuan", 0),
        "count_5": counts.get("5 yuan", 0),
        "count_10": counts.get("10 yuan", 0),
        "count_50": counts.get("50 yuan", 0),
        "count_other": sum(
            count
            for name, count in counts.items()
            if name not in KNOWN_CLASS_NAMES
        ),
    }


def fetch_record(record_id: int) -> dict | None:
    with closing(get_db()) as conn:
        row = conn.execute(
            "SELECT * FROM predictions WHERE id = ?", (record_id,)
        ).fetchone()

    if row is None:
        return None

    record = dict(row)
    try:
        record["detections"] = json.loads(record.get("detections_json") or "[]")
    except (json.JSONDecodeError, TypeError):
        record["detections"] = []
    record["stats"] = build_stats(record["detections"])
    return record


# ---------------------------------------------------------------------------
# Jinja 全域設定
# ---------------------------------------------------------------------------
@app.context_processor
def inject_system_info():
    names = yolo_model.names if yolo_model is not None else {}
    return {
        "model_ready": yolo_model is not None,
        "model_error": MODEL_ERROR,
        "model_names": names,
        "classifier_ready": classifier_runner is not None,
        "classifier_error": CLASSIFIER_ERROR,
        "classifier_accuracy": (
            classifier_runner.val_accuracy if classifier_runner is not None else None
        ),
        "class_options": [
            {
                "class_name": name,
                "label": class_setting(name)["label"],
                "value": class_setting(name)["value"],
                "color": class_setting(name)["color"],
            }
            for name in STATS_ORDER
        ],
    }


@app.template_filter("money")
def money_filter(value) -> str:
    return f"NT${int(value or 0):,}"


# ---------------------------------------------------------------------------
# 路由
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


@app.post("/predict")
def predict():
    if yolo_model is None:
        flash(f"AI 模型尚未載入成功：{MODEL_ERROR}", "danger")
        return redirect(url_for("index"))

    uploaded = request.files.get("image")
    if uploaded is None or uploaded.filename == "":
        flash("請先選擇一張硬幣圖片。", "warning")
        return redirect(url_for("index"))

    try:
        extension = validate_upload(uploaded)
    except ValueError as exc:
        flash(str(exc), "warning")
        return redirect(url_for("index"))

    filename = f"{uuid.uuid4().hex}.{extension}"
    original_path = ORIGINAL_DIR / filename
    result_path = RESULT_DIR / filename
    original_rel = (ORIGINAL_REL_DIR / filename).as_posix()
    result_rel = (RESULT_REL_DIR / filename).as_posix()

    uploaded.stream.seek(0)
    uploaded.save(original_path)

    try:
        image = cv2.imread(str(original_path))
        if image is None:
            raise RuntimeError("無法讀取上傳的圖片內容。")

        with INFERENCE_LOCK:
            passes: list[dict] = []
            result = yolo_model.predict(
                source=image,
                conf=CONFIDENCE_THRESHOLD,
                iou=IOU_THRESHOLD,
                device=DEVICE,
                verbose=False,
            )[0]
            passes.extend(parse_detections(result, yolo_model.names))

            if LOW_LIGHT_ENHANCEMENT:
                enhanced, changed = enhance_low_light_image(image)
                if changed:
                    enhanced_result = yolo_model.predict(
                        source=enhanced,
                        conf=CONFIDENCE_THRESHOLD,
                        iou=IOU_THRESHOLD,
                        device=DEVICE,
                        verbose=False,
                    )[0]
                    passes.extend(parse_detections(enhanced_result, yolo_model.names))

        detections = apply_post_processing(passes)
        detections = apply_classifier(image, detections)
        detections = reconcile_classifier_conflicts(detections)
        if not draw_detections(original_path, result_path, detections):
            raise RuntimeError("辨識結果圖片寫入失敗。")

        counts = count_columns(detections)
        total_coins = len(detections)
        total_amount = sum(item["value"] for item in detections)

    except Exception as exc:
        app.logger.exception("YOLO 辨識失敗")
        original_path.unlink(missing_ok=True)
        result_path.unlink(missing_ok=True)
        flash(f"AI 辨識失敗：{exc}", "danger")
        return redirect(url_for("index"))

    try:
        with closing(get_db()) as conn, conn:
            cursor = conn.execute(
                """
                INSERT INTO predictions (
                    original_image, result_image,
                    count_1, count_5, count_10, count_50, count_other,
                    total_coins, total_amount, detections_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    original_rel,
                    result_rel,
                    counts["count_1"],
                    counts["count_5"],
                    counts["count_10"],
                    counts["count_50"],
                    counts["count_other"],
                    total_coins,
                    total_amount,
                    json.dumps(detections, ensure_ascii=False),
                ),
            )
            record_id = int(cursor.lastrowid)
    except Exception as exc:
        app.logger.exception("資料庫寫入失敗")
        original_path.unlink(missing_ok=True)
        result_path.unlink(missing_ok=True)
        flash(f"紀錄儲存失敗：{exc}", "danger")
        return redirect(url_for("index"))

    return redirect(url_for("result", record_id=record_id))


@app.get("/result/<int:record_id>")
def result(record_id: int):
    record = fetch_record(record_id)
    if record is None:
        abort(404)
    return render_template(
        "result.html",
        record=record,
        stats=record["stats"],
        detections=record["detections"],
    )


@app.get("/history")
def history():
    with closing(get_db()) as conn:
        rows = conn.execute(
            "SELECT * FROM predictions ORDER BY created_at DESC, id DESC"
        ).fetchall()
    records = [dict(row) for row in rows]
    summary = {
        "record_count": len(records),
        "total_coins": sum(row["total_coins"] for row in records),
        "total_amount": sum(row["total_amount"] for row in records),
    }
    return render_template("history.html", records=records, summary=summary)


@app.get("/detail/<int:record_id>")
def detail(record_id: int):
    """相容舊連結：詳細頁與辨識結果頁已合併。"""
    record = fetch_record(record_id)
    if record is None:
        abort(404)
    return redirect(url_for("result", record_id=record_id))


@app.post("/result/<int:record_id>/correct")
def correct(record_id: int):
    """手動修正單筆紀錄的面額、刪除誤偵測，或新增漏偵測硬幣。"""
    record = fetch_record(record_id)
    if record is None:
        abort(404)

    detections = record["detections"]
    valid_classes = set(CLASS_CONFIG)
    deleted_indexes: set[int] = set()
    for raw_index in request.form.getlist("delete"):
        try:
            deleted_indexes.add(int(raw_index))
        except (TypeError, ValueError):
            continue

    updated: list[dict] = []
    for index, detection in enumerate(detections):
        if index in deleted_indexes:
            continue

        class_name = request.form.get(f"class_{index}", detection["class_name"])
        if class_name not in valid_classes:
            class_name = detection["class_name"]

        if class_name == detection["class_name"]:
            updated.append(detection)
            continue

        updated.append(
            make_detection(
                class_name,
                bbox=detection.get("bbox"),
                confidence=detection.get("confidence"),
                source=detection.get("source", "model"),
            )
        )

    added_count = 0
    for class_name in request.form.getlist("add_class"):
        if class_name in valid_classes and added_count < 10:
            updated.append(make_detection(class_name, source="manual"))
            added_count += 1

    counts = count_columns(updated)
    total_coins = len(updated)
    total_amount = sum(item["value"] for item in updated)

    try:
        with closing(get_db()) as conn, conn:
            conn.execute(
                """
                UPDATE predictions SET
                    count_1 = ?, count_5 = ?, count_10 = ?, count_50 = ?,
                    count_other = ?, total_coins = ?, total_amount = ?,
                    detections_json = ?
                WHERE id = ?
                """,
                (
                    counts["count_1"],
                    counts["count_5"],
                    counts["count_10"],
                    counts["count_50"],
                    counts["count_other"],
                    total_coins,
                    total_amount,
                    json.dumps(updated, ensure_ascii=False),
                    record_id,
                ),
            )
    except Exception as exc:
        app.logger.exception("儲存手動修正失敗")
        flash(f"修正儲存失敗：{exc}", "danger")
        return redirect(url_for("result", record_id=record_id))

    original_path = Path(app.static_folder) / record["original_image"]
    result_path = Path(app.static_folder) / record["result_image"]
    if original_path.exists() and not draw_detections(
        original_path, result_path, updated
    ):
        app.logger.warning("修正後無法更新標註圖片：%s", result_path)

    flash(
        f"紀錄 #{record_id} 已更新：共 {total_coins} 枚，總金額 NT${total_amount:,}。",
        "success",
    )
    return redirect(url_for("result", record_id=record_id))


@app.post("/detail/<int:record_id>/correct")
def correct_legacy(record_id: int):
    """相容舊版修正表單路徑。"""
    return correct(record_id)


@app.post("/delete/<int:record_id>")
def delete(record_id: int):
    record = fetch_record(record_id)
    if record is None:
        abort(404)

    with closing(get_db()) as conn, conn:
        conn.execute("DELETE FROM predictions WHERE id = ?", (record_id,))

    for relative_path in (record["original_image"], record["result_image"]):
        image_path = Path(app.static_folder) / relative_path
        try:
            image_path.unlink(missing_ok=True)
        except OSError:
            app.logger.warning("無法刪除檔案：%s", image_path)

    flash(f"紀錄 #{record_id} 已刪除。", "success")
    return redirect(url_for("history"))


# ---------------------------------------------------------------------------
# 錯誤處理
# ---------------------------------------------------------------------------
@app.errorhandler(413)
def handle_too_large(_error):
    return (
        render_template("index.html", error="圖片檔案過大，上限為 10 MB。"),
        413,
    )


@app.errorhandler(404)
def handle_not_found(_error):
    return (
        render_template("index.html", error="找不到指定的頁面或辨識紀錄。"),
        404,
    )


@app.errorhandler(500)
def handle_server_error(_error):
    return (
        render_template("index.html", error="系統發生錯誤，請查看 Flask 終端機訊息。"),
        500,
    )


if __name__ == "__main__":
    # 正式本機演示不使用 debug 模式。
    app.run(host="127.0.0.1", port=5000, debug=False)
