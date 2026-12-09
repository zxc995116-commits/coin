# 台幣硬幣 AI 智慧辨識與計數系統

使用 **Flask + Ultralytics YOLO + ResNet18 + OpenCV + SQLite** 實作的本機 AI 網頁應用。
上傳一張新台幣硬幣照片後，系統會自動偵測硬幣、標註框線、統計各面額數量，並在後端計算總金額。

本版本採用 **兩階段辨識**：

1. **YOLOv8n 物件偵測**：找出畫面中每一枚硬幣的位置。
2. **ResNet18 面額分類器**：把每枚硬幣放大，結合相對尺寸與顏色特徵，修正 1／5／10／50 元之間的混淆。

另外加入 **低光源二次推論**（CLAHE + gamma）與 **重複框合併**，提升硬幣重疊、光線不足時的穩定度。

---

## 一、模型確認結果（第一階段）

已直接讀取你提供的 `best.pt`：

```text
C:\Users\AI LAB\Downloads\Taiwan-Coin-AI\best.pt
```

（同一個檔案也備份在 `taiwan_coin_final_backup/best.pt`，兩者 MD5 相同。）

確認結果：

| 項目 | 結果 |
|---|---|
| 檔案大小 | 約 6.5 MB |
| 序列化格式 | Ultralytics checkpoint（`.pt`） |
| 任務類型 | `detect`（YOLOv8 Object Detection） |
| 模型結構 | YOLOv8n（`yolov8n.pt` 訓練） |
| 推論測試 | 成功，測試圖偵測到 3 枚硬幣 |
| 是否需重新訓練 | 不需要 |
| 是否需改為 Classification 架構 | 不需要，模型本身是物件偵測 |

### 實際類別（`model.names`）

```python
{
    0: "1 yuan",
    1: "10 yuan",
    2: "5 yuan",
    3: "50 yuan",
    4: "coin",
}
```

> 重要：共有 **5 類**，不是只有 1 / 5 / 10 / 50。
> `coin` 是模型無法明確判定面額的通用硬幣。

### 面額對照設計

對照表放在 `config.py`，完全以 `model.names` 的字串為 key：

| model.names | 顯示名稱 | 幣值 | 處理方式 |
|---|---|---:|---|
| `1 yuan` | 1 元 | 1 | 計入金額 |
| `5 yuan` | 5 元 | 5 | 計入金額 |
| `10 yuan` | 10 元 | 10 | 計入金額 |
| `50 yuan` | 50 元 | 50 | 計入金額 |
| `coin` | 其他硬幣 | 0 | 計入總數量，不計入金額 |

若日後模型類別名稱改變，只要修改 `config.py` 的 `CLASS_CONFIG` 與 `STATS_ORDER`，不需要改 `app.py`。

### 後處理（提升計數穩定度）

模型輸出後，`app.py` 會依序做以下處理：

1. **重複框合併**：YOLO 的 NMS 預設以類別為單位，同一枚硬幣可能同時出現
   `1 yuan` 與 `10 yuan` 兩個框；系統會依 IoU 與同類硬幣尺寸挑選較合理的一筆。
2. **1 元／10 元尺寸後處理**：10 元直徑約為 1 元的 1.3 倍。若某個 `1 yuan`
   的框尺寸與畫面中高信心的 `10 yuan` 幾乎相同，會自動調整為 `10 yuan`。
   為避免把真正的 1 元改錯，只有信心值在 `0.50`～`0.95` 之間的 1 元才會套用；
   太高信心或太低信心的偵測都不會被自動改判。
3. **分類器衝突仲裁**：第二階段分類器若把 YOLO 判定為 `10 yuan` 的硬幣改成
   `1 yuan`，系統會用同畫面中「YOLO 與分類器結果一致」的硬幣尺寸做比對。
   只有尺寸明確支持 `10 yuan` 時才改回，避免分類器把較大的 10 元誤判成 1 元。

相關參數在 `config.py`：

