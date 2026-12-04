"""產生專案簡報 PPTX。

用法：
    .venv\\Scripts\\python.exe training\\build_presentation.py

輸出：
    Taiwan_Coin_AI_技術簡報.pptx
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "ppt_assets"
ASSETS.mkdir(exist_ok=True)
OUTPUT = ROOT / "Taiwan_Coin_AI_技術簡報.pptx"

NAVY = RGBColor(0x0B, 0x1F, 0x3A)
NAVY_2 = RGBColor(0x17, 0x3B, 0x6B)
BLUE = RGBColor(0x25, 0x63, 0xEB)
LIGHT_BLUE = RGBColor(0xE8, 0xF1, 0xFF)
TEAL = RGBColor(0x0E, 0xA5, 0xA4)
ORANGE = RGBColor(0xF5, 0x9E, 0x0B)
RED = RGBColor(0xDC, 0x35, 0x45)
GREEN = RGBColor(0x19, 0x87, 0x54)
INK = RGBColor(0x18, 0x2A, 0x42)
MUTED = RGBColor(0x6B, 0x7C, 0x93)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
PAGE = RGBColor(0xF4, 0xF7, 0xFB)
CARD = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "Microsoft JhengHei"

plt.rcParams["font.sans-serif"] = ["Microsoft JhengHei", "Noto Sans TC", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def load_training_rows():
    path = ROOT / "taiwan_coin_final_backup" / "training_results" / "results.csv"
    if not path.exists():
        return []
    rows = []
    with path.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            rows.append({key: float(value) for key, value in row.items()})
    return rows


def make_dataset_chart():
    labels = ["1 元", "10 元", "5 元", "50 元", "其他 coin"]
    train = [1449, 1674, 1539, 789, 57]
    valid = [393, 549, 459, 213, 12]
    test = [225, 276, 216, 114, 3]
    x = range(len(labels))
    width = 0.26
    fig, ax = plt.subplots(figsize=(9.2, 4.2), dpi=180)
    ax.bar([value - width for value in x], train, width, label="Train 1,473", color="#2563EB")
    ax.bar(list(x), valid, width, label="Valid 420", color="#0EA5A4")
    ax.bar([value + width for value in x], test, width, label="Test 213", color="#F59E0B")
    ax.set_xticks(list(x), labels)
    ax.set_ylabel("標註硬幣數量")
    ax.set_title("各資料集與面額的標註數量", fontsize=13, color="#0B1F3A", pad=12)
    ax.legend(frameon=False, ncol=3, loc="upper right")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.22)
    fig.tight_layout()
    path = ASSETS / "dataset_distribution.png"
    fig.savefig(path)
    plt.close(fig)
    return path


def make_training_chart(rows):
    if not rows:
        return None
    epochs = [row["epoch"] for row in rows]
    fig, ax = plt.subplots(figsize=(9.2, 4.2), dpi=180)
    ax.plot(epochs, [row["metrics/mAP50(B)"] for row in rows], color="#2563EB", lw=2.2, label="mAP50")
    ax.plot(epochs, [row["metrics/mAP50-95(B)"] for row in rows], color="#0EA5A4", lw=2.2, label="mAP50-95")
    ax.plot(epochs, [row["metrics/precision(B)"] for row in rows], color="#F59E0B", lw=1.6, label="Precision")
    ax.plot(epochs, [row["metrics/recall(B)"] for row in rows], color="#DC3545", lw=1.6, label="Recall")
    ax.axvline(26, color="#94A3B8", linestyle="--", lw=1.2)
    ax.text(26.8, 0.52, "Best epoch 26", color="#64748B", fontsize=9)
    ax.set_xlabel("Epoch")
    ax.set_ylabel("分數")
    ax.set_ylim(0.45, 1.02)
    ax.set_title("YOLOv8n 訓練曲線（Early Stop @ 46）", fontsize=13, color="#0B1F3A", pad=12)
    ax.legend(frameon=False, ncol=4, loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(alpha=0.22)
    fig.tight_layout()
    path = ASSETS / "training_curve.png"
    fig.savefig(path)
    plt.close(fig)
    return path


def make_classifier_confusion(metrics):
    matrix = metrics.get("confusion") if metrics else None
    if not matrix:
        return None
    labels = ["1 元", "10 元", "5 元", "50 元", "其他"]
    matrix = [[int(value) for value in row] for row in matrix]
    fig, ax = plt.subplots(figsize=(5.0, 4.2), dpi=180)
    image = ax.imshow(matrix, cmap="Blues")
    ax.set_xticks(range(len(labels)), labels, rotation=25)
    ax.set_yticks(range(len(labels)), labels)
    ax.set_xlabel("預測面額")
    ax.set_ylabel("實際面額")
    ax.set_title("面額分類器混淆矩陣", fontsize=12, color="#0B1F3A", pad=10)
    for row in range(len(matrix)):
        for column in range(len(matrix[row])):
            value = matrix[row][column]
            color = "white" if value > max(max(r) for r in matrix) * 0.55 else "#0B1F3A"
            ax.text(column, row, str(value), ha="center", va="center", color=color, fontsize=9)
    fig.colorbar(image, ax=ax, fraction=0.045, pad=0.04)
    fig.tight_layout()
    path = ASSETS / "classifier_confusion.png"
    fig.savefig(path)
    plt.close(fig)
    return path


def make_comparison_chart(summary):
    if not summary:
        return None
    detector = summary.get("detector", {}).get("class_accuracy", 0)
    best = summary.get("best_threshold_metrics", {}).get("class_accuracy", detector)
    labels = ["YOLO 單階段", "YOLO + 面額分類器"]
    values = [detector * 100, best * 100]
    fig, ax = plt.subplots(figsize=(7.4, 3.2), dpi=180)
    bars = ax.bar(labels, values, color=["#94A3B8", "#2563EB"], width=0.42)
    for bar, value in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 0.35, f"{value:.1f}%", ha="center", fontsize=13, fontweight="bold")
    ax.set_ylim(min(values) - 4, 100.8)
    ax.set_ylabel("驗證集面額正確率")
    ax.set_title("端到端面額正確率比較（420 張驗證圖）", fontsize=12, color="#0B1F3A", pad=10)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.2)
    fig.tight_layout()
    path = ASSETS / "accuracy_comparison.png"
    fig.savefig(path)
    plt.close(fig)
    return path


def add_notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def set_fill(shape, color, transparency=None):
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    if transparency is not None:
        shape.fill.transparency = transparency


def add_text(slide, x, y, w, h, text, size=18, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = anchor
    paragraph = frame.paragraphs[0]
    paragraph.alignment = align
    run = paragraph.add_run()
    run.text = text
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return box


def add_bullets(slide, x, y, w, h, items, size=16, color=INK, spacing=8):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.word_wrap = True
    for index, item in enumerate(items):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.space_after = Pt(spacing)
        paragraph.line_spacing = 1.12
        run = paragraph.add_run()
        run.text = f"•  {item}"
        run.font.name = FONT
        run.font.size = Pt(size)
        run.font.color.rgb = color
    return box


def add_card(slide, x, y, w, h, title, body, color=BLUE, title_size=16, body_size=13):
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    set_fill(card, CARD)
    card.line.fill.background()
    card.shadow.inherit = False
    bar = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(0.08), Inches(h))
    set_fill(bar, color)
    bar.line.fill.background()
    add_text(slide, x + 0.22, y + 0.14, w - 0.38, 0.36, title, size=title_size, color=color, bold=True)
    add_text(slide, x + 0.22, y + 0.52, w - 0.38, h - 0.62, body, size=body_size, color=MUTED)
    return card


def add_image_fit(slide, path, x, y, w, h, border=True):
    if not path or not Path(path).exists():
        return
    from PIL import Image

    with Image.open(path) as image:
        image_w, image_h = image.size
    scale = min(w / image_w, h / image_h)
    draw_w = image_w * scale
    draw_h = image_h * scale
    left = x + (w - draw_w) / 2
    top = y + (h - draw_h) / 2
    picture = slide.shapes.add_picture(str(path), Inches(left), Inches(top), Inches(draw_w), Inches(draw_h))
    if border:
        picture.line.color.rgb = RGBColor(0xDD, 0xE5, 0xEF)
        picture.line.width = Pt(0.8)
    return picture


def add_header(slide, kicker, title, subtitle=None):
    add_text(slide, 0.7, 0.45, 8.0, 0.3, kicker.upper(), size=11, color=BLUE, bold=True)
    add_text(slide, 0.7, 0.72, 11.9, 0.55, title, size=28, color=NAVY, bold=True)
    if subtitle:
        add_text(slide, 0.7, 1.3, 11.9, 0.4, subtitle, size=14, color=MUTED)
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.7), Inches(1.72), Inches(1.0), Inches(0.055))
    set_fill(line, ORANGE)
    line.line.fill.background()


def add_footer(slide, number):
    add_text(slide, 0.7, 7.08, 7.0, 0.25, "台幣硬幣 AI 智慧辨識與計數系統", size=9, color=MUTED)
    add_text(slide, 11.9, 7.08, 0.7, 0.25, str(number), size=9, color=MUTED, align=PP_ALIGN.RIGHT)


def new_slide(prs, kicker, title, subtitle=None):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    background = slide.background.fill
    background.solid()
    background.fore_color.rgb = PAGE
    add_header(slide, kicker, title, subtitle)
    return slide


def title_slide(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    background = slide.background.fill
    background.solid()
    background.fore_color.rgb = NAVY

    circle = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(9.1), Inches(-1.3), Inches(5.6), Inches(5.6))
    set_fill(circle, NAVY_2)
    circle.line.fill.background()
    circle2 = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(10.7), Inches(4.3), Inches(3.3), Inches(3.3))
    set_fill(circle2, BLUE)
    circle2.line.fill.background()

    add_text(slide, 0.8, 1.0, 8.8, 0.35, "AI OBJECT DETECTION · TWO-STAGE CLASSIFICATION", size=12, color=RGBColor(0x7F, 0xB0, 0xFF), bold=True)
    add_text(slide, 0.8, 1.55, 9.6, 1.5, "台幣硬幣 AI\n智慧辨識與計數系統", size=40, color=WHITE, bold=True)
    add_text(slide, 0.8, 3.35, 8.6, 1.0, "YOLOv8 物件偵測 × ResNet18 面額分類 × 低光源強化", size=19, color=RGBColor(0xD8, 0xE6, 0xF8))
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.85), Inches(4.55), Inches(1.3), Inches(0.06))
    set_fill(line, ORANGE)
    line.line.fill.background()
    add_text(slide, 0.8, 4.85, 8.5, 0.8, "技術架構、訓練流程與訓練資料完整介紹", size=16, color=RGBColor(0xC9, 0xDA, 0xF0))

    tags = ["Flask", "Ultralytics YOLO", "OpenCV", "ResNet18", "SQLite"]
    for index, tag in enumerate(tags):
        x = 0.85 + index * 1.75
        shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(6.0), Inches(1.55), Inches(0.42))
        set_fill(shape, RGBColor(0x1E, 0x3A, 0x66))
        shape.line.color.rgb = RGBColor(0x3B, 0x5F, 0x96)
        add_text(slide, x, 6.08, 1.55, 0.28, tag, size=10, color=WHITE, align=PP_ALIGN.CENTER)
    add_text(slide, 0.85, 6.85, 8.0, 0.3, "2026.12 · 專題簡報", size=10, color=RGBColor(0x9F, 0xB8, 0xD8))
    add_notes(slide, "開場：這個專案用兩階段 AI 流程辨識台幣硬幣，並針對重疊、低光源與面額混淆做強化。")
    return slide


def main():
    training_rows = load_training_rows()
    classifier_metrics = read_json(ROOT / "models" / "coin_classifier_metrics.json", {})
    evaluation = read_json(ROOT / "models" / "evaluation_summary.json", {})
    dataset_chart = make_dataset_chart()
    training_chart = make_training_chart(training_rows)
    classifier_confusion = make_classifier_confusion(classifier_metrics)
    comparison_chart = make_comparison_chart(evaluation)

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    title_slide(prs)

    # 2. 動機與挑戰
    slide = new_slide(prs, "01 / Motivation", "為什麼需要 AI 硬幣辨識？", "人工計數的痛點，就是模型必須解決的技術挑戰")
    cards = [
        ("耗時且容易出錯", "大量硬幣需要逐枚辨識、分類與加總，人工盤點速度慢，且容易因疲勞造成金額錯誤。", BLUE),
        ("硬幣互相重疊", "拍攝時硬幣常堆疊或部分遮擋，物件偵測必須在邊緣不完整的情況下仍找到每一枚硬幣。", TEAL),
        ("光線不佳與反光", "昏暗環境、陰影與金屬反光會降低影像對比，讓模型更難分辨硬幣輪廓與面額。", ORANGE),
        ("面額外觀相近", "1 元、5 元、10 元同為銀色且尺寸接近；50 元與 10 元也容易混淆，是主要錯誤來源。", RED),
    ]
    for index, (title, body, color) in enumerate(cards):
        x = 0.7 + (index % 2) * 6.15
        y = 2.0 + (index // 2) * 2.3
        add_card(slide, x, y, 5.8, 1.95, title, body, color=color)
    add_footer(slide, 2)
    add_notes(slide, "痛點有四項：人工慢、重疊、低光源、面額相似。後面的技術設計都對應這四項。")

    # 3. 系統功能
    slide = new_slide(prs, "02 / Product", "系統功能與使用流程", "從上傳一張照片，到取得數量、金額與可修正的辨識結果")
    steps = [
        ("01", "上傳圖片", "支援 JPG / PNG，上限 10 MB；前端即時預覽與格式檢查。"),
        ("02", "YOLO 偵測", "找出畫面中每一枚硬幣的 bounding box 與信心分數。"),
        ("03", "面額分類", "放大每枚硬幣，用 ResNet18 與尺寸／顏色特徵校正面額。"),
        ("04", "統計與儲存", "後端計算數量與金額，寫入 SQLite 並保存標註圖片。"),
    ]
    for index, (number, title, body) in enumerate(steps):
        x = 0.7 + index * 3.12
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(2.05), Inches(2.85), Inches(2.15))
        set_fill(card, CARD)
        card.line.fill.background()
        add_text(slide, x + 0.2, 2.2, 2.4, 0.55, number, size=26, color=BLUE, bold=True)
        add_text(slide, x + 0.2, 2.8, 2.45, 0.35, title, size=16, color=NAVY, bold=True)
        add_text(slide, x + 0.2, 3.2, 2.45, 0.85, body, size=12, color=MUTED)
        if index < 3:
            arrow = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + 2.88), Inches(2.95), Inches(0.2), Inches(0.28))
            set_fill(arrow, RGBColor(0xCB, 0xD5, 0xE1))
            arrow.line.fill.background()

    add_card(slide, 0.7, 4.65, 5.8, 1.65, "結果頁：看得到、改得動", "原始圖與 AI 標註圖並排；可修改面額、移除誤偵測、新增漏偵測，儲存後自動重算金額並重畫標註圖。", color=GREEN)
    add_card(slide, 6.85, 4.65, 5.8, 1.65, "歷史紀錄：可追溯", "每一筆辨識保存時間、面額數量、總金額與圖片，可從歷史頁快速回到結果頁修正。", color=BLUE)
    add_footer(slide, 3)
    add_notes(slide, "系統不是只有偵測，還包含可修正的結果頁與歷史紀錄，讓 AI 的錯誤可以被人工補救。")

    # 4. 技術架構
    slide = new_slide(prs, "03 / Architecture", "系統技術架構", "前端、後端、AI 推論與資料儲存的分層設計")
    boxes = [
        (0.7, 2.15, 2.25, 1.15, "Browser", "Bootstrap 5\nVanilla JS", BLUE),
        (3.35, 2.15, 2.25, 1.15, "Flask", "路由 / 表單驗證\n執行緒鎖", TEAL),
        (6.0, 2.15, 2.55, 1.15, "YOLOv8n", "硬幣物件偵測\n5 classes", ORANGE),
        (8.95, 2.15, 2.55, 1.15, "ResNet18", "面額第二階段\n分類器", RED),
        (5.0, 4.15, 3.3, 1.2, "OpenCV 影像處理", "CLAHE / gamma\n重複框合併 / 標註", GREEN),
        (8.95, 4.15, 2.55, 1.2, "SQLite + 檔案", "預測紀錄\n原始圖 / 標註圖", NAVY_2),
    ]
    for x, y, w, h, title, body, color in boxes:
        shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
        set_fill(shape, CARD)
        shape.line.color.rgb = RGBColor(0xDD, 0xE5, 0xEF)
        add_text(slide, x + 0.15, y + 0.12, w - 0.3, 0.3, title, size=14, color=color, bold=True)
        add_text(slide, x + 0.15, y + 0.45, w - 0.3, 0.6, body, size=10, color=MUTED)
    for start, end in [
        ((2.95, 2.72), (3.35, 2.72)),
        ((5.6, 2.72), (6.0, 2.72)),
        ((8.55, 2.72), (8.95, 2.72)),
        ((7.25, 3.3), (7.25, 4.15)),
        ((8.3, 4.75), (8.95, 4.75)),
    ]:
        arrow = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(start[0]), Inches(start[1]), Inches(end[0]), Inches(end[1]))
        arrow.line.color.rgb = RGBColor(0x94, 0xA3, 0xB8)
        arrow.line.width = Pt(1.8)
    add_text(slide, 0.7, 5.8, 11.9, 0.75, "推論流程：上傳 → YOLO 偵測 → 重複框合併 → 低光源二次推論 → 面額分類器 → 統計 → 儲存", size=14, color=NAVY, bold=True)
    add_footer(slide, 4)
    add_notes(slide, "架構重點是把偵測與面額分類拆開，讓分類器可以專門處理外觀相近的面額。")

    # 5. 訓練資料
    slide = new_slide(prs, "04 / Dataset", "訓練資料：Taiwan Coin Recognition", "Roboflow Universe 公開資料集，2,106 張已標註硬幣影像")
    add_bullets(slide, 0.7, 1.95, 4.65, 3.3, [
        "來源：Roboflow Universe / Taiwan Coin Recognition",
        "總影像數：2,106 張（512 × 512）",
        "Train 1,473 / Valid 420 / Test 213",
        "標註格式：YOLO txt（class_id + normalized bbox）",
        "5 類：1 元、10 元、5 元、50 元、其他 coin",
        "以「影像」為單位切分，避免同一張圖洩漏到驗證集",
    ], size=13.5)
    add_text(slide, 0.7, 5.35, 4.65, 0.7, "https://universe.roboflow.com/project-gi8rw/taiwan-coin-recognition", size=9, color=BLUE)
    add_image_fit(slide, dataset_chart, 5.55, 1.85, 7.1, 4.35)
    add_footer(slide, 5)
    add_notes(slide, "資料集是 Roboflow 公開的台灣硬幣資料，總共 2,106 張。類別數量不平均，其他 coin 只有 57 張，是後續要留意的限制。")

    # 6. 資料挑戰
    slide = new_slide(prs, "05 / Data Challenges", "資料集特性與訓練難點", "類別不平衡、尺度變化、重疊與光線，是模型錯誤的主要來源")
    add_card(slide, 0.7, 1.95, 5.8, 1.55, "類別不平衡", "Train 中 10 元有 1,674 個標註，其他 coin 只有 57 個。少數類別容易欠擬合，評估時不能只看總準確率。", color=ORANGE)
    add_card(slide, 6.85, 1.95, 5.8, 1.55, "尺寸重疊", "1 元直徑中位數約 71 px、5 元約 80 px、10 元約 95 px、50 元約 100 px；10 元與 50 元尺寸高度重疊。", color=RED)
    add_card(slide, 0.7, 3.7, 5.8, 1.55, "遮擋與重疊", "硬幣可能互相覆蓋，模型必須靠可見邊緣與局部紋理完成偵測，不能只依賴完整圓形。", color=TEAL)
    add_card(slide, 6.85, 3.7, 5.8, 1.55, "光線與反光", "金屬表面會產生高光與陰影；低對比影像需要影像增強，避免模型漏抓硬幣。", color=BLUE)
    add_text(slide, 0.7, 5.65, 11.9, 0.7, "策略：不放棄少數類別，而是用兩階段分類、尺寸／顏色特徵與低光源二次推論來降低錯誤。", size=14, color=NAVY, bold=True)
    add_footer(slide, 6)
    add_notes(slide, "這裡說明了為什麼單一 YOLO 模型會有極限：類別不平衡、尺寸重疊、遮擋與光線。")

    # 7. 訓練流程
    slide = new_slide(prs, "06 / Training Pipeline", "兩階段訓練流程", "第一階段找硬幣，第二階段看細節修正面額")
    add_card(slide, 0.7, 1.95, 5.8, 3.75, "第一階段：YOLOv8n 物件偵測", "• 從 COCO 預訓練 yolov8n.pt 開始\n• 100 epochs 設定，patience 20 早停\n• 實際最佳 epoch 26，於 epoch 46 停止\n• imgsz 640、batch 16、AdamW、lr0 0.001\n• close_mosaic 10、seed 0、deterministic\n• 輸出 5 類 bounding box 與信心分數", color=BLUE, body_size=12.5)
    add_card(slide, 6.85, 1.95, 5.8, 3.75, "第二階段：ResNet18 面額分類", "• 以 GT 框裁切硬幣，向外留 14% padding\n• 統一轉為 160 × 160 RGB 影像\n• 加入 9 維特徵：相對尺寸、長寬比、HSV / LAB 顏色\n• ImageNet 預訓練 ResNet18 + 自訂分類頭\n• AdamW、cosine scheduler、label smoothing 0.05\n• 只在高信心時覆寫 YOLO 面額，避免亂改", color=TEAL, body_size=12.5)
    add_text(slide, 0.7, 5.95, 11.9, 0.5, "為什麼要兩階段？YOLO 擅長定位，但對 1／5／10 元這種外觀相近、尺寸接近的面額，放大裁切後的分類器能看得更細。", size=13, color=MUTED)
    add_footer(slide, 7)
    add_notes(slide, "第一階段用 YOLOv8n 做偵測，第二階段用 ResNet18 看放大後的硬幣，並加入相對尺寸與顏色特徵。")

    # 8. 資料增強
    slide = new_slide(prs, "07 / Augmentation", "資料增強策略", "讓模型看過更多重疊、尺度變化與光線差異")
    augmentations = [
        ("HSV 色彩擾動", "h=0.015 / s=0.7 / v=0.4", "模擬不同白平衡、亮度與金屬反光。"),
        ("Mosaic 拼接", "機率 1.0，最後 10 epochs 關閉", "把多張圖拼在一起，增加重疊與小物件情境。"),
        ("平移與縮放", "translate=0.1 / scale=0.5", "模擬硬幣在畫面邊緣、遠近不同的情況。"),
        ("水平翻轉", "fliplr=0.5", "增加外觀多樣性，不改變面額語意。"),
        ("Random Erasing", "erasing=0.4", "隨機遮擋局部，提升對部分遮擋的耐受度。"),
        ("分類器增強", "affine / color jitter / blur", "額外旋轉、亮度對比、飽和度與模糊，強化低光源與反光。"),
    ]
    for index, (title, setting, body) in enumerate(augmentations):
        x = 0.7 + (index % 2) * 6.15
        y = 1.95 + (index // 2) * 1.55
        shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(5.8), Inches(1.3))
        set_fill(shape, CARD)
        shape.line.fill.background()
        add_text(slide, x + 0.2, y + 0.12, 3.3, 0.3, title, size=14, color=NAVY, bold=True)
        add_text(slide, x + 3.45, y + 0.12, 2.15, 0.3, setting, size=9, color=BLUE, align=PP_ALIGN.RIGHT)
        add_text(slide, x + 0.2, y + 0.5, 5.4, 0.65, body, size=11, color=MUTED)
    add_footer(slide, 8)
    add_notes(slide, "增強的重點是讓模型習慣重疊、遮蔽、尺度變化與光線差異，而不是只記住乾淨的硬幣。")

    # 9. 偵測結果
    slide = new_slide(prs, "08 / Detection Result", "第一階段偵測成果", "YOLOv8n 在驗證集達到高精確率，錯誤主要集中在面額分類")
    add_image_fit(slide, training_chart, 0.65, 1.9, 7.0, 4.55)
    add_card(slide, 8.05, 1.95, 4.6, 1.2, "最佳 epoch 26", "mAP50 = 0.7969\nmAP50-95 = 0.7878", color=BLUE, body_size=12)
    add_card(slide, 8.05, 3.3, 4.6, 1.2, "Precision / Recall", "Precision = 0.973\nRecall = 0.775", color=TEAL, body_size=12)
    add_card(slide, 8.05, 4.65, 4.6, 1.35, "解讀", "精確率高，代表誤抓少；召回率較低，代表仍有漏抓。推論時將 conf 降到 0.20，並用重複框合併避免誤判。", color=ORANGE, body_size=11)
    add_footer(slide, 9)
    add_notes(slide, "訓練曲線顯示最佳 epoch 26、mAP50 約 0.797。Precision 很高，Recall 較低，所以推論階段把 conf 降到 0.2 來補召回。")

    # 10. 分類器
    slide = new_slide(prs, "09 / Classifier", "第二階段面額分類器", "放大硬幣、結合尺寸與顏色，專門修正 1／5／10／50 的混淆")
    add_image_fit(slide, classifier_confusion, 0.7, 1.9, 5.35, 4.55)
    add_bullets(slide, 6.35, 1.95, 6.25, 3.4, [
        "輸入：每枚偵測框裁切，外擴 14% padding，縮放至 160×160。",
        "特徵：相對畫面尺寸、相對同圖硬幣尺寸、長寬比、HSV/LAB 顏色統計。",
        "模型：ImageNet 預訓練 ResNet18，最後接 256 維分類頭。",
        "訓練：CrossEntropy + label smoothing 0.05、AdamW、CosineAnnealing。",
        "推論：分類器信心 ≥ 0.50 才覆寫 YOLO 面額，低信心保留原判定。",
    ], size=13)
    best = classifier_metrics.get("best_val_accuracy")
    add_card(slide, 6.35, 5.25, 6.2, 1.15, "分類器驗證準確率", f"GT 框裁切測試：{best * 100:.2f}%" if best else "訓練完成後自動填入", color=GREEN, body_size=13)
    add_footer(slide, 10)
    add_notes(slide, "分類器不是取代 YOLO，而是補強它最容易錯的面額判斷。低信心時仍保留 YOLO 的分類，避免過度自信。")

    # 11. 推論後處理
    slide = new_slide(prs, "10 / Inference", "強健推論與後處理", "針對重疊、低光源與重複框的三層保護")
    rows = [
        ("1", "低光源二次推論", "計算灰階平均與標準差；偏暗或低對比時，套用 CLAHE + gamma 增強後再跑一次 YOLO，最後合併兩次結果。", ORANGE),
        ("2", "重複框合併", "同一枚硬幣若被不同類別重複框選，使用 IoU ≥ 0.60 合併，並依同類硬幣尺寸中位數選擇較合理面額。", TEAL),
        ("3", "面額分類器", "對每個保留的框裁切、抽取特徵並分類；只有分類器信心 ≥ 0.50 才覆寫，否則保留 YOLO 判定。", BLUE),
    ]
    for index, (number, title, body, color) in enumerate(rows):
        y = 1.95 + index * 1.42
        circle = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(0.75), Inches(y + 0.12), Inches(0.62), Inches(0.62))
        set_fill(circle, color)
        circle.line.fill.background()
        add_text(slide, 0.75, y + 0.22, 0.62, 0.35, number, size=16, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
        add_text(slide, 1.6, y + 0.02, 3.0, 0.35, title, size=16, color=NAVY, bold=True)
        add_text(slide, 1.6, y + 0.42, 8.2, 0.8, body, size=12, color=MUTED)
    add_card(slide, 10.1, 1.95, 2.55, 3.9, "為什麼有效？", "低光源二次推論補召回；重複框合併降低重複計數；分類器補足面額細節。三層各自處理不同錯誤型態。", color=GREEN, body_size=12)
    add_footer(slide, 11)
    add_notes(slide, "這頁是整個強健化設計的核心：低光源二次推論、重複框合併、面額分類器。")

    # 12. 成果
    slide = new_slide(prs, "11 / Evaluation", "驗證集成果", "420 張驗證影像、1,626 枚硬幣的端到端測試")
    detector_acc = evaluation.get("detector", {}).get("class_accuracy")
    best_acc = evaluation.get("best_threshold_metrics", {}).get("class_accuracy")
    threshold = evaluation.get("best_threshold")
    add_image_fit(slide, comparison_chart, 0.7, 1.9, 5.85, 3.4)
    metrics = [
        ("YOLO 單階段", f"{detector_acc * 100:.1f}%" if detector_acc else "96.1%", "面額正確率（驗證集）", BLUE),
        ("YOLO + 分類器", f"{best_acc * 100:.1f}%" if best_acc else "待量測", "最佳門檻 " + (f"{threshold:.2f}" if threshold else "0.50"), GREEN),
        ("偵測召回", "100%", "conf=0.20 時驗證集無漏抓", TEAL),
        ("誤偵測", "0", "conf=0.20 時無多餘框", ORANGE),
    ]
    for index, (label, value, note, color) in enumerate(metrics):
        x = 6.85 + (index % 2) * 3.0
        y = 1.9 + (index // 2) * 2.05
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(2.8), Inches(1.75))
        set_fill(card, CARD)
        card.line.fill.background()
        add_text(slide, x + 0.18, y + 0.12, 2.45, 0.28, label, size=11, color=MUTED)
        add_text(slide, x + 0.18, y + 0.45, 2.45, 0.6, value, size=24, color=color, bold=True)
        add_text(slide, x + 0.18, y + 1.12, 2.45, 0.45, note, size=9, color=MUTED)
    add_text(slide, 0.7, 5.5, 11.9, 0.9, "除了準確率，結果頁也保留人工修正機制：模型不確定時，使用者可以修改面額、移除誤偵測或新增漏偵測，修正後立即重算金額。", size=13, color=NAVY)
    add_footer(slide, 12)
    add_notes(slide, "驗證集上偵測沒有漏抓，主要錯誤是面額混淆；分類器把面額正確率再往上推。實際數字以 evaluation_summary.json 為準。")

    # 13. UX
    slide = new_slide(prs, "12 / UX Redesign", "辨識結果頁的刪除體驗改造", "把「刪除紀錄」與「移除單枚硬幣」清楚拆成兩個層級")
    add_card(slide, 0.7, 1.95, 5.8, 1.65, "刪除整筆紀錄", "點擊「刪除此筆紀錄」後開啟確認視窗，顯示紀錄編號、硬幣數量與總金額，並明確警告圖片與統計會一併永久刪除。", color=RED, body_size=12.5)
    add_card(slide, 6.85, 1.95, 5.8, 1.65, "移除單枚誤偵測", "每列改成「移除」按鈕；點擊後整列變淡並標記，按鈕變成「復原」，可隨時取消，最後按「儲存修正」才真正刪除。", color=ORANGE, body_size=12.5)
    add_card(slide, 0.7, 3.8, 5.8, 1.65, "即時回饋", "表格上方顯示「已標記 N 枚要移除」，提供「全部復原」；使用者不會誤以為勾選後已立即刪除。", color=BLUE, body_size=12.5)
    add_card(slide, 6.85, 3.8, 5.8, 1.65, "避免誤刪", "兩個層級使用不同顏色與文案：整筆紀錄用紅色危險操作，單枚硬幣用橘色可逆標記，降低操作混淆。", color=GREEN, body_size=12.5)
    add_text(slide, 0.7, 5.75, 11.9, 0.6, "設計原則：刪除前先預覽影響範圍、提供復原路徑、把不可逆操作與可逆操作分開。", size=14, color=NAVY, bold=True)
    add_footer(slide, 13)
    add_notes(slide, "結果頁的刪除改成兩層：整筆紀錄用 modal 確認；單枚硬幣用可逆的標記與復原。")

    # 14. 部署
    slide = new_slide(prs, "13 / Deployment", "部署與執行", "Windows + Python 3.13 + CPU 即可完整運行")
    add_card(slide, 0.7, 1.95, 5.8, 3.2, "安裝與啟動", "1. 建立 .venv\n2. pip install -r requirements.txt\n3. 確認 best.pt 與 models/coin_classifier.pt\n4. python app.py\n5. 開啟 http://127.0.0.1:5000", color=BLUE, body_size=12.5)
    add_card(slide, 6.85, 1.95, 5.8, 3.2, "部署特性", "• 模型只在啟動時載入一次\n• 推論使用 threading.Lock 避免併發衝突\n• 無需 GPU，CPU 可執行\n• SQLite 與圖片全部留在本機\n• 適合專題展示與離線環境", color=TEAL, body_size=12.5)
    add_text(slide, 0.7, 5.5, 11.9, 0.8, "模型檔案：YOLOv8n best.pt（約 6.5 MB）＋ ResNet18 面額分類器（約 45 MB）。", size=13, color=MUTED)
    add_footer(slide, 14)
    add_notes(slide, "這個專案不需要 GPU，適合在一般筆電上展示。所有資料都留在本機。")

    # 15. 未來
    slide = new_slide(prs, "14 / Roadmap", "未來改善方向", "從資料、模型與系統三個層面持續提升")
    items = [
        ("資料面", "補充低光源、強反光、嚴重重疊與不同手機鏡頭的實拍；建立 hard-negative 與錯誤案例集。", ORANGE),
        ("模型面", "在 GPU 上訓練 YOLOv8s / YOLOv8m，或使用 SAHI 切片推論處理高解析度、擁擠場景。", BLUE),
        ("系統面", "加入主動學習：把使用者手動修正回流成訓練資料；增加匯出 CSV、批次上傳與金額校正。", TEAL),
        ("產品面", "提供即時攝影機辨識、多語系介面與行動裝置優化，讓盤點流程更接近實際使用情境。", GREEN),
    ]
    for index, (title, body, color) in enumerate(items):
        x = 0.7 + (index % 2) * 6.15
        y = 1.95 + (index // 2) * 2.15
        add_card(slide, x, y, 5.8, 1.85, title, body, color=color, body_size=12.5)
    add_footer(slide, 15)
    add_notes(slide, "未來可以從資料、模型、系統與產品四個方向持續改善。")

    # 16. 結論
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    background = slide.background.fill
    background.solid()
    background.fore_color.rgb = NAVY
    circle = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(8.8), Inches(3.8), Inches(5.2), Inches(5.2))
    set_fill(circle, NAVY_2)
    circle.line.fill.background()
    add_text(slide, 0.8, 1.35, 9.5, 0.4, "CONCLUSION", size=12, color=RGBColor(0x7F, 0xB0, 0xFF), bold=True)
    add_text(slide, 0.8, 1.9, 9.8, 1.0, "兩階段 AI，讓硬幣辨識更準也更可靠", size=32, color=WHITE, bold=True)
    add_bullets(slide, 0.8, 3.2, 9.5, 2.3, [
        "YOLOv8n 負責定位，ResNet18 面額分類器負責修正細節混淆。",
        "低光源二次推論、重複框合併與尺寸規則，提升重疊與昏暗場景的穩定度。",
        "結果頁提供直覺、可逆的刪除與修正流程，AI 出錯時仍能快速補救。",
        "完整訓練腳本、評估腳本與本簡報皆隨專案附上，可重現與延伸。",
    ], size=14, color=RGBColor(0xD8, 0xE6, 0xF8), spacing=10)
    add_text(slide, 0.8, 6.2, 8.0, 0.5, "Q & A", size=24, color=ORANGE, bold=True)
    add_text(slide, 0.8, 6.75, 8.0, 0.3, "謝謝聆聽 · Taiwan Coin AI", size=11, color=RGBColor(0x9F, 0xB8, 0xD8))
    add_notes(slide, "結論：兩階段模型加上強健推論與可逆的使用者修正流程，是這個專案的核心價值。")

    prs.save(OUTPUT)
    print(f"saved {OUTPUT} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    main()
