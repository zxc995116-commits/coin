"""台幣硬幣 AI 智慧辨識與計數系統 - Streamlit 免費部署版。

這個檔案是 Streamlit Community Cloud 的進入點，直接重用 app.py 的
YOLO 偵測、低光源增強、重複框合併與 ResNet18 面額分類流程，
不需要 Docker，也不需要自己維護伺服器。
"""

from __future__ import annotations

import hashlib
import io
import shutil
import tempfile
import time
import uuid
from pathlib import Path

import cv2
import numpy as np
import streamlit as st
from PIL import Image, UnidentifiedImageError

st.set_page_config(
    page_title="台幣硬幣 AI 智慧辨識與計數系統",
    page_icon="🪙",
    layout="wide",
    initial_sidebar_state="expanded",
)

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ALLOWED_SUFFIXES = {".jpg", ".jpeg", ".png"}
DATASET_URL = "https://universe.roboflow.com/project-gi8rw/taiwan-coin-recognition"


@st.cache_resource(show_spinner="正在載入 YOLO 與面額分類器…")
def load_backend():
    """只載入一次模型，之後所有使用者共用同一個行程。"""
    import app as backend  # app.py 的模型載入與推論函式

    return backend


backend = load_backend()


def decode_image(data: bytes, filename: str) -> np.ndarray:
    """把上傳位元組轉成 OpenCV BGR 影像，並先做檔案格式檢查。"""
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError("圖片超過 10 MB，請先壓縮後再上傳。")

    suffix = Path(filename or "").suffix.lower()
    if suffix and suffix not in ALLOWED_SUFFIXES:
        raise ValueError("只接受 JPG、JPEG、PNG 圖片。")

    try:
        with Image.open(io.BytesIO(data)) as probe:
            probe.verify()
        with Image.open(io.BytesIO(data)) as image:
            rgb = np.array(image.convert("RGB"))
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("無法讀取這張圖片，請換一張 JPG 或 PNG。") from exc

    if rgb.size == 0:
        raise ValueError("圖片內容是空的。")
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


@st.cache_data(show_spinner=False, max_entries=4)
def run_pipeline(data: bytes, filename: str) -> dict:
    """執行完整辨識流程；結果快取，避免同張圖重複推論。"""
    if backend.yolo_model is None:
        raise RuntimeError(f"YOLO 模型載入失敗：{backend.MODEL_ERROR}")

    image = decode_image(data, filename)
    work_dir = Path(tempfile.mkdtemp(prefix="taiwan_coin_"))
    source_path = work_dir / f"{uuid.uuid4().hex}.png"
    result_path = work_dir / f"{uuid.uuid4().hex}_result.png"
    ok, encoded = cv2.imencode(".png", image)
    if not ok:
        shutil.rmtree(work_dir, ignore_errors=True)
        raise RuntimeError("圖片轉檔失敗。")

    started = time.perf_counter()
    try:
        source_path.write_bytes(encoded.tobytes())

        with backend.INFERENCE_LOCK:
            passes: list[dict] = []
            result = backend.yolo_model.predict(
                source=image,
                conf=backend.CONFIDENCE_THRESHOLD,
                iou=backend.IOU_THRESHOLD,
                device=backend.DEVICE,
                verbose=False,
            )[0]
            passes.extend(backend.parse_detections(result, backend.yolo_model.names))

            if backend.LOW_LIGHT_ENHANCEMENT:
                enhanced, changed = backend.enhance_low_light_image(image)
                if changed:
                    enhanced_result = backend.yolo_model.predict(
                        source=enhanced,
                        conf=backend.CONFIDENCE_THRESHOLD,
                        iou=backend.IOU_THRESHOLD,
                        device=backend.DEVICE,
                        verbose=False,
                    )[0]
                    passes.extend(
                        backend.parse_detections(enhanced_result, backend.yolo_model.names)
                    )

        detections = backend.apply_post_processing(passes)
        detections = backend.apply_classifier(image, detections)
        detections = backend.reconcile_classifier_conflicts(detections)

        if not backend.draw_detections(source_path, result_path, detections):
            raise RuntimeError("辨識結果圖片寫入失敗。")

        annotated = result_path.read_bytes()
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)

    stats = backend.build_stats(detections)
    return {
        "annotated_png": annotated,
        "original_png": encoded.tobytes(),
        "detections": detections,
        "stats": stats,
        "total_coins": len(detections),
        "total_amount": sum(int(item["value"]) for item in detections),
        "elapsed": time.perf_counter() - started,
    }


def render_sidebar() -> None:
    with st.sidebar:
        st.markdown("### 🪙 台幣硬幣 AI")
        st.caption("YOLOv8 偵測 + ResNet18 面額分類")

        if backend.yolo_model is None:
            st.error("YOLO 模型未載入")
        else:
            st.success("YOLO 偵測模型：已載入")
        if backend.classifier_runner is not None:
            st.success("面額分類器：已載入")
        elif backend.CLASSIFIER_ERROR:
            st.warning(f"面額分類器未載入：{backend.CLASSIFIER_ERROR}")

        st.divider()
        st.markdown("#### 使用方式")
        st.markdown(
            "1. 上傳或拍攝一張硬幣照片\n"
            "2. 系統自動偵測硬幣並校正面額\n"
            "3. 查看總金額、各面額數量與標註圖"
        )
        st.caption("支援 1、5、10、50 元；無法判定面額的硬幣會列為「其他」。")

        st.divider()
        st.markdown("#### 模型數據")
        st.metric("面額準確率", "98.22%")
        st.metric("訓練影像", "2,106 張")
        st.caption(f"訓練資料：[Roboflow 硬幣資料集]({DATASET_URL})")

        st.divider()
        st.caption("免費部署：Streamlit Community Cloud")
        st.caption("原始碼：GitHub 私有 repo（由 Streamlit 安全連線）")


