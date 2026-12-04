"""台幣硬幣 AI 智慧辨識與計數系統 - 獨立設定檔。

模型類別名稱請以 best.pt 的 model.names 為準。
本專案讀取到的 model.names 為：
    {0: '1 yuan', 1: '10 yuan', 2: '5 yuan', 3: '50 yuan', 4: 'coin'}

因此「coin」代表模型無法判定面額的通用硬幣：
    - 數量計入「總硬幣數」
    - 金額不予計入（value = 0）
若要修改面額對照，只需修改 CLASS_CONFIG 與 STATS_ORDER，不需要改 app.py。
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# 模型與資料庫路徑
MODEL_PATH = BASE_DIR / "best.pt"
CLASSIFIER_PATH = BASE_DIR / "models" / "coin_classifier.pt"
DB_PATH = BASE_DIR / "database" / "coin.db"

# 圖片儲存路徑（相對於 static/）
ORIGINAL_REL_DIR = Path("uploads") / "original"
RESULT_REL_DIR = Path("uploads") / "results"
ORIGINAL_DIR = BASE_DIR / "static" / ORIGINAL_REL_DIR
RESULT_DIR = BASE_DIR / "static" / RESULT_REL_DIR

# 上傳限制：10 MB
MAX_CONTENT_LENGTH = 10 * 1024 * 1024
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}

# YOLO 推論參數
# 0.20 比原本的 0.25 更容易抓到畫面邊緣或部分遮擋的硬幣；
# 重複偵測會再經由 app.py 的重複框合併處理。
CONFIDENCE_THRESHOLD = 0.20
IOU_THRESHOLD = 0.45
DEVICE = "cpu"  # 本機 CPU 執行；若有 NVIDIA GPU 可改為 0

# 第二階段面額分類器
# 只有在分類器信心高於此值時才覆寫 YOLO 的面額，避免低信心亂改。
CLASSIFIER_ENABLED = True
CLASSIFIER_MIN_CONFIDENCE = 0.5

# 低光源／低對比影像會額外跑一次 CLAHE + gamma 增強後的推論，
# 再與原圖結果合併，避免昏暗照片漏抓硬幣。
LOW_LIGHT_ENHANCEMENT = True
LOW_LIGHT_MEAN_THRESHOLD = 110
LOW_LIGHT_STD_THRESHOLD = 48

# 後處理參數
# 同一枚硬幣被模型用不同類別重複框選時，IoU 超過此值視為重複偵測。
DUPLICATE_IOU_THRESHOLD = 0.60

# 1 元/10 元尺寸後處理：
# 只有「模型對 1 元的中等至低信心」才自動改判，避免把高信心的真 1 元、
# 或低信心雜訊硬改成 10 元。驗證集測試顯示這樣可保留 #7/#8 的修正，
# 同時避免誤改其他 1 元/5 元硬幣。
SIZE_CORRECTION_RATIO = 0.12
SIZE_CORRECTION_MIN_CONFIDENCE = 0.50
SIZE_CORRECTION_MAX_CONFIDENCE = 0.95

# ---------------------------------------------------------------------------
# 類別名稱 -> 面額設定（key 必須與 model.names 的字串完全一致）
# ---------------------------------------------------------------------------
CLASS_CONFIG = {
    "1 yuan": {"label": "1 元", "value": 1, "color": "#0d6efd"},
    "5 yuan": {"label": "5 元", "value": 5, "color": "#198754"},
    "10 yuan": {"label": "10 元", "value": 10, "color": "#fd7e14"},
    "50 yuan": {"label": "50 元", "value": 50, "color": "#dc3545"},
    "coin": {"label": "其他硬幣", "value": 0, "color": "#6c757d"},
}

# 統計卡片顯示順序（可依需求調整）
STATS_ORDER = ["1 yuan", "5 yuan", "10 yuan", "50 yuan", "coin"]

# 寫入資料庫的固定欄位名稱（與 app.py 的 INSERT 保持一致）
KNOWN_CLASS_NAMES = {"1 yuan", "5 yuan", "10 yuan", "50 yuan"}