```python
CONFIDENCE_THRESHOLD = 0.20
DUPLICATE_IOU_THRESHOLD = 0.60
SIZE_CORRECTION_RATIO = 0.12
SIZE_CORRECTION_MIN_CONFIDENCE = 0.50
SIZE_CORRECTION_MAX_CONFIDENCE = 0.95

CLASSIFIER_ENABLED = True
CLASSIFIER_MIN_CONFIDENCE = 0.50
LOW_LIGHT_ENHANCEMENT = True
LOW_LIGHT_MEAN_THRESHOLD = 110
LOW_LIGHT_STD_THRESHOLD = 48
```

後處理仍無法保證 100% 正確；若還是有誤判，可直接在「辨識結果」頁手動修正。

### 兩階段面額分類（降低錯誤率）

YOLO 對「1 元／5 元／10 元」這種同為銀色、尺寸接近的面額仍會混淆。
本專案在偵測後加入第二階段分類器：

1. 依照每個 bounding box 向外擴 14%，裁切成正方形並縮放為 160×160。
2. 抽取 9 維特徵：相對畫面尺寸、相對同圖硬幣尺寸、長寬比、HSV/LAB 顏色統計。
3. 使用 ImageNet 預訓練 ResNet18 進行 5 類分類。
4. 只有分類器信心 ≥ `CLASSIFIER_MIN_CONFIDENCE`（預設 0.55）才覆寫 YOLO 面額，
   避免低信心時亂改。

模型檔案：`models/coin_classifier.pt`。若檔案不存在，系統會自動退回純 YOLO 結果，網站仍可運作。

### 第二階段最終驗證結果

以完整驗證集（420 張圖、1,626 枚硬幣）端到端測試：

| 項目 | TP | FP | FN | 面額正確率 | F1 |
|---|---:|---:|---:|---:|---:|
| YOLO 單階段（偵測 + 內建分類） | 1,563 | 0 | 0 | **96.13%** | 0.961 |
| ResNet18 分類器（GT 框裁切） | 1,594 | 0 | 0 | **98.03%** | 0.980 |
| **YOLO + 分類器（端到端）** | **1,597** | **0** | **0** | **98.22%** | **0.982** |

- 推論時採用最佳覆寫門檻 `CLASSIFIER_MIN_CONFIDENCE = 0.50`（掃描 0.40～0.90 後挑選）。
- 端到端推論下**沒有漏抓（FN=0）、沒有誤抓（FP=0）**，主要錯誤從 63 筆降為 29 筆，
  且全部集中在面額混淆；真正改善來自第二階段分類器。

### 低光源與重疊強化

- **低光源二次推論**：若圖片灰階平均或標準差偏低，會套用 CLAHE + gamma 增強後再跑一次 YOLO，
  最後把兩次結果合併。正常亮度的照片只跑一次，不增加多餘延遲。
- **重複框合併**：同一枚硬幣被不同類別重複框選時，以 IoU ≥ 0.60 合併，並依同類硬幣尺寸中位數選擇面額。
- **較低信心門檻**：`CONFIDENCE_THRESHOLD = 0.20`，比原本 0.25 更容易抓到邊緣或部分遮擋的硬幣。

---

## 二、專案結構

```text
Taiwan-Coin-AI/
├── app.py
├── best.pt
├── coin_classifier.py        （第二階段面額分類器）
├── config.py
├── requirements.txt
├── requirements-tools.txt    （訓練與簡報工具）
├── models/
│   └── coin_classifier.pt
├── database/
│   └── coin.db               （首次啟動時自動建立）
├── static/
│   ├── css/
│   │   └── style.css
│   ├── js/
│   │   └── main.js
│   └── uploads/
│       ├── original/
│       └── results/
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── result.html
│   └── history.html
├── training/
│   ├── train_classifier.py
│   ├── evaluate_inference.py
│   ├── evaluate_end_to_end.py
│   └── build_presentation.py
├── taiwan_coin_final_backup/  （YOLO 訓練備份與資料集）
├── Taiwan_Coin_AI_技術簡報.pptx
└── README.md
```

---

## 三、Windows + VS Code 安裝與執行