def render_empty_state() -> None:
    st.info("請從上方選擇一張硬幣照片，或使用「開啟相機」直接拍攝。")
    st.markdown(
        """
        **拍照小技巧**
        - 硬幣盡量平放、不要重疊
        - 光線均勻，避免反光與長陰影
        - 畫面中硬幣佔比不要太小
        """
    )
    col1, col2, col3 = st.columns(3)
    col1.metric("訓練影像", "2,106 張", "512 × 512")
    col2.metric("面額準確率", "98.22%", "驗證集")
    col3.metric("可辨識面額", "5 類", "1 / 5 / 10 / 50 / 其他")


def render_result(result: dict, filename: str) -> None:
    st.success(
        f"辨識完成：共 {result['total_coins']} 枚硬幣，"
        f"總金額 NT$ {result['total_amount']:,}（{result['elapsed']:.2f} 秒）"
    )

    left, right = st.columns(2)
    with left:
        st.markdown("#### 原始圖片")
        st.image(result["original_png"], use_container_width=True)
    with right:
        st.markdown("#### 標註結果")
        st.image(result["annotated_png"], use_container_width=True)

    metric1, metric2, metric3 = st.columns(3)
    metric1.metric("總硬幣數", f"{result['total_coins']} 枚")
    metric2.metric("總金額", f"NT$ {result['total_amount']:,}")
    metric3.metric("推論時間", f"{result['elapsed']:.2f} 秒")

    st.markdown("#### 各面額統計")
    rows = [
        {
            "面額": item["label"],
            "單價": f"NT$ {int(item['value'])}",
            "數量": int(item["count"]),
            "小計": f"NT$ {int(item['subtotal']):,}",
        }
        for item in result["stats"]
    ]
    st.dataframe(rows, hide_index=True, use_container_width=True)

    with st.expander("查看每一枚硬幣的偵測細節"):
        detail_rows = [
            {
                "面額": item["label"],
                "金額": int(item["value"]),
                "信心度": f"{float(item.get('confidence') or 0):.2f}",
                "框座標": ", ".join(str(round(v, 1)) for v in item.get("bbox", [])),
            }
            for item in result["detections"]
        ]
        if detail_rows:
            st.dataframe(detail_rows, hide_index=True, use_container_width=True)
        else:
            st.write("這張圖片沒有偵測到硬幣。")

    st.download_button(
        "下載標註結果 PNG",
        data=result["annotated_png"],
        file_name=f"taiwan_coin_result_{Path(filename).stem or 'image'}.png",
        mime="image/png",
    )

    digest = hashlib.sha1(result["original_png"]).hexdigest()
    if st.session_state.get("last_digest") != digest:
        history = st.session_state.setdefault("history", [])
        history.insert(
            0,
            {
                "辨識時間": time.strftime("%H:%M:%S"),
                "硬幣數": result["total_coins"],
                "總金額": f"NT$ {result['total_amount']:,}",
                "耗時": f"{result['elapsed']:.2f} 秒",
            },
        )
        del history[10:]
        st.session_state.last_digest = digest


def main() -> None:
    st.markdown(
        """
        <div style="padding: 1.4rem 1.6rem; border-radius: 18px;
                    background: linear-gradient(120deg, #0f2a5f 0%, #1f4e9c 60%, #c9961a 100%);
                    color: white; margin-bottom: 1rem;">
          <div style="font-size: 2.1rem; font-weight: 800; letter-spacing: 0.03em;">
            台幣硬幣 AI 智慧辨識與計數
          </div>
          <div style="margin-top: 0.35rem; font-size: 1.02rem; opacity: 0.92;">
            上傳一張照片，自動找出硬幣、判斷 1／5／10／50 元，並加總金額。
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    render_sidebar()

    upload_tab, camera_tab = st.tabs(["📁 上傳圖片", "📷 開啟相機"])
    with upload_tab:
        uploaded = st.file_uploader(
            "選擇硬幣照片（JPG / PNG，10 MB 以內）",
            type=["jpg", "jpeg", "png"],
            accept_multiple_files=False,
        )
    with camera_tab:
        captured = st.camera_input("用鏡頭拍一張硬幣照片")

    source = uploaded or captured
    if source is None:
        render_empty_state()
    else:
        data = source.getvalue()
        try:
            with st.spinner("AI 正在辨識硬幣…"):
                result = run_pipeline(data, getattr(source, "name", "camera.jpg"))
        except Exception as exc:  # 顯示友善錯誤，不讓整頁崩潰
            st.error(f"辨識失敗：{exc}")
        else:
            render_result(result, getattr(source, "name", "camera.jpg"))

    history = st.session_state.get("history", [])
    if history:
        with st.expander(f"本次瀏覽階段的辨識紀錄（最近 {len(history)} 筆）"):
            st.dataframe(history, hide_index=True, use_container_width=True)

    st.divider()
    st.caption(
        "資料來源：Roboflow 台灣硬幣資料集（2,106 張）｜"
        "模型：YOLOv8 偵測 + ResNet18 面額分類｜"
        "本頁僅供教學與展示，辨識結果仍可能受光線與遮擋影響。"
    )


main()
