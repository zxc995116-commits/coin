# 免費部署：Hugging Face Spaces（Docker）

這個資料夾提供「讓其他人直接用網址打開」的免費部署方式。

- 平台：Hugging Face Spaces
- 方案：Docker + CPU basic（Free）
- 記憶體：約 16 GB RAM
- 優點：免費、有公開網址、支援 PyTorch / OpenCV
- 限制：一段時間沒人用會休眠；免費版容器重啟後資料會重置

---

## 0. 先確認模型檔存在

部署前，專案根目錄必須有這兩個檔案：

```text
best.pt                         YOLO 偵測模型
models/coin_classifier.pt       ResNet18 面額分類器
```

如果沒有，請先從原本的訓練備份或交付檔案複製進來。缺少 `best.pt` 時網站可以開啟，但無法辨識。

---

## 1. 建立 Hugging Face Space

1. 登入 <https://huggingface.co>
2. 前往 <https://huggingface.co/new-space>
3. 填寫：
   - **Space name**：`taiwan-coin-ai`
   - **SDK**：`Docker`
   - **Hardware**：`CPU basic · Free`
   - **Visibility**：`Public`
4. 按下 **Create Space**

---

## 2. 安裝並登入 CLI

```powershell
pip install -U huggingface_hub
hf auth login
```

登入時貼上 Hugging Face 的 Access Token（需要 Write 權限）。

---

## 3. 上傳專案

在專案根目錄 `C:\Users\AI LAB\Downloads\coin` 執行（把 `<你的帳號>` 換成實際帳號）：

```powershell
hf upload <你的帳號>/taiwan-coin-ai . . --repo-type space `
  --exclude ".git/*" `
  --exclude ".gitignore" `
  --exclude ".venv/*" `
  --exclude "__pycache__/*" `
  --exclude "*.pptx" `
  --exclude "ppt_assets/*" `
  --exclude "training/*" `
  --exclude "deploy/*" `
  --exclude "database/*" `
  --exclude "static/uploads/*" `
  --exclude "README.md"
```

> PowerShell 的反引號 `` ` `` 是換行符號；也可以整段貼成一行。
> `README.md` 先排除，避免覆蓋 Space 的設定檔。
> **一定要排除 `.gitignore`**：專案的 `.gitignore` 寫了 `*.pt`，若一起上傳，`hf upload` 會依它跳過模型檔。

接著上傳 Space 專用的 README（包含 Docker 設定）：

```powershell
hf upload <你的帳號>/taiwan-coin-ai deploy/huggingface/README.md README.md --repo-type space
```

最後**單獨上傳兩個模型檔**（`.gitignore` 會排除它們，所以不能只靠上面的整包上傳）：

```powershell
hf upload <你的帳號>/taiwan-coin-ai best.pt best.pt --repo-type space
hf upload <你的帳號>/taiwan-coin-ai models/coin_classifier.pt models/coin_classifier.pt --repo-type space
```

---

## 4. 設定環境變數

到 Space 頁面：

**Settings → Variables and secrets → New secret**

- Name：`FLASK_SECRET_KEY`
- Value：一串隨機長密碼

---

## 5. 等待建置

到 Space 的 **Logs** 頁面查看建置進度。看到 Gunicorn 啟動訊息即完成。

公開網址通常長這樣：

```text
https://<你的帳號>-taiwan-coin-ai.hf.space
```

把這個網址分享給其他人，就能直接使用，不需要安裝 Python 或模型。

---

## 6. 把公開網址寫回簡報

兩份簡報的網址是從程式產生的。拿到真正的 Space 網址後，打開這兩個檔案，把最上面的 `PUBLIC_URL` 改成實際網址：

```text
training/build_simple_process_presentation.py   ← 9 頁易讀版
training/build_process_presentation.py          ← 13 頁完整版
```

```python
PUBLIC_URL = "https://<你的帳號>-taiwan-coin-ai.hf.space"
SPACE_URL = "https://huggingface.co/spaces/<你的帳號>/taiwan-coin-ai"
```

再重新產生簡報：

```powershell
python training\build_simple_process_presentation.py
python training\build_process_presentation.py
```

> 簡報檔若被 PowerPoint 開著會無法覆寫，請先關閉 PowerPoint。

---

## 之後要更新網站（重新部署）

```powershell
# 1. 本機先確認網站可正常啟動
python app.py

# 2. 上傳更新後的程式（模型沒變就不用再傳 .pt）
hf upload <你的帳號>/taiwan-coin-ai . . --repo-type space `
  --exclude ".git/*" `
  --exclude ".gitignore" `
  --exclude ".venv/*" `
  --exclude "__pycache__/*" `
  --exclude "*.pptx" `
  --exclude "ppt_assets/*" `
  --exclude "training/*" `
  --exclude "deploy/*" `
  --exclude "database/*" `
  --exclude "static/uploads/*" `
  --exclude "README.md"

# 3. Space 會自動重新 Build；到 Logs 頁面看進度即可
```

如果這次有重新訓練模型，記得補上：

```powershell
hf upload <你的帳號>/taiwan-coin-ai best.pt best.pt --repo-type space
hf upload <你的帳號>/taiwan-coin-ai models/coin_classifier.pt models/coin_classifier.pt --repo-type space
```

---

## 本機 Docker 測試（可選）

如果電腦有 Docker，可以先在本機確認映像檔沒問題：

```powershell
docker build -t taiwan-coin-ai .
docker run --rm -p 7860:7860 taiwan-coin-ai
```

開啟 <http://localhost:7860>。

---

## 常見問題

### 模型未載入

確認 Space 根目錄有 `best.pt`，且 `models/coin_classifier.pt` 存在。可以到 Space 的 **Files** 頁面檢查。

### 模型沒有上傳成功

專案的 `.gitignore` 會排除 `*.pt`。`hf upload` 若連 `.gitignore` 一起上傳，也會依它跳過模型檔。請確認：

1. 整包上傳時有加 `--exclude ".gitignore"`。
2. 有單獨執行下面兩行：

```powershell
hf upload <你的帳號>/taiwan-coin-ai best.pt best.pt --repo-type space
hf upload <你的帳號>/taiwan-coin-ai models/coin_classifier.pt models/coin_classifier.pt --repo-type space
```

若 Space 的 Files 頁面已存在 `.gitignore`，先把它刪除，再重新上傳模型。

### 需要放進 git 版控時

模型檔很大，預設不進 git；真的需要時才強制加入：

```powershell
git add -f best.pt models/coin_classifier.pt
```

### 建置失敗

到 **Logs** 查看錯誤。最常見原因是套件版本或記憶體不足；本專案使用 CPU 版 PyTorch，正常應可在免費 CPU 方案完成。

### 開啟很慢

免費 Space 休眠後第一次開啟需要喚醒，等待幾十秒是正常的。

### 資料會不見

免費 Space 沒有永久儲存。SQLite 與上傳圖片會在容器重啟後重置；若需要永久保存，需外接資料庫／物件儲存，或升級付費的 persistent storage。

---

## 為什麼不選其他免費平台？

| 平台 | 問題 |
|---|---|
| Render Free | 只有 512 MB RAM，跑不動 PyTorch |
| Vercel / Netlify | Serverless，不適合長時間推論與持久檔案 |
| PythonAnywhere Free | 套件與資源限制較多 |
| Railway / Fly.io | 已無長期免費方案，或需綁信用卡 |

以「免費、可跑 PyTorch、有公開網址」三個條件來看，Hugging Face Spaces 是目前最合適的選擇。