### 1. 安裝 Python

建議安裝 Python 3.13（本專案實際測試版本）：

```powershell
py -0p
```

確認列表中包含 `3.13`。若沒有，請至 https://www.python.org/downloads/ 下載安裝，安裝時勾選 **Add Python to PATH**。

### 2. 用 VS Code 開啟專案

1. 開啟 VS Code。
2. **File → Open Folder** 選擇 `Taiwan-Coin-AI` 資料夾。
3. 按 `Ctrl + Shift + P`，輸入 `Python: Select Interpreter`。
4. 選擇 `.venv\Scripts\python.exe`（建立虛擬環境後會出現）。

### 3. 建立虛擬環境

在 VS Code 終端機（PowerShell）執行：

```powershell
cd "C:\Users\AI LAB\Downloads\Taiwan-Coin-AI"
py -3.13 -m venv .venv
.venv\Scripts\activate
```

啟動成功後，提示符號前方會出現 `(.venv)`。

### 4. 安裝套件

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

> 第一次安裝會下載 PyTorch / OpenCV，可能需要幾分鐘。
> 本機 CPU 即可執行，不需要 NVIDIA GPU。

### 5. 放入模型

將你提供的模型複製到專案根目錄，檔名必須是 `best.pt`：

```powershell
copy "C:\Users\AI LAB\Downloads\Taiwan-Coin-AI\taiwan_coin_final_backup\best.pt" .\best.pt
```

確認檔案存在：

```powershell
dir best.pt
```

### 6. 啟動 Flask

```powershell
python app.py
```

看到以下訊息代表啟動成功：

```text
Running on http://127.0.0.1:5000
```

### 7. 開啟瀏覽器

前往：

```text
http://127.0.0.1:5000
```

---

## 四、使用流程

1. 首頁點擊或拖曳上傳 JPG / JPEG / PNG 硬幣照片。
2. 確認預覽圖正確後，點擊 **開始辨識**。
3. 系統自動跳轉至辨識結果頁，同一頁面顯示：
   - 原始圖片
   - AI 辨識圖片（含 bounding box 與信心分數）
   - 各面額數量
   - 各筆信心分數與座標
   - 總硬幣數量
   - 最終總金額
4. 在同一個結果頁面即可直接修正：
   - 修改每一筆偵測的面額
   - 按該列的 **移除** 標記誤偵測；列會變淡並顯示 **復原**，可隨時取消
   - 按 **全部復原** 可一次取消所有移除標記
   - 按 **儲存修正** 後才會真正刪除被標記的偵測，並重新計算數量、金額與標註圖片
   - 新增漏偵測的硬幣
5. 要刪除整筆紀錄時，按右上角 **刪除此筆紀錄**，確認視窗會顯示紀錄編號、硬幣數量與總金額，
   並警告圖片與統計會一併永久刪除。
6. 從結果頁或導覽列進入 **歷史紀錄**，可查看或刪除紀錄。
7. 歷史頁面上方會顯示累計紀錄數、累計硬幣數與歷史總金額。

---

## 五、System Routes

| 方法 | 路徑 | 功能 |
|---|---|---|
| GET | `/` | 首頁與上傳表單 |
| POST | `/predict` | 執行 YOLO 辨識並新增紀錄 |
| GET | `/result/<id>` | 顯示辨識結果與手動修正表單（單一頁面） |
| GET | `/history` | 歷史紀錄列表與統計 |
| GET | `/detail/<id>` | 相容舊連結，自動導向 `/result/<id>` |
| POST | `/result/<id>/correct` | 儲存手動修正並重新計算 |
| POST | `/delete/<id>` | 刪除指定紀錄與圖片 |

---

## 六、資料庫說明

資料庫位於 `database/coin.db`，首次啟動自動建立 `predictions` 表。

主要欄位：

```text
id, created_at,
original_image, result_image,
count_1, count_5, count_10, count_50, count_other,
total_coins, total_amount,
detections_json
```

