"""產生「專案製作過程」簡報 PPTX（易讀版）。

用法：
    python training\\build_process_presentation.py

輸出：
    Taiwan_Coin_AI_製作過程簡報.pptx

注意：不會覆蓋原有的 Taiwan_Coin_AI_技術簡報.pptx。
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "ppt_assets"
ASSETS.mkdir(exist_ok=True)
OUTPUT = ROOT / "Taiwan_Coin_AI_製作過程簡報.pptx"

DATA_URL = "https://universe.roboflow.com/project-gi8rw/taiwan-coin-recognition"

# 部署後的公開網址。若 Streamlit 子網域不同，改這一行後重新產生簡報即可。
PUBLIC_URL = "https://taiwan-coin-ai-zxc995116.streamlit.app"
REPO_URL = "https://github.com/zxc995116-commits/coin"

# ---------------------------------------------------------------------------
# 色彩與字型
# ---------------------------------------------------------------------------
NAVY = RGBColor(0x0B, 0x1F, 0x3A)
NAVY_2 = RGBColor(0x17, 0x3B, 0x6B)
BLUE = RGBColor(0x25, 0x63, 0xEB)
BLUE_SOFT = RGBColor(0xE8, 0xF1, 0xFF)
TEAL = RGBColor(0x0E, 0xA5, 0xA4)
TEAL_SOFT = RGBColor(0xE6, 0xF7, 0xF6)
ORANGE = RGBColor(0xF5, 0x9E, 0x0B)
ORANGE_SOFT = RGBColor(0xFF, 0xF4, 0xE0)
RED = RGBColor(0xDC, 0x35, 0x45)
RED_SOFT = RGBColor(0xFD, 0xEC, 0xEE)
GREEN = RGBColor(0x19, 0x87, 0x54)
GREEN_SOFT = RGBColor(0xE8, 0xF6, 0xEE)
PURPLE = RGBColor(0x7C, 0x3A, 0xED)
PURPLE_SOFT = RGBColor(0xF2, 0xEC, 0xFF)
INK = RGBColor(0x1B, 0x2A, 0x41)
MUTED = RGBColor(0x64, 0x74, 0x8B)
LINE = RGBColor(0xDD, 0xE5, 0xEF)
PAGE = RGBColor(0xF5, 0xF8, 0xFC)
CARD = RGBColor(0xFF, 0xFF, 0xFF)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "Microsoft JhengHei"
MONO = "Consolas"


# ---------------------------------------------------------------------------
# 基礎工具
# ---------------------------------------------------------------------------
def apply_font(run, size, color=INK, bold=False, name=FONT):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = name
    rpr = run._r.get_or_add_rPr()
    ea = rpr.find(qn("a:ea"))
    if ea is None:
        ea = rpr.makeelement(qn("a:ea"), {})
        rpr.append(ea)
    ea.set("typeface", name)


def add_text(
    slide,
    x,
    y,
    w,
    h,
    text,
    size=16,
    color=INK,
    bold=False,
    align=PP_ALIGN.LEFT,
    anchor=MSO_ANCHOR.TOP,
    line_spacing=None,
    name=FONT,
):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.word_wrap = True
    frame.vertical_anchor = anchor
    frame.margin_left = 0
    frame.margin_right = 0
    frame.margin_top = 0
    frame.margin_bottom = 0

    for index, line in enumerate(str(text).split("\n")):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = align
        if line_spacing:
            paragraph.line_spacing = line_spacing
        run = paragraph.add_run()
        run.text = line
        apply_font(run, size, color, bold, name)
    return box


def add_rect(slide, x, y, w, h, fill, line=None):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(0.9)
    shape.shadow.inherit = False
    return shape


def add_round(slide, x, y, w, h, fill, line=None, radius=0.08):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)
    )
    try:
        shape.adjustments[0] = radius
    except Exception:
        pass
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(0.9)
    shape.shadow.inherit = False
    return shape


def add_circle(slide, x, y, d, fill, number=None, size=15, color=WHITE):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.fill.background()
    shape.shadow.inherit = False
    if number is not None:
        add_text(
            slide,
            x,
            y,
            d,
            d,
            number,
            size=size,
            color=color,
            bold=True,
            align=PP_ALIGN.CENTER,
            anchor=MSO_ANCHOR.MIDDLE,
        )
    return shape


def add_arrow(slide, x, y, w=0.3, h=0.32, color=RGBColor(0xCB, 0xD5, 0xE1)):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.RIGHT_ARROW, Inches(x), Inches(y), Inches(w), Inches(h)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()
    shape.shadow.inherit = False
    return shape


def add_image_fit(slide, path, x, y, w, h, border=False):
    if not path or not Path(path).exists():
        return None
    with Image.open(path) as image:
        image_w, image_h = image.size
    scale = min(w / image_w, h / image_h)
    draw_w = image_w * scale
    draw_h = image_h * scale
    left = x + (w - draw_w) / 2
    top = y + (h - draw_h) / 2
    picture = slide.shapes.add_picture(
        str(path), Inches(left), Inches(top), Inches(draw_w), Inches(draw_h)
    )
    if border:
        picture.line.color.rgb = LINE
        picture.line.width = Pt(0.8)
    return picture


def add_table(slide, x, y, w, data, col_widths, row_height=0.5, font_size=11.5):
    rows, cols = len(data), len(data[0])
    shape = slide.shapes.add_table(
        rows, cols, Inches(x), Inches(y), Inches(w), Inches(row_height * rows)
    )
    table = shape.table
    for index, width in enumerate(col_widths):
        table.columns[index].width = Inches(width)
    for r in range(rows):
        table.rows[r].height = Inches(row_height)
        for c in range(cols):
            value = data[r][c]
            if isinstance(value, dict):
                text = value.get("text", "")
                color = value.get("color", INK)
                bold = value.get("bold", False)
                align = value.get("align", PP_ALIGN.LEFT)
                fill = value.get("fill")
            else:
                text = str(value)
                color = WHITE if r == 0 else INK
                bold = r == 0
                align = PP_ALIGN.LEFT
                fill = None

            cell = table.cell(r, c)
            cell.text = ""
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.09)
            cell.margin_right = Inches(0.07)
            cell.margin_top = Inches(0.03)
            cell.margin_bottom = Inches(0.03)

            if r == 0:
                cell.fill.solid()
                cell.fill.fore_color.rgb = NAVY
            elif fill is not None:
                cell.fill.solid()
                cell.fill.fore_color.rgb = fill
            else:
                cell.fill.solid()
                cell.fill.fore_color.rgb = WHITE if r % 2 else RGBColor(0xF2, 0xF6, 0xFB)

            paragraph = cell.text_frame.paragraphs[0]
            paragraph.alignment = align
            run = paragraph.add_run()
            run.text = text
            apply_font(run, font_size, color, bold)
    return table


def make_dataset_chart():
    """產生易讀版的資料集長條圖（不覆蓋原本的 ppt_assets/dataset_distribution.png）。"""
    path = ASSETS / "process_dataset_chart.png"
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        plt.rcParams["font.sans-serif"] = ["Microsoft JhengHei", "Noto Sans TC", "sans-serif"]
        plt.rcParams["axes.unicode_minus"] = False

        labels = ["1 元", "10 元", "5 元", "50 元", "其他"]
        train = [1449, 1674, 1539, 789, 57]
        valid = [393, 549, 459, 213, 12]
        test = [225, 276, 216, 114, 3]

        x = list(range(len(labels)))
        width = 0.26
        fig, ax = plt.subplots(figsize=(9.0, 4.15), dpi=200)
        bars = [
            ax.bar([value - width for value in x], train, width, label="Train（1,473 張）", color="#2563EB"),
            ax.bar(x, valid, width, label="Valid（420 張）", color="#0EA5A4"),
            ax.bar([value + width for value in x], test, width, label="Test（213 張）", color="#F59E0B"),
        ]
        for group in bars:
            for bar in group:
                height = bar.get_height()
                if height >= 60:
                    ax.text(
                        bar.get_x() + bar.get_width() / 2,
                        height + 22,
                        f"{int(height)}",
                        ha="center",
                        va="bottom",
                        fontsize=8.5,
                        color="#334155",
                    )

        ax.set_xticks(x, labels, fontsize=11)
        ax.set_ylabel("標註硬幣數", fontsize=10)
        ax.set_ylim(0, 1900)
        ax.set_title("各面額的標註數量", fontsize=14, color="#0B1F3A", pad=12, loc="left")
        ax.legend(frameon=False, ncol=3, loc="upper right", fontsize=9.5)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", alpha=0.18)
        ax.tick_params(axis="y", labelsize=9)
        fig.text(
            0.012,
            0.012,
            "長條為硬幣標註數；括號為該資料集的影像張數。",
            fontsize=8.5,
            color="#64748B",
        )
        fig.tight_layout(rect=(0, 0.03, 1, 1))
        fig.savefig(path)
        plt.close(fig)
        return path
    except Exception:
        fallback = ASSETS / "dataset_distribution.png"
        return fallback if fallback.exists() else path


def add_notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def add_footer(slide, number):
    add_rect(slide, 0.65, 7.02, 12.03, 0.012, LINE)
    add_text(slide, 0.65, 7.1, 8.0, 0.25, "台幣硬幣 AI 智慧辨識系統 · 專案製作過程", size=9, color=MUTED)
    add_text(slide, 11.9, 7.1, 0.78, 0.25, str(number), size=9, color=MUTED, align=PP_ALIGN.RIGHT)


def content_slide(prs, kicker, title, subtitle=None, number=None):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    background = slide.background.fill
    background.solid()
    background.fore_color.rgb = PAGE

    add_rect(slide, 0, 0, 13.333, 0.14, NAVY)
    add_text(slide, 0.65, 0.46, 9.0, 0.28, kicker.upper(), size=10.5, color=BLUE, bold=True)
    add_text(slide, 0.65, 0.75, 11.9, 0.55, title, size=27, color=NAVY, bold=True)
    if subtitle:
        add_text(slide, 0.65, 1.33, 11.9, 0.38, subtitle, size=13.5, color=MUTED)
    add_rect(slide, 0.67, 1.76, 0.95, 0.055, ORANGE)
    if number is not None:
        add_footer(slide, number)
    return slide


def section_label(slide, x, y, text, color=BLUE, width=4.0):
    add_text(slide, x, y, width, 0.25, text, size=11, color=color, bold=True)


# ---------------------------------------------------------------------------
# 各頁
# ---------------------------------------------------------------------------
def slide_title(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    background = slide.background.fill
    background.solid()
    background.fore_color.rgb = NAVY

    circle = slide.shapes.add_shape(
        MSO_SHAPE.OVAL, Inches(8.9), Inches(0.0), Inches(4.44), Inches(4.44)
    )
    circle.fill.solid()
    circle.fill.fore_color.rgb = NAVY_2
    circle.line.fill.background()

    circle2 = slide.shapes.add_shape(
        MSO_SHAPE.OVAL, Inches(9.94), Inches(4.11), Inches(3.4), Inches(3.4)
    )
    circle2.fill.solid()
    circle2.fill.fore_color.rgb = BLUE
    circle2.line.fill.background()

    add_text(
        slide,
        0.78,
        0.95,
        9.0,
        0.3,
        "PROJECT WORKFLOW · 2026.12",
        size=11.5,
        color=RGBColor(0x7F, 0xB0, 0xFF),
        bold=True,
    )
    add_text(
        slide,
        0.78,
        1.45,
        9.5,
        1.55,
        "台幣硬幣 AI\n智慧辨識系統",
        size=42,
        color=WHITE,
        bold=True,
        line_spacing=1.02,
    )
    add_text(
        slide,
        0.8,
        3.25,
        8.8,
        0.5,
        "專案製作過程完整說明",
        size=22,
        color=RGBColor(0xD8, 0xE6, 0xF8),
    )
    add_rect(slide, 0.84, 3.95, 1.3, 0.06, ORANGE)

    steps = [
        ("1", "蒐集訓練資料"),
        ("2", "ChatGPT 產生規格"),
        ("3", "opencode 寫程式"),
        ("4", "部署到免費平台"),
    ]
    for index, (number, label) in enumerate(steps):
        x = 0.82 + index * 2.95
        chip = add_round(slide, x, 4.55, 2.72, 0.72, RGBColor(0x1E, 0x3A, 0x66), RGBColor(0x3B, 0x5F, 0x96))
        add_circle(slide, x + 0.14, 4.72, 0.38, ORANGE if index == 3 else BLUE, number, size=11)
        add_text(slide, x + 0.62, 4.72, 2.0, 0.4, label, size=12.5, color=WHITE, bold=True, anchor=MSO_ANCHOR.MIDDLE)

    add_text(
        slide,
        0.82,
        5.75,
        8.6,
        0.4,
        "從一張照片，到自動辨識硬幣數量與金額",
        size=14,
        color=RGBColor(0xC9, 0xDA, 0xF0),
    )

    tags = ["Flask", "YOLOv8", "ResNet18", "OpenCV", "SQLite"]
    for index, tag in enumerate(tags):
        x = 0.82 + index * 1.62
        shape = add_round(slide, x, 6.35, 1.45, 0.4, RGBColor(0x14, 0x2E, 0x54), RGBColor(0x2C, 0x4C, 0x7A))
        add_text(slide, x, 6.33, 1.45, 0.4, tag, size=10, color=RGBColor(0xC9, 0xDA, 0xF0), align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    add_text(slide, 9.85, 6.75, 3.0, 0.3, "2026.12 · 專題簡報", size=10, color=RGBColor(0x9F, 0xB8, 0xD8), align=PP_ALIGN.RIGHT)
    add_notes(
        slide,
        "開場：這份簡報不談太深的模型細節，而是用四個步驟說清楚這個專案是怎麼被製作出來的。",
    )
    return slide


def slide_overview(prs):
    slide = content_slide(
        prs,
        "00 / Overview",
        "四個步驟，完成一個 AI 網頁應用",
        "每一步都有明確產出，前一步的產出就是下一步的輸入",
        number=2,
    )

    steps = [
        ("1", "蒐集訓練資料", "從公開資料集取得已標註的台幣硬幣影像。", "產出：2,106 張已標註影像", BLUE, BLUE_SOFT),
        ("2", "ChatGPT 產生規格", "把需求整理成功能、架構與驗收標準。", "產出：可執行的專案規格書", TEAL, TEAL_SOFT),
        ("3", "opencode 產生程式碼", "Agent 依規格建檔、寫程式、測試與修正。", "產出：可執行的 Flask 專案", ORANGE, ORANGE_SOFT),
        ("4", "部署到免費平台", "選擇適合 PyTorch 的免費服務並上線。", "產出：公開網址（已完成）", PURPLE, PURPLE_SOFT),
    ]
    for index, (number, title, body, output, color, soft) in enumerate(steps):
        x = 0.62 + index * 3.14
        add_round(slide, x, 1.98, 2.72, 2.64, CARD, LINE)
        add_circle(slide, x + 0.22, 2.16, 0.62, color, number, size=18)
        add_text(slide, x + 0.22, 2.95, 2.28, 0.35, title, size=15.5, color=NAVY, bold=True)
        add_text(slide, x + 0.22, 3.35, 2.3, 0.86, body, size=11.5, color=MUTED, line_spacing=1.08)
        add_round(slide, x + 0.18, 4.18, 2.36, 0.32, soft)
        add_text(slide, x + 0.18, 4.2, 2.36, 0.28, output, size=9.8, color=color, bold=True, align=PP_ALIGN.CENTER)
        if index < 3:
            add_arrow(slide, x + 2.77, 3.05, 0.3, 0.34)

    add_round(slide, 0.62, 5.02, 12.05, 0.98, NAVY)
    add_text(
        slide,
        0.9,
        5.22,
        11.5,
        0.6,
        "核心觀念：先把「做什麼」想清楚，再讓 AI 把「怎麼做」實作出來；部署則是最後一哩路。",
        size=15,
        color=WHITE,
        bold=True,
        anchor=MSO_ANCHOR.MIDDLE,
    )

    add_text(
        slide,
        0.65,
        6.28,
        11.9,
        0.5,
        "本簡報會依序說明：資料怎麼來、規格怎麼寫、Agent 怎麼用、免費平台怎麼選。",
        size=12.5,
        color=MUTED,
    )
    add_notes(
        slide,
        "先給聽眾一張地圖：四個步驟、四個產出。後面每一頁都對應其中一個步驟。",
    )
    return slide


def slide_dataset(prs):
    slide = content_slide(
        prs,
        "Step 1 / Collect Data",
        "蒐集訓練資料：用公開資料集建立基礎",
        "Roboflow Universe 上已標註的台灣硬幣資料集，可直接訓練物件偵測模型",
        number=3,
    )

    stats = [
        ("2,106", "張已標註影像", "512 × 512", BLUE, BLUE_SOFT),
        ("5", "個面額類別", "1 / 5 / 10 / 50 / coin", TEAL, TEAL_SOFT),
        ("1,473", "Train 訓練影像", "另有 Valid 420、Test 213", ORANGE, ORANGE_SOFT),
        ("1,626", "驗證集硬幣數", "用來計算端到端準確率", GREEN, GREEN_SOFT),
    ]
    for index, (value, label, note, color, soft) in enumerate(stats):
        x = 0.65 + (index % 2) * 2.35
        y = 1.98 + (index // 2) * 1.45
        add_round(slide, x, y, 2.18, 1.28, CARD, LINE)
        add_rect(slide, x, y, 0.07, 1.28, color)
        add_text(slide, x + 0.2, y + 0.13, 1.9, 0.5, value, size=25, color=color, bold=True)
        add_text(slide, x + 0.2, y + 0.62, 1.9, 0.25, label, size=11.5, color=NAVY, bold=True)
        add_text(slide, x + 0.2, y + 0.94, 1.9, 0.25, note, size=9.2, color=MUTED)

    add_round(slide, 0.65, 4.92, 4.53, 1.25, BLUE_SOFT)
    add_text(slide, 0.86, 5.05, 4.1, 0.28, "為什麼選這個資料集？", size=12, color=BLUE, bold=True)
    add_text(
        slide,
        0.86,
        5.38,
        4.1,
        0.7,
        "已經標好 bounding box 與面額，省下大量人工標註時間，也能直接比較模型成果。",
        size=10.8,
        color=INK,
        line_spacing=1.06,
    )

    add_image_fit(slide, make_dataset_chart(), 5.45, 1.9, 7.2, 4.28, border=True)

    add_round(slide, 0.65, 6.33, 12.02, 0.52, CARD, LINE)
    add_text(slide, 0.85, 6.45, 2.0, 0.28, "資料來源", size=9.5, color=MUTED, bold=True)
    add_text(slide, 2.0, 6.43, 10.4, 0.3, DATA_URL, size=10.8, color=BLUE, bold=True)
    add_notes(
        slide,
        "第一步是資料。這個 Roboflow 資料集已經標註好 2,106 張影像、五個類別，並切成 Train/Valid/Test。",
    )
    return slide


def slide_data_format(prs):
    slide = content_slide(
        prs,
        "Step 1 / Prepare Data",
        "把照片變成模型看得懂的格式",
        "從拍攝、標註到切分，每一步都影響模型能不能學好",
        number=4,
    )

    steps = [
        ("1", "收集或拍攝", "取得清楚、含多種光線與重疊情境的硬幣照片。", BLUE),
        ("2", "標註框與面額", "框出每一枚硬幣，指定 1 / 5 / 10 / 50 元或其他。", TEAL),
        ("3", "匯出 YOLO 格式", "每張圖對應一個 txt，記錄類別與相對座標。", ORANGE),
        ("4", "切分資料集", "分成 Train / Valid / Test，以影像為單位避免洩漏。", GREEN),
    ]
    for index, (number, title, body, color) in enumerate(steps):
        x = 0.62 + index * 3.06
        add_round(slide, x, 1.96, 2.86, 1.62, CARD, LINE)
        add_circle(slide, x + 0.18, 2.12, 0.48, color, number, size=14)
        add_text(slide, x + 0.76, 2.14, 1.95, 0.3, title, size=13.5, color=NAVY, bold=True)
        add_text(slide, x + 0.18, 2.72, 2.5, 0.72, body, size=10.8, color=MUTED, line_spacing=1.06)

    add_round(slide, 0.62, 3.88, 5.95, 2.5, NAVY)
    add_text(slide, 0.9, 4.04, 4.5, 0.28, "YOLO 標註格式（每張圖一個 .txt）", size=11.5, color=RGBColor(0x93, 0xC5, 0xFD), bold=True)
    add_text(
        slide,
        0.9,
        4.5,
        5.45,
        1.15,
        "class_id  x_center  y_center  width  height\n0  0.512  0.488  0.140  0.150",
        size=14,
        color=WHITE,
        name=MONO,
        line_spacing=1.35,
    )
    add_text(
        slide,
        0.9,
        5.72,
        5.45,
        0.5,
        "座標都是 0～1 的相對值；class_id 對應 5 個面額類別。",
        size=10.5,
        color=RGBColor(0xC9, 0xDA, 0xF0),
    )

    add_round(slide, 6.75, 3.88, 5.92, 2.5, CARD, LINE)
    add_text(slide, 6.98, 4.04, 5.4, 0.3, "資料品質與切分原則", size=13, color=NAVY, bold=True)
    bullets = [
        "框要貼合硬幣邊緣，遮擋的硬幣也要標註。",
        "以「影像」為單位切分，同一張圖不能同時出現在 Train 與 Valid。",
        "切分時盡量維持類別比例，驗證結果才有代表性。",
        "留意類別不平衡：其他 coin 樣本較少，評估時要分開看。",
    ]
    for index, item in enumerate(bullets):
        y = 4.48 + index * 0.44
        add_circle(slide, 6.98, y + 0.05, 0.12, TEAL)
        add_text(slide, 7.22, y, 5.15, 0.4, item, size=10.8, color=INK, line_spacing=1.02)
    add_notes(
        slide,
        "這一頁把資料蒐集的細節補齊：拍攝、標註、匯出格式、切分。重點是避免資料洩漏。",
    )
    return slide


def slide_spec(prs):
    slide = content_slide(
        prs,
        "Step 2 / ChatGPT",
        "用 ChatGPT 把想法變成專案規格",
        "先寫清楚需求，再讓 ChatGPT 整理成 Agent 看得懂的施工藍圖",
        number=5,
    )

    add_round(slide, 0.65, 1.96, 5.55, 4.55, CARD, LINE)
    add_round(slide, 0.85, 2.14, 1.15, 0.34, TEAL_SOFT)
    add_text(slide, 0.85, 2.17, 1.15, 0.28, "輸入 Prompt", size=10, color=TEAL, bold=True, align=PP_ALIGN.CENTER)
    add_text(slide, 0.86, 2.62, 5.1, 0.3, "我對 ChatGPT 說：", size=11.5, color=MUTED, bold=True)
    add_text(
        slide,
        0.86,
        3.0,
        5.12,
        3.25,
        "「我要做一個台幣硬幣辨識網站。\n"
        "使用者上傳照片後，系統要自動找出每一枚硬幣、判斷 1／5／10／50 元、計算總金額，"
        "並提供歷史紀錄與手動修正。\n"
        "請使用 Flask + YOLO，支援 CPU 執行，並考慮低光源與硬幣重疊的情境。」",
        size=13,
        color=INK,
        line_spacing=1.35,
    )
    add_round(slide, 2.25, 6.02, 2.3, 0.32, BLUE_SOFT)
    add_text(slide, 2.25, 6.04, 2.3, 0.28, "需求 → 規格書", size=9.5, color=BLUE, bold=True, align=PP_ALIGN.CENTER)

    add_round(slide, 6.5, 1.96, 6.17, 4.55, CARD, LINE)
    add_round(slide, 6.7, 2.14, 1.15, 0.34, BLUE_SOFT)
    add_text(slide, 6.7, 2.17, 1.15, 0.28, "輸出規格", size=10, color=BLUE, bold=True, align=PP_ALIGN.CENTER)
    add_text(slide, 6.72, 2.62, 5.6, 0.3, "ChatGPT 產出的規格書大綱", size=11.5, color=MUTED, bold=True)

    spec_items = [
        ("功能需求", "上傳、辨識、統計、手動修正、歷史紀錄"),
        ("技術架構", "Flask + YOLOv8 + ResNet18 + OpenCV + SQLite"),
        ("資料流程", "圖片 → 偵測 → 分類 → 統計 → 儲存"),
        ("API 路由", "/、/predict、/result/<id>、/history"),
        ("UI 頁面", "首頁、辨識結果頁、歷史紀錄頁"),
        ("驗收標準", "準確率、無漏抓、可修正、可重現"),
    ]
    for index, (title, body) in enumerate(spec_items):
        y = 3.02 + index * 0.55
        add_circle(slide, 6.72, y + 0.04, 0.28, BLUE, str(index + 1), size=9)
        add_text(slide, 7.12, y, 1.5, 0.28, title, size=11.5, color=NAVY, bold=True)
        add_text(slide, 8.62, y - 0.01, 3.85, 0.3, body, size=10.8, color=MUTED)

    add_round(slide, 0.65, 6.62, 12.02, 0.28, ORANGE_SOFT)
    add_text(
        slide,
        0.8,
        6.63,
        11.7,
        0.26,
        "規格書的價值：把「要做什麼」寫成可檢查的條目，程式碼才有明確的完成標準。",
        size=10.5,
        color=RGBColor(0x92, 0x4A, 0x00),
        bold=True,
    )
    add_notes(
        slide,
        "第二步是把需求變成規格。Prompt 只描述目標，ChatGPT 幫忙拆成功能、架構、路由與驗收標準。",
    )
    return slide


def slide_agent(prs):
    slide = content_slide(
        prs,
        "Step 3 / opencode Agent",
        "把規格交給 Agent，讓它把程式寫出來",
        "opencode 會讀規格、規劃檔案、產生程式碼，再透過測試與錯誤訊息自我修正",
        number=6,
    )

    tasks = [
        ("讀取規格", "理解功能需求、資料流程與驗收標準。", BLUE),
        ("規劃結構", "決定 app.py、設定檔、樣板與靜態資源的切分。", TEAL),
        ("產生程式碼", "逐一建立檔案，補上路由、推論流程與前端頁面。", ORANGE),
        ("測試與修正", "安裝套件、啟動服務、依錯誤訊息持續調整。", GREEN),
    ]
    for index, (title, body, color) in enumerate(tasks):
        y = 2.02 + index * 1.08
        if index < 3:
            line = slide.shapes.add_connector(
                MSO_CONNECTOR.STRAIGHT, Inches(1.12), Inches(y + 0.5), Inches(1.12), Inches(y + 1.06)
            )
            line.line.color.rgb = LINE
            line.line.width = Pt(2)
        add_circle(slide, 0.86, y, 0.52, color, str(index + 1), size=14)
        add_text(slide, 1.58, y - 0.02, 3.7, 0.3, title, size=14.5, color=NAVY, bold=True)
        add_text(slide, 1.58, y + 0.33, 4.35, 0.55, body, size=11, color=MUTED, line_spacing=1.04)

    add_round(slide, 6.3, 1.96, 6.37, 4.42, NAVY)
    add_circle(slide, 6.55, 2.16, 0.14, RGBColor(0xFF, 0x5F, 0x57))
    add_circle(slide, 6.78, 2.16, 0.14, RGBColor(0xFE, 0xBC, 0x2E))
    add_circle(slide, 7.01, 2.16, 0.14, RGBColor(0x28, 0xC8, 0x40))
    add_text(slide, 7.3, 2.1, 4.5, 0.26, "opencode — 終端機工作流程", size=10, color=RGBColor(0x93, 0xC5, 0xFD), bold=True)

    terminal = (
        "$ opencode\n"
        "> 讀取規格書與專案需求\n"
        "> 規劃檔案結構與模組\n"
        "> 產生 app.py / config.py / templates/\n"
        "> 安裝 requirements 並啟動測試\n"
        "> 依錯誤訊息修正 → 再測試\n"
        "✓ 可執行的 Flask 專案"
    )
    add_text(slide, 6.58, 2.58, 5.8, 2.95, terminal, size=13, color=RGBColor(0xD8, 0xE6, 0xF8), name=MONO, line_spacing=1.5)
    add_text(
        slide,
        6.58,
        5.68,
        5.7,
        0.5,
        "Agent 不是一次就完美，而是「產生 → 執行 → 修正」的反覆循環。",
        size=10.5,
        color=RGBColor(0x93, 0xC5, 0xFD),
        line_spacing=1.05,
    )

    add_round(slide, 0.65, 6.57, 12.02, 0.34, BLUE_SOFT)
    add_text(
        slide,
        0.82,
        6.6,
        11.7,
        0.28,
        "分工：人類負責定義需求與驗收；Agent 負責實作、測試與反覆修正。",
        size=10.8,
        color=BLUE,
        bold=True,
    )
    add_notes(
        slide,
        "第三步是把規格交給 opencode。重點不是神奇地一次生成，而是讓 Agent 能反覆測試與修正。",
    )
    return slide


def slide_structure(prs):
    slide = content_slide(
        prs,
        "Step 3 / Result",
        "Agent 產出的專案長什麼樣子",
        "規格中的每一項需求，都對應到一個實際檔案與模組",
        number=7,
    )

    add_round(slide, 0.65, 1.96, 5.25, 4.62, CARD, LINE)
    add_text(slide, 0.9, 2.12, 4.7, 0.28, "專案結構（簡化）", size=12, color=NAVY, bold=True)
    tree = (
        "coin/\n"
        "├─ app.py                 Flask 主程式\n"
        "├─ coin_classifier.py     ResNet18 分類器\n"
        "├─ config.py              參數與面額設定\n"
        "├─ best.pt                YOLO 模型權重\n"
        "├─ models/\n"
        "│   └─ coin_classifier.pt 面額分類器權重\n"
        "├─ templates/             首頁 / 結果 / 歷史\n"
        "├─ static/                CSS / JS / 上傳圖片\n"
        "├─ training/              訓練、評估、簡報腳本\n"
        "└─ requirements.txt       套件清單"
    )
    add_text(slide, 0.9, 2.55, 4.8, 3.9, tree, size=10.5, color=INK, name=MONO, line_spacing=1.28)

    cards = [
        ("app.py", "Flask 路由、YOLO 推論流程、後處理、金額統計與資料庫。", BLUE),
        ("coin_classifier.py", "載入 ResNet18 權重，對每枚硬幣重新判斷面額。", TEAL),
        ("config.py", "集中管理模型路徑、信心門檻、低光源與面額設定。", ORANGE),
        ("templates / static", "上傳、結果修正、歷史紀錄頁面與前端互動。", GREEN),
    ]
    for index, (title, body, color) in enumerate(cards):
        x = 6.12 + (index % 2) * 3.35
        y = 1.96 + (index // 2) * 2.38
        add_round(slide, x, y, 3.15, 2.18, CARD, LINE)
        add_rect(slide, x, y, 0.07, 2.18, color)
        add_text(slide, x + 0.22, y + 0.18, 2.75, 0.32, title, size=12.5, color=color, bold=True, name=MONO)
        add_text(slide, x + 0.22, y + 0.66, 2.72, 1.35, body, size=10.8, color=MUTED, line_spacing=1.08)

    add_text(
        slide,
        6.12,
        6.48,
        6.55,
        0.35,
        "training/ 內含訓練、評估與簡報腳本，讓整份成果可以重現與延伸。",
        size=10.5,
        color=MUTED,
    )
    add_notes(
        slide,
        "這是 Agent 產出的專案結構。每個檔案都有單一職責，讓後續修改與展示都比較容易。",
    )
    return slide


def slide_deploy_compare(prs):
    slide = content_slide(
        prs,
        "Step 4 / Deployment",
        "已部署到免費平台：Streamlit Community Cloud",
        "免 Docker、免信用卡、約 2.7 GB RAM、提供公開網址",
        number=8,
    )

    add_round(slide, 0.65, 1.9, 12.02, 0.62, ORANGE_SOFT)
    add_circle(slide, 0.88, 2.05, 0.3, ORANGE, "!", size=13)
    add_text(
        slide,
        1.3,
        1.99,
        11.1,
        0.44,
        "目前狀態：已部署於 Streamlit Community Cloud（免費方案）；以下為平台比較。",
        size=12.5,
        color=RGBColor(0x92, 0x4A, 0x00),
        bold=True,
        anchor=MSO_ANCHOR.MIDDLE,
    )

    data = [
        ["平台", "免費方案重點", "適合度"],
        ["Streamlit Community Cloud", "免 Docker、約 2.7 GB RAM、公開網址、git push 自動部署", {"text": "✓ 本專案採用", "color": GREEN, "bold": True}],
        ["Hugging Face Spaces（Docker）", "2026 年起免費帳號需 PRO 才能用 Docker／Gradio", {"text": "△ 需付費", "color": ORANGE, "bold": True}],
        ["Google Cloud Run", "每月免費額度、需信用卡、支援 Docker", {"text": "△ 需信用卡", "color": ORANGE, "bold": True}],
        ["Render", "免費 Web Service 僅 512 MB RAM", {"text": "✗ 記憶體不足", "color": RED, "bold": True}],
        ["Vercel / Netlify", "Serverless，不適合 PyTorch 與持久檔案", {"text": "✗ 不建議", "color": RED, "bold": True}],
        ["PythonAnywhere", "免費方案限制套件與資源", {"text": "✗ 不建議", "color": RED, "bold": True}],
    ]
    add_table(slide, 0.65, 2.72, 12.02, data, [3.95, 5.15, 2.92], row_height=0.51, font_size=11.5)

    add_text(
        slide,
        0.65,
        6.42,
        12.0,
        0.5,
        f"公開網址：{PUBLIC_URL}",
        size=11.5,
        color=MUTED,
    )
    add_notes(
        slide,
        f"目前已部署在 Streamlit Community Cloud，公開網址：{PUBLIC_URL}。免費平台的主要限制是記憶體與休眠。",
    )
    return slide


def slide_deploy_steps(prs):
    slide = content_slide(
        prs,
        "Step 4 / How To",
        "實際做法：Streamlit Community Cloud（免 Docker）",
        "已完成部署；免費、免信用卡、提供公開網址",
        number=9,
    )

    steps = [
        ("連接 GitHub", "以 GitHub 登入 Streamlit Cloud，授權讀取 repo。"),
        ("選擇 repo 與分支", "zxc995116-commits/coin、main。"),
        ("指定啟動檔案", "streamlit_app.py。"),
        ("進階設定", "Python 3.13；App URL 設為 taiwan-coin-ai-zxc995116。"),
        ("按下 Deploy", "首次建置安裝 PyTorch，約 5～10 分鐘；已完成。"),
    ]
    for index, (title, body) in enumerate(steps):
        y = 1.98 + index * 0.84
        add_circle(slide, 0.78, y, 0.44, BLUE, str(index + 1), size=13)
        add_text(slide, 1.38, y - 0.02, 4.6, 0.28, title, size=13, color=NAVY, bold=True)
        add_text(slide, 1.38, y + 0.29, 4.75, 0.46, body, size=10.5, color=MUTED, line_spacing=1.02)

    add_round(slide, 6.42, 1.98, 6.25, 4.2, NAVY)
    add_text(slide, 6.68, 2.14, 5.7, 0.28, "部署設定", size=11, color=RGBColor(0x93, 0xC5, 0xFD), bold=True, name=MONO)
    deploy_settings = (
        "Repository   zxc995116-commits/coin\n"
        "Branch       main\n"
        "Main file    streamlit_app.py\n"
        "App URL      taiwan-coin-ai-zxc995116\n"
        "Python       3.13\n"
        "Visibility   Public\n"
        "\n"
        "requirements.txt  → 安裝 CPU 版 PyTorch\n"
        "packages.txt      → OpenCV 系統函式庫"
    )
    add_text(slide, 6.68, 2.55, 5.75, 2.7, deploy_settings, size=10.8, color=RGBColor(0xD8, 0xE6, 0xF8), name=MONO, line_spacing=1.32)
    add_round(slide, 6.68, 5.32, 5.72, 0.62, RGBColor(0x14, 0x2E, 0x54))
    add_text(
        slide,
        6.86,
        5.4,
        5.4,
        0.48,
        "Streamlit 會自動安裝 requirements.txt；\n首次 Build 需下載 PyTorch，約 5～10 分鐘。",
        size=9.6,
        color=RGBColor(0x93, 0xC5, 0xFD),
        line_spacing=1.05,
    )

    add_round(slide, 0.65, 6.38, 12.02, 0.5, RED_SOFT)
    add_text(
        slide,
        0.85,
        6.46,
        11.6,
        0.36,
        "免費方案約 2.7 GB RAM；12 小時沒人用會休眠，喚醒後即可繼續使用，重新啟動後 Session 紀錄會清空。",
        size=10.2,
        color=RGBColor(0x9B, 0x1C, 0x1C),
        bold=True,
        anchor=MSO_ANCHOR.MIDDLE,
    )
    add_notes(
        slide,
        "這是實際可照做的部署流程：連接 GitHub、選擇 streamlit_app.py、按下 Deploy。免 Docker，也不需要設定伺服器。",
    )
    return slide


def slide_deploy_checklist(prs):
    slide = content_slide(
        prs,
        "Step 4 / Checklist",
        "部署設定：這 5 件事已完成",
        "免費平台能跑，這幾個設定是關鍵",
        number=10,
    )

    items = [
        ("啟動檔案", "根目錄的 streamlit_app.py；Streamlit 啟動時會自動執行。", BLUE),
        ("套件設定", "requirements.txt 指定 CPU 版 PyTorch；packages.txt 安裝 OpenCV 系統函式庫。", PURPLE),
        ("模型檔案", "best.pt 與 models/coin_classifier.pt 已納入 repo（約 52 MB），部署時直接帶上。", ORANGE),
        ("資源設定", "CPU 推論即可；免費方案約 2.7 GB RAM，不需要 GPU。", TEAL),
        ("後續更新", "git push 到 main 後，Streamlit 自動重新部署；也可按 Reboot 手動重啟。", GREEN),
    ]
    for index, (title, body, color) in enumerate(items):
        y = 1.98 + index * 0.9
        add_round(slide, 0.78, y, 11.78, 0.74, CARD, LINE)
        add_rect(slide, 0.78, y, 0.07, 0.74, color)
        add_circle(slide, 1.0, y + 0.17, 0.4, color, "✓", size=13)
        add_text(slide, 1.58, y + 0.08, 2.3, 0.3, title, size=13, color=NAVY, bold=True)
        add_text(slide, 3.85, y + 0.1, 8.45, 0.58, body, size=11.2, color=MUTED, line_spacing=1.03, anchor=MSO_ANCHOR.MIDDLE)

    add_text(
        slide,
        0.78,
        6.6,
        11.8,
        0.35,
        "目前已可用公開網址展示；免費方案對課堂 Demo 與小型展示已足夠。",
        size=11.2,
        color=BLUE,
        bold=True,
    )
    add_notes(
        slide,
        f"這五項是部署設定。模型已納入 repo，Streamlit 會直接使用；之後只要 git push 就會自動更新。公開網址：{PUBLIC_URL}",
    )
    return slide


def slide_stack(prs):
    slide = content_slide(
        prs,
        "Reference / Tech Stack",
        "全部套件與技術一覽",
        "以下皆為本專案 requirements.txt 與 requirements-tools.txt 實際使用的版本",
        number=11,
    )

    data = [
        ["類別", "套件 / 技術", "在本專案中的用途"],
        [{"text": "Web 後端", "color": BLUE, "bold": True}, "Streamlit 1.68.0、Flask 3.1.3、Werkzeug 3.1.9", "Streamlit 上傳介面；Flask 本機版路由與樣板"],
        [{"text": "AI 物件偵測", "color": ORANGE, "bold": True}, "Ultralytics 8.4.224（YOLOv8n）", "找出每枚硬幣的位置，並初判面額"],
        [{"text": "面額分類", "color": TEAL, "bold": True}, "PyTorch 2.15.0、TorchVision 0.29.2（ResNet18）", "第二階段修正 1／5／10／50 元混淆"],
        [{"text": "影像處理", "color": GREEN, "bold": True}, "OpenCV 5.1.0.95、Pillow 13.0.0、NumPy 2.5.5", "讀圖、低光源增強、裁切、標註與驗證"],
        [{"text": "資料儲存", "color": PURPLE, "bold": True}, "SQLite（本機 Flask 版）、Streamlit Session State", "本機歷史紀錄；部署版保留本次瀏覽階段"],
        [{"text": "前端介面", "color": BLUE, "bold": True}, "Streamlit 元件、HTML／Jinja2、Bootstrap 5.3.3", "上傳、結果顯示、下載與互動效果"],
        [{"text": "訓練與簡報", "color": MUTED, "bold": True}, "python-pptx 1.0.2、Matplotlib 3.11.2、XlsxWriter、lxml", "訓練圖表、評估報表與簡報輸出"],
    ]
    add_table(slide, 0.65, 1.9, 12.02, data, [2.05, 5.85, 4.12], row_height=0.52, font_size=11.2)

    add_round(slide, 0.65, 6.2, 12.02, 0.52, BLUE_SOFT)
    add_text(
        slide,
        0.85,
        6.3,
        11.6,
        0.32,
        "執行環境：Windows 11 + Python 3.13 + CPU；不需要 NVIDIA GPU 也能完成訓練與推論。",
        size=10.8,
        color=BLUE,
        bold=True,
    )
    add_notes(
        slide,
        "這一頁是給聽眾的技術索引：部署版用 Streamlit，本機版保留 Flask；AI、影像與工具鏈版本都與 requirements 一致。",
    )
    return slide


def make_qr(url: str):
    try:
        import qrcode

        path = ASSETS / "dataset_qr.png"
        qr = qrcode.QRCode(box_size=10, border=1)
        qr.add_data(url)
        qr.make(fit=True)
        try:
            image = qr.make_image(fill_color="#0B1F3A", back_color="white")
        except Exception:
            image = qr.make_image()
        image.save(path)
        return path
    except Exception:
        return None


def slide_data_source(prs):
    slide = content_slide(
        prs,
        "Reference / Dataset",
        "訓練資料來源與授權",
        "公開資料集讓專案可以重現；使用前請確認原始專案的授權條款",
        number=12,
    )

    qr_path = make_qr(DATA_URL)

    add_round(slide, 0.65, 1.98, 6.0, 3.95, CARD, LINE)
    add_text(slide, 0.9, 2.15, 5.5, 0.28, "Roboflow Universe", size=11, color=BLUE, bold=True)
    add_text(slide, 0.9, 2.48, 5.5, 0.4, "Taiwan Coin Recognition", size=18, color=NAVY, bold=True)
    add_text(
        slide,
        0.9,
        3.05,
        3.7,
        1.25,
        DATA_URL,
        size=9.8,
        color=BLUE,
        bold=True,
        line_spacing=1.15,
    )
    add_text(slide, 0.9, 4.35, 3.7, 0.3, "掃描 QR Code 開啟資料集", size=9.8, color=MUTED)
    if qr_path:
        add_image_fit(slide, qr_path, 4.45, 2.55, 1.9, 1.9)

    details = [
        ("影像數量", "2,106 張，解析度 512 × 512"),
        ("面額類別", "1 元、5 元、10 元、50 元、其他 coin"),
        ("資料切分", "Train 1,473 / Valid 420 / Test 213"),
        ("標註格式", "YOLO txt：class_id + normalized bbox"),
    ]
    for index, (label, value) in enumerate(details):
        y = 2.02 + index * 0.93
        add_round(slide, 6.85, y, 5.82, 0.78, CARD, LINE)
        add_text(slide, 7.08, y + 0.11, 1.2, 0.26, label, size=10, color=MUTED, bold=True)
        add_text(slide, 8.25, y + 0.09, 4.2, 0.58, value, size=11.8, color=NAVY, bold=True, anchor=MSO_ANCHOR.MIDDLE)

    add_round(slide, 6.85, 5.85, 5.82, 0.62, ORANGE_SOFT)
    add_text(
        slide,
        7.05,
        5.94,
        5.45,
        0.46,
        "公開展示或再利用前，請先確認 Roboflow 專案的授權；\n本專案僅供教學與專題展示。",
        size=9.6,
        color=RGBColor(0x92, 0x4A, 0x00),
        line_spacing=1.06,
    )
    add_text(
        slide,
        0.9,
        6.15,
        5.5,
        0.35,
        "可從 Roboflow 重新下載 YOLO 格式資料集",
        size=9.5,
        color=MUTED,
    )
    add_notes(
        slide,
        "資料來源頁把網址、QR code、資料量與授權提醒放在一起，方便聽眾會後掃描與查找。",
    )
    return slide


def slide_conclusion(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    background = slide.background.fill
    background.solid()
    background.fore_color.rgb = NAVY

    circle = slide.shapes.add_shape(
        MSO_SHAPE.OVAL, Inches(7.94), Inches(2.11), Inches(5.4), Inches(5.4)
    )
    circle.fill.solid()
    circle.fill.fore_color.rgb = NAVY_2
    circle.line.fill.background()

    add_text(slide, 0.78, 0.85, 8.0, 0.3, "SUMMARY", size=11.5, color=RGBColor(0x7F, 0xB0, 0xFF), bold=True)
    add_text(slide, 0.78, 1.28, 9.8, 0.9, "從資料到程式，再到部署", size=34, color=WHITE, bold=True)
    add_text(
        slide,
        0.8,
        2.18,
        8.8,
        0.4,
        "四個步驟，把一個想法變成可運作的 AI 網頁應用。",
        size=16,
        color=RGBColor(0xC9, 0xDA, 0xF0),
    )

    metrics = [
        ("2,106", "張訓練影像"),
        ("98.22%", "面額正確率"),
        ("0", "驗證集漏抓 / 誤抓"),
    ]
    for index, (value, label) in enumerate(metrics):
        x = 0.8 + index * 2.55
        add_round(slide, x, 2.95, 2.35, 1.12, RGBColor(0x14, 0x2E, 0x54), RGBColor(0x2C, 0x4C, 0x7A))
        add_text(slide, x + 0.18, 3.05, 2.0, 0.45, value, size=22, color=WHITE, bold=True)
        add_text(slide, x + 0.18, 3.55, 2.0, 0.3, label, size=9.8, color=RGBColor(0x9F, 0xB8, 0xD8))

    add_text(slide, 0.8, 4.35, 8.0, 0.3, "成果與下一步", size=13, color=ORANGE, bold=True)
    next_steps = [
        f"已完成 Streamlit 免費部署，公開網址：{PUBLIC_URL}",
        "收集實際拍攝的低光源與重疊案例，持續補強模型。",
        "把使用者的手動修正回流成訓練資料，形成主動學習循環。",
    ]
    for index, text in enumerate(next_steps):
        y = 4.78 + index * 0.5
        add_circle(slide, 0.82, y + 0.06, 0.13, ORANGE)
        add_text(slide, 1.08, y, 8.3, 0.4, text, size=12.5, color=RGBColor(0xD8, 0xE6, 0xF8))

    add_text(slide, 0.8, 6.55, 6.0, 0.4, "Q & A", size=22, color=ORANGE, bold=True)
    add_text(slide, 0.82, 7.0, 8.0, 0.3, "謝謝聆聽 · Taiwan Coin AI", size=10.5, color=RGBColor(0x9F, 0xB8, 0xD8))
    add_notes(
        slide,
        f"結尾：四個步驟都完成了，專案已上線；公開網址：{PUBLIC_URL}。之後可以用實際使用資料持續改善。",
    )
    return slide


def main():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    slide_title(prs)
    slide_overview(prs)
    slide_dataset(prs)
    slide_data_format(prs)
    slide_spec(prs)
    slide_agent(prs)
    slide_structure(prs)
    slide_deploy_compare(prs)
    slide_deploy_steps(prs)
    slide_deploy_checklist(prs)
    slide_stack(prs)
    slide_data_source(prs)
    slide_conclusion(prs)

    prs.save(OUTPUT)
    print(f"saved {OUTPUT} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    main()
