"""產生「專案製作過程」易讀版簡報（大字、少字、單一重點）。

用法：
    python training\\build_simple_process_presentation.py

輸出：
    Taiwan_Coin_AI_製作過程_易讀版.pptx
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "ppt_assets"
ASSETS.mkdir(exist_ok=True)
OUTPUT = ROOT / "Taiwan_Coin_AI_製作過程_易讀版.pptx"

DATA_URL = "https://universe.roboflow.com/project-gi8rw/taiwan-coin-recognition"

# 部署後的公開網址。若 Streamlit 子網域不同，改這一行後重新產生簡報即可。
PUBLIC_URL = "https://taiwan-coin-ai-zxc995116.streamlit.app"
REPO_URL = "https://github.com/zxc995116-commits/coin"

NAVY = RGBColor(0x0B, 0x1F, 0x3A)
NAVY_2 = RGBColor(0x16, 0x33, 0x5C)
BLUE = RGBColor(0x25, 0x63, 0xEB)
BLUE_SOFT = RGBColor(0xE8, 0xF1, 0xFF)
TEAL = RGBColor(0x0D, 0x94, 0x88)
TEAL_SOFT = RGBColor(0xE6, 0xF7, 0xF4)
ORANGE = RGBColor(0xEA, 0x58, 0x0C)
ORANGE_SOFT = RGBColor(0xFF, 0xF1, 0xE6)
PURPLE = RGBColor(0x7C, 0x3A, 0xED)
PURPLE_SOFT = RGBColor(0xF3, 0xEC, 0xFF)
RED = RGBColor(0xDC, 0x26, 0x26)
RED_SOFT = RGBColor(0xFD, 0xEC, 0xEC)
GREEN = RGBColor(0x16, 0xA3, 0x4A)
GREEN_SOFT = RGBColor(0xE8, 0xF6, 0xEE)
INK = RGBColor(0x1B, 0x2A, 0x41)
MUTED = RGBColor(0x64, 0x74, 0x8B)
LINE = RGBColor(0xE2, 0xE8, 0xF0)
PAGE = RGBColor(0xFF, 0xFF, 0xFF)
CARD = RGBColor(0xF7, 0xF9, 0xFC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "Microsoft JhengHei"
MONO = "Consolas"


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
    size=18,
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
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(1)
    shape.shadow.inherit = False
    return shape


def add_round(slide, x, y, w, h, fill, line=None, radius=0.1):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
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
        shape.line.width = Pt(1)
    shape.shadow.inherit = False
    return shape


def add_circle(slide, x, y, d, fill, text=None, size=16, color=WHITE):
    shape = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.fill.background()
    shape.shadow.inherit = False
    if text is not None:
        add_text(
            slide,
            x,
            y,
            d,
            d,
            text,
            size=size,
            color=color,
            bold=True,
            align=PP_ALIGN.CENTER,
            anchor=MSO_ANCHOR.MIDDLE,
        )
    return shape


def add_arrow(slide, x, y, w=0.6, h=0.5, color=RGBColor(0xC7, 0xD2, 0xE0)):
    shape = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()
    shape.shadow.inherit = False
    return shape


def add_image_fit(slide, path, x, y, w, h):
    if not path or not Path(path).exists():
        return None
    with Image.open(path) as image:
        image_w, image_h = image.size
    scale = min(w / image_w, h / image_h)
    draw_w = image_w * scale
    draw_h = image_h * scale
    left = x + (w - draw_w) / 2
    top = y + (h - draw_h) / 2
    return slide.shapes.add_picture(str(path), Inches(left), Inches(top), Inches(draw_w), Inches(draw_h))


def add_footer(slide, number):
    add_text(slide, 0.65, 7.02, 8.0, 0.25, "台幣硬幣 AI · 製作過程", size=10, color=MUTED)
    add_text(slide, 11.8, 7.02, 0.9, 0.25, str(number), size=10, color=MUTED, align=PP_ALIGN.RIGHT)


def page(prs, kicker, title, subtitle=None, number=None, color=BLUE):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    background = slide.background.fill
    background.solid()
    background.fore_color.rgb = PAGE

    add_round(slide, 0.65, 0.55, 1.5, 0.36, color)
    add_text(slide, 0.65, 0.58, 1.5, 0.32, kicker, size=11, color=WHITE, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    add_text(slide, 0.65, 1.08, 12.0, 0.75, title, size=38, color=NAVY, bold=True)
    if subtitle:
        add_text(slide, 0.67, 1.86, 11.9, 0.4, subtitle, size=18, color=MUTED)
    if number is not None:
        add_footer(slide, number)
    return slide


def add_notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def ensure_qr():
    path = ASSETS / "dataset_qr.png"
    if path.exists():
        return path
    try:
        import qrcode

        qr = qrcode.QRCode(box_size=10, border=1)
        qr.add_data(DATA_URL)
        qr.make(fit=True)
        qr.make_image(fill_color="#0B1F3A", back_color="white").save(path)
        return path
    except Exception:
        return None


# ---------------------------------------------------------------------------
# 1. 封面
# ---------------------------------------------------------------------------
def slide_cover(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    background = slide.background.fill
    background.solid()
    background.fore_color.rgb = NAVY

    add_text(slide, 0.85, 0.9, 8.0, 0.35, "PROJECT STORY · 2026", size=14, color=RGBColor(0x7F, 0xB0, 0xFF), bold=True)
    add_text(slide, 0.82, 1.55, 10.0, 1.0, "台幣硬幣 AI", size=54, color=WHITE, bold=True)
    add_text(slide, 0.82, 2.55, 10.0, 1.2, "製作過程", size=64, color=WHITE, bold=True)
    add_text(slide, 0.85, 3.85, 9.0, 0.5, "從資料、規格、程式，到免費上線", size=24, color=RGBColor(0xC9, 0xDA, 0xF0))
    add_rect(slide, 0.88, 4.65, 1.5, 0.08, ORANGE)

    steps = [
        ("1", "蒐集資料", BLUE),
        ("2", "產生規格", TEAL),
        ("3", "產生程式", ORANGE),
        ("4", "部署上線", PURPLE),
    ]
    for index, (number, label, color) in enumerate(steps):
        x = 0.85 + index * 2.95
        add_round(slide, x, 5.15, 2.65, 0.8, RGBColor(0x14, 0x2E, 0x54), RGBColor(0x2C, 0x4C, 0x7A))
        add_circle(slide, x + 0.16, 5.33, 0.44, color, number, size=13)
        add_text(slide, x + 0.72, 5.33, 1.8, 0.44, label, size=16, color=WHITE, bold=True, anchor=MSO_ANCHOR.MIDDLE)

    add_text(slide, 0.85, 6.45, 8.0, 0.35, "9 頁看懂整個專案", size=12, color=RGBColor(0x9F, 0xB8, 0xD8))
    add_notes(slide, "開場：用最少的字，說明這個專案從資料到上線的四個步驟。")
    return slide


# ---------------------------------------------------------------------------
# 2. 流程總覽
# ---------------------------------------------------------------------------
def slide_flow(prs):
    slide = page(prs, "THE PROCESS", "四個步驟，完成一個網站", "每一步都只有一個任務", number=2)

    items = [
        ("01", "蒐集資料", "取得 2,106 張已標註照片", BLUE, BLUE_SOFT),
        ("02", "產生規格", "用 ChatGPT 寫成清單", TEAL, TEAL_SOFT),
        ("03", "產生程式", "交給 opencode Agent", ORANGE, ORANGE_SOFT),
        ("04", "部署上線", "已部署到免費平台", PURPLE, PURPLE_SOFT),
    ]
    for index, (number, label, note, color, soft) in enumerate(items):
        x = 0.65 + index * 3.08
        add_round(slide, x, 2.3, 2.72, 2.55, CARD, LINE)
        add_text(slide, x + 0.25, 2.5, 1.5, 0.5, number, size=26, color=color, bold=True)
        add_text(slide, x + 0.25, 3.1, 2.25, 0.5, label, size=23, color=NAVY, bold=True)
        add_text(slide, x + 0.25, 3.75, 2.25, 0.75, note, size=14, color=MUTED, line_spacing=1.15)
        if index < 3:
            add_arrow(slide, x + 2.76, 3.35, 0.28, 0.45)

    add_round(slide, 0.65, 5.35, 12.0, 0.85, NAVY)
    add_text(
        slide,
        0.65,
        5.35,
        12.0,
        0.85,
        "資料  →  規格  →  程式  →  上線",
        size=24,
        color=WHITE,
        bold=True,
        align=PP_ALIGN.CENTER,
        anchor=MSO_ANCHOR.MIDDLE,
    )
    add_text(slide, 0.67, 6.55, 11.8, 0.35, "前一步的產出，就是下一步的輸入。", size=15, color=MUTED)
    add_notes(slide, "先給大家一張地圖：四個步驟、四個產出。")
    return slide


# ---------------------------------------------------------------------------
# 3. 步驟 1
# ---------------------------------------------------------------------------
def slide_data(prs):
    slide = page(prs, "STEP 1", "先有資料，才有 AI", "使用 Roboflow 公開的台灣硬幣資料集", number=3, color=BLUE)

    add_text(slide, 0.7, 2.3, 5.0, 1.55, "2,106", size=92, color=BLUE, bold=True)
    add_text(slide, 0.75, 3.92, 4.8, 0.5, "張已標註照片", size=26, color=NAVY, bold=True)
    add_text(slide, 0.75, 4.52, 4.8, 0.4, "每張都框好位置與答案", size=15, color=MUTED)

    rows = [
        ("5 種面額", "1、5、10、50 元與其他", TEAL),
        ("已經標好", "每枚硬幣的位置與面額", ORANGE),
        ("公開可用", "Roboflow Universe 資料集", PURPLE),
    ]
    for index, (title, note, color) in enumerate(rows):
        y = 2.35 + index * 1.15
        add_circle(slide, 6.1, y + 0.12, 0.2, color)
        add_text(slide, 6.5, y, 5.9, 0.4, title, size=22, color=NAVY, bold=True)
        add_text(slide, 6.5, y + 0.42, 5.9, 0.4, note, size=15, color=MUTED)

    add_round(slide, 0.65, 5.95, 12.0, 0.85, BLUE_SOFT)
    add_image_fit(slide, ensure_qr(), 0.8, 6.05, 0.65, 0.65)
    add_text(slide, 1.6, 6.05, 2.2, 0.3, "訓練資料網址", size=11, color=BLUE, bold=True)
    add_text(slide, 1.6, 6.33, 7.2, 0.35, DATA_URL, size=13, color=NAVY, bold=True)
    add_text(slide, 8.95, 6.1, 3.5, 0.28, "Train 1,473 / Valid 420 / Test 213", size=10.5, color=MUTED, align=PP_ALIGN.RIGHT)
    add_notes(slide, "第一步：資料。2,106 張已標註照片、5 種面額，來源是 Roboflow。")
    return slide


# ---------------------------------------------------------------------------
# 4. 步驟 2
# ---------------------------------------------------------------------------
def slide_spec(prs):
    slide = page(prs, "STEP 2", "用 ChatGPT 把想法變成規格", "先寫清楚「要做什麼」", number=4, color=TEAL)

    add_round(slide, 0.65, 2.2, 5.25, 3.55, BLUE_SOFT)
    add_text(slide, 0.95, 2.42, 4.6, 0.35, "我的想法", size=15, color=BLUE, bold=True)
    ideas = ["上傳一張照片", "自動辨識與計價", "可以修正、看歷史"]
    for index, text in enumerate(ideas):
        y = 3.05 + index * 0.78
        add_circle(slide, 0.98, y + 0.1, 0.16, BLUE)
        add_text(slide, 1.3, y, 4.3, 0.5, text, size=21, color=NAVY, bold=True)

    add_arrow(slide, 6.05, 3.6, 0.7, 0.6, TEAL)

    add_round(slide, 6.95, 2.2, 5.73, 3.55, TEAL_SOFT)
    add_text(slide, 7.25, 2.42, 5.0, 0.35, "ChatGPT 產出規格書", size=15, color=TEAL, bold=True)
    specs = ["功能需求", "技術架構", "頁面流程", "驗收標準"]
    for index, text in enumerate(specs):
        y = 2.95 + index * 0.65
        add_circle(slide, 7.28, y + 0.08, 0.16, TEAL)
        add_text(slide, 7.6, y, 4.7, 0.4, text, size=20, color=NAVY, bold=True)

    add_text(slide, 0.67, 6.2, 11.8, 0.5, "規格書，就是交給 Agent 的施工說明。", size=20, color=NAVY, bold=True)
    add_notes(slide, "第二步：把需求交給 ChatGPT，整理成功能、架構、頁面與驗收標準。")
    return slide


# ---------------------------------------------------------------------------
# 5. 步驟 3
# ---------------------------------------------------------------------------
def slide_code(prs):
    slide = page(prs, "STEP 3", "把規格交給 opencode Agent", "Agent 會建檔、寫程式、測試、修正", number=5, color=ORANGE)

    add_round(slide, 0.65, 2.2, 3.3, 3.5, ORANGE_SOFT)
    add_text(slide, 0.92, 2.42, 2.8, 0.35, "輸入", size=13, color=ORANGE, bold=True)
    add_text(slide, 0.92, 2.85, 2.8, 0.6, "規格書", size=28, color=NAVY, bold=True)
    for index in range(5):
        y = 3.7 + index * 0.3
        width = 2.4 if index < 4 else 1.7
        add_round(slide, 0.92, y, width, 0.12, RGBColor(0xF3, 0xC9, 0xA8), radius=0.5)
    add_text(slide, 0.92, 5.05, 2.8, 0.35, "功能、架構、頁面", size=13, color=MUTED)

    add_arrow(slide, 4.15, 3.65, 0.65, 0.55, ORANGE)

    files = [
        ("app.py", "網站主程式", BLUE),
        ("coin_classifier.py", "判斷面額", TEAL),
        ("templates/", "三個網頁", PURPLE),
        ("config.py", "參數設定", ORANGE),
    ]
    for index, (name, note, color) in enumerate(files):
        x = 5.05 + (index % 2) * 3.78
        y = 2.2 + (index // 2) * 1.75
        add_round(slide, x, y, 3.45, 1.45, CARD, LINE)
        add_rect(slide, x, y, 0.08, 1.45, color)
        add_text(slide, x + 0.28, y + 0.28, 3.0, 0.4, name, size=18, color=NAVY, bold=True, name=MONO)
        add_text(slide, x + 0.28, y + 0.82, 3.0, 0.35, note, size=15, color=MUTED)

    add_round(slide, 0.65, 6.0, 12.0, 0.7, NAVY)
    add_text(
        slide,
        0.65,
        6.0,
        12.0,
        0.7,
        "$ opencode    →    ✓ 可執行的專案",
        size=17,
        color=WHITE,
        bold=True,
        name=MONO,
        align=PP_ALIGN.CENTER,
        anchor=MSO_ANCHOR.MIDDLE,
    )
    add_notes(slide, "第三步：把規格交給 opencode，Agent 產生檔案、寫程式，再測試修正。")
    return slide


# ---------------------------------------------------------------------------
# 6. 步驟 4：推薦平台
# ---------------------------------------------------------------------------
def slide_deploy(prs):
    slide = page(prs, "STEP 4", "已部署到免費平台，大家都能用", "Streamlit Community Cloud · 免 Docker · 免費", number=6, color=PURPLE)

    add_round(slide, 0.65, 2.2, 12.0, 3.55, CARD, LINE)
    add_rect(slide, 0.65, 2.2, 0.12, 3.55, PURPLE)

    add_round(slide, 1.0, 2.45, 1.15, 0.38, GREEN_SOFT)
    add_text(slide, 1.0, 2.48, 1.15, 0.32, "已上線", size=11, color=GREEN, bold=True, align=PP_ALIGN.CENTER)

    add_text(slide, 1.0, 2.95, 10.8, 0.7, "Streamlit Community Cloud", size=38, color=NAVY, bold=True)
    add_text(slide, 1.0, 3.7, 10.6, 0.4, "免 Docker、免信用卡；其他人打開網址就能用。", size=18, color=MUTED)

    badges = [("免費", PURPLE, PURPLE_SOFT), ("公開網址", TEAL, TEAL_SOFT), ("2.7 GB RAM", ORANGE, ORANGE_SOFT)]
    for index, (text, color, soft) in enumerate(badges):
        x = 1.0 + index * 2.35
        add_round(slide, x, 4.25, 2.05, 0.48, soft)
        add_text(slide, x, 4.25, 2.05, 0.48, text, size=15, color=color, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    add_text(slide, 1.0, 4.95, 10.8, 0.3, "公開網址", size=13, color=MUTED, bold=True)
    add_round(slide, 1.0, 5.27, 10.9, 0.45, BLUE_SOFT)
    add_text(slide, 1.0, 5.27, 10.9, 0.45, PUBLIC_URL, size=16, color=BLUE, bold=True, name=MONO, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    add_text(slide, 0.67, 5.95, 11.8, 0.35, "免費版 12 小時沒人用會休眠，第一次開啟需要幾十秒喚醒。", size=14, color=MUTED)
    add_text(slide, 0.67, 6.35, 11.8, 0.4, "上傳照片 → 自動辨識 → 顯示硬幣數量與總金額", size=18, color=NAVY, bold=True)
    add_notes(slide, f"第四步：已完成部署。公開網址：{PUBLIC_URL}\nGitHub repo：{REPO_URL}")
    return slide


# ---------------------------------------------------------------------------
# 7. 部署 3 步驟
# ---------------------------------------------------------------------------
def slide_deploy_steps(prs):
    slide = page(prs, "STEP 4 · HOW", "部署 3 步，已經完成", "下次更新時，只要 git push 就會自動重新部署", number=7, color=PURPLE)

    add_round(slide, 11.0, 0.55, 1.55, 0.36, GREEN_SOFT)
    add_text(slide, 11.0, 0.58, 1.55, 0.32, "✓ 已完成", size=11, color=GREEN, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    steps = [
        ("1", "連接 GitHub repo", "已連結 zxc995116-commits/coin", BLUE),
        ("2", "選擇啟動檔案", "已設定 streamlit_app.py", TEAL),
        ("3", "按下 Deploy 並設為公開", "建置完成後按 Share → Make this app public", ORANGE),
    ]
    for index, (number, title, note, color) in enumerate(steps):
        y = 2.15 + index * 1.25
        add_round(slide, 0.65, y, 12.0, 1.0, CARD, LINE)
        add_circle(slide, 0.9, y + 0.18, 0.62, color, number, size=20)
        add_text(slide, 1.75, y + 0.14, 5.0, 0.4, title, size=23, color=NAVY, bold=True)
        add_text(slide, 1.75, y + 0.58, 10.5, 0.35, note, size=15, color=MUTED)

    add_round(slide, 0.65, 6.0, 12.0, 0.62, NAVY)
    add_text(
        slide,
        0.65,
        6.0,
        12.0,
        0.62,
        "git push → Streamlit 自動重新部署",
        size=15,
        color=WHITE,
        bold=True,
        name=MONO,
        align=PP_ALIGN.CENTER,
        anchor=MSO_ANCHOR.MIDDLE,
    )
    add_text(slide, 0.67, 6.78, 11.8, 0.3, "免費版會休眠，喚醒後即可繼續使用。", size=13, color=MUTED)
    add_notes(slide, f"實際部署只有三個動作：連接 GitHub、選擇 streamlit_app.py、按下 Deploy。\n公開網址：{PUBLIC_URL}")
    return slide


# ---------------------------------------------------------------------------
# 8. 技術與套件
# ---------------------------------------------------------------------------
def slide_stack(prs):
    slide = page(prs, "TECH", "用了哪些技術？", "六個名詞，一句話看懂", number=8, color=BLUE)

    stack = [
        ("Streamlit", "網站介面（部署版）", BLUE, BLUE_SOFT),
        ("YOLOv8", "找出硬幣", ORANGE, ORANGE_SOFT),
        ("ResNet18", "判斷面額", TEAL, TEAL_SOFT),
        ("OpenCV", "影像處理", PURPLE, PURPLE_SOFT),
        ("PyTorch", "深度學習引擎", GREEN, RGBColor(0xE8, 0xF6, 0xEE)),
        ("Flask", "本機版後端", BLUE, BLUE_SOFT),
    ]
    for index, (name, note, color, soft) in enumerate(stack):
        x = 0.65 + (index % 3) * 4.1
        y = 2.15 + (index // 3) * 1.75
        add_round(slide, x, y, 3.85, 1.5, soft)
        add_text(slide, x + 0.3, y + 0.3, 3.3, 0.45, name, size=24, color=color, bold=True)
        add_text(slide, x + 0.3, y + 0.9, 3.3, 0.35, note, size=15, color=INK)

    add_text(slide, 0.67, 5.85, 11.8, 0.4, "Python 3.13 · PyTorch 2.15 · Ultralytics 8.4.224 · OpenCV 5.1", size=15, color=NAVY, bold=True)
    add_text(slide, 0.67, 6.28, 11.8, 0.4, "Streamlit 1.68 · Flask 3.1 · CPU 就能跑，不需要 GPU", size=15, color=NAVY, bold=True)
    add_text(slide, 0.67, 6.72, 11.8, 0.3, f"訓練資料：{DATA_URL}", size=10.5, color=BLUE, bold=True)
    add_notes(slide, f"技術頁用六個關鍵名詞，讓聽眾記住每個工具的角色。\n訓練資料：{DATA_URL}")
    return slide


# ---------------------------------------------------------------------------
# 9. 結尾
# ---------------------------------------------------------------------------
def slide_end(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    background = slide.background.fill
    background.solid()
    background.fore_color.rgb = NAVY

    add_text(slide, 0.85, 0.9, 8.0, 0.35, "SUMMARY", size=14, color=RGBColor(0x7F, 0xB0, 0xFF), bold=True)
    add_text(slide, 0.82, 1.45, 10.0, 1.75, "四個步驟\n全部完成", size=46, color=WHITE, bold=True, line_spacing=1.1)

    checks = [
        ("1", "蒐集資料", "✓", GREEN),
        ("2", "產生規格", "✓", GREEN),
        ("3", "產生程式", "✓", GREEN),
        ("4", "部署上線", "✓", GREEN),
    ]
    for index, (number, label, mark, color) in enumerate(checks):
        y = 3.5 + index * 0.62
        add_circle(slide, 0.88, y, 0.4, color, number, size=12)
        add_text(slide, 1.42, y - 0.02, 3.2, 0.4, label, size=18, color=WHITE, bold=True)
        add_text(slide, 4.65, y - 0.04, 0.6, 0.4, mark, size=20, color=color, bold=True)

    add_round(slide, 0.85, 6.1, 7.0, 0.8, GREEN)
    add_text(slide, 0.85, 6.12, 7.0, 0.42, "專案已上線", size=22, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
    add_text(slide, 0.85, 6.55, 7.0, 0.28, PUBLIC_URL, size=9.5, color=RGBColor(0xD1, 0xFA, 0xE5), bold=True, name=MONO, align=PP_ALIGN.CENTER)
    add_text(slide, 8.4, 6.12, 4.2, 0.45, "Q & A", size=24, color=WHITE, bold=True, align=PP_ALIGN.RIGHT)
    add_text(slide, 8.4, 6.62, 4.2, 0.3, "謝謝聆聽 · Taiwan Coin AI", size=11, color=RGBColor(0x9F, 0xB8, 0xD8), align=PP_ALIGN.RIGHT)
    add_notes(slide, f"結尾：資料、規格、程式、部署都完成了。\n公開網址：{PUBLIC_URL}")
    return slide


def main():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    slide_cover(prs)
    slide_flow(prs)
    slide_data(prs)
    slide_spec(prs)
    slide_code(prs)
    slide_deploy(prs)
    slide_deploy_steps(prs)
    slide_stack(prs)
    slide_end(prs)

    prs.save(OUTPUT)
    print(f"saved {OUTPUT} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    main()