- 圖片路徑以相對於 `static/` 的方式儲存，例如 `uploads/original/xxx.jpg`。
- `detections_json` 保存每一筆偵測的類別、信心分數與座標，供結果頁使用。
- 所有 SQL 都使用參數化查詢。
- 上傳檔案使用 UUID 重新命名，並經 `secure_filename()` 與 Pillow 驗證。

金額計算範例：

```text
1 元 × 2 = 2
5 元 × 1 = 5
10 元 × 3 = 30
50 元 × 1 = 50
----------------
總硬幣數量 = 7 枚
總金額 = NT$87
```

計算由 Flask 後端完成，前端只負責顯示。

---

## 七、常見問題與除錯

### 1. 首頁顯示「模型未載入」

請檢查：

```powershell
dir best.pt
```

並確認檔案是原始 Ultralytics 格式，不是改檔名或其他訓練框架的模型。
終端機若出現詳細錯誤，請一并貼到報告中。

### 2. `ModuleNotFoundError: No module named 'torch'` 或 `cv2`

代表套件未安裝成功，請重新執行：

```powershell
.venv\Scripts\activate
pip install -r requirements.txt
```

### 3. PyTorch / DLL 載入錯誤

請確認使用 64-bit Python，並重新安裝比對版本：

```powershell
pip install --force-reinstall torch==2.15.0 torchvision==0.29.2
```

### 4. 上傳時出現「檔案過大」

單檔上限為 10 MB。可只轉換／裁剪較小照片，或修改 `config.py` 的 `MAX_CONTENT_LENGTH`。

### 5. 辨識結果為 0 枚

可能原因：

- 光線不足或反光嚴重
- 硬幣重疊、過小或超出畫面
- 信心分數低於 threshold

目前預設為 `0.20`，已比早期版本更容易抓到邊緣硬幣。若仍漏偵測，可再調低
`config.py` 的 `CONFIDENCE_THRESHOLD`（例如 `0.15`）後重試；也可以在辨識結果頁
手動新增漏掉的硬幣。

### 6. 1 元被辨識成 10 元（或反過來）

YOLO 本身對 1 元／10 元仍可能混淆。系統現在有三層修正：

1. 依硬幣尺寸做一次自動校正；只套用在信心值 `0.50`～`0.95` 的 1 元偵測。
2. 第二階段 ResNet18 面額分類器；分類器信心 ≥ 0.55 時會覆寫 YOLO 面額。
3. 分類器與 YOLO 對 1 元／10 元的判定不同時，再用同畫面硬幣尺寸仲裁；
   若尺寸明確支持 YOLO 的原始面額，會改回 YOLO 的結果。

實際以驗證集測試，最常見的混淆是 **5 元被看成 10 元或 1 元**，因為三者都是銀色且尺寸接近。
50 元也偶爾會被看成 10 元。若修正後仍不對，請到辨識結果頁把該筆面額改成正確值再儲存。

### 7. Port 5000 被占用

可修改 `app.py` 最後一行：

```python
app.run(host="127.0.0.1", port=5001, debug=False)
```

然後改開 `http://127.0.0.1:5001`。

### 8. 想重置資料庫

停止 Flask 後刪除 `database/coin.db`，下一次啟動會自動建立新表。
圖片檔可一并清除 `static/uploads/original/` 與 `static/uploads/results/` 內容。

---

## 八、免費部署（Streamlit Community Cloud）

本專案現在有兩個入口：

| 入口 | 用途 | 啟動方式 |
|---|---|---|
| `streamlit_app.py` | 公開免費部署版（推薦） | `streamlit run streamlit_app.py` |
| `app.py` | 本機 Flask 完整版（含歷史紀錄、手動修正） | `python app.py` |

公開網站：<https://taiwan-coin-ai-zxc995116.streamlit.app>

### 為什麼選 Streamlit Community Cloud

- 免費、免信用卡、不需要 Docker。
- 直接從 GitHub 部署，`git push` 到 `main` 就會自動重新部署。
- 免費方案約 2.7 GB RAM，CPU 版 PyTorch 推論足夠。
- 12 小時沒有流量會休眠，下次開啟時自動喚醒（約幾十秒）。

### 部署需要的檔案

```text
streamlit_app.py          Streamlit 進入點
requirements.txt          Python 套件（含 CPU 版 PyTorch）
packages.txt              OpenCV 需要的 Linux 系統函式庫
.streamlit/config.toml    上傳大小與主題設定
best.pt                   YOLO 偵測模型（已納入 repo）
models/coin_classifier.pt ResNet18 面額分類器（已納入 repo）
```

完整圖文步驟、平台比較與重新部署方式請看 [`deploy/README.md`](deploy/README.md)。

### 本機測試 Streamlit 版

```powershell
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run streamlit_app.py
```

瀏覽器會開啟 `http://localhost:8501`。

### 本機 Flask 版注意事項

- `app.py` 使用 `debug=False`，適合本機專題演示。
- 模型只在啟動時載入一次；推論使用 `threading.Lock` 避免併發衝突。
- 若要對外提供 Flask 版服務，請改用 Waitress / Gunicorn + 反向代理。

---

## 九、模型訓練、備份與可重現腳本

### 訓練資料來源

- Roboflow Universe：<https://universe.roboflow.com/project-gi8rw/taiwan-coin-recognition>
- 專案內備份：`taiwan_coin_final_backup/detection_dataset/`
- 總影像數：2,106 張（512×512）
- 切分：Train 1,473 / Valid 420 / Test 213
- 類別：`1 yuan`、`10 yuan`、`5 yuan`、`50 yuan`、`coin`

`taiwan_coin_final_backup/` 是 YOLO 偵測模型的完整訓練備份，內含 `args.yaml`、
`results.csv`、混淆矩陣、驗證預測圖與 `best.pt`。專案根目錄的 `best.pt` 與備份檔相同。

### 第一階段：YOLOv8n 偵測器

- 從 COCO 預訓練 `yolov8n.pt` 開始
- 設定 100 epochs，`patience=20` 早停；實際最佳 epoch 26，於 epoch 46 停止
- `imgsz=640`、`batch=16`、`AdamW`、`lr0=0.001`
- 資料增強：HSV、Mosaic、平移、縮放、水平翻轉、Random Erasing
- 驗證集最佳：mAP50 = 0.7969、mAP50-95 = 0.7878、Precision = 0.973、Recall = 0.775

本機只有 CPU，重新訓練 YOLOv8n 約需 13～14 分鐘／epoch；若要明顯改善偵測模型，
建議在 GPU 環境訓練。訓練設定可用 `taiwan_coin_final_backup/detection_dataset/data_local.yaml`。

### 第二階段：ResNet18 面額分類器

```powershell
.venv\Scripts\python.exe training\train_classifier.py --epochs 12
```

- 從官方 Train / Valid 切分建立硬幣裁切資料集（不跨集合洩漏）
- 每枚硬幣外擴 14% padding，縮放為 160×160
- 9 維特徵：相對尺寸、相對同圖硬幣尺寸、長寬比、HSV/LAB 顏色
- ImageNet 預訓練 ResNet18 + 自訂分類頭
- 輸出 `models/coin_classifier.pt` 與 `models/coin_classifier_metrics.json`

### 評估腳本

```powershell
# 比較不同推論設定（單尺度、多尺度、TTA、低光源增強）
.venv\Scripts\python.exe training\evaluate_inference.py --limit 200

# 端到端：YOLO + 面額分類器，並掃描最佳覆寫門檻
.venv\Scripts\python.exe training\evaluate_end_to_end.py
```

評估結果會寫入 `models/evaluation_summary.json`。

---

## 十、專案簡報

簡報檔位於專案根目錄：

```text
Taiwan_Coin_AI_技術簡報.pptx
```

內容包含：專案動機、系統架構、訓練資料、YOLOv8n 訓練流程、ResNet18 面額分類器、
低光源與重疊強化、驗證成果、結果頁 UX 改造與未來方向。

重新產生簡報：

```powershell
pip install -r requirements-tools.txt
.venv\Scripts\python.exe training\build_presentation.py
```
