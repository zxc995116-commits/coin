# 免費部署：Streamlit Community Cloud

這個資料夾說明如何把本專案放到**免費、免信用卡、免 Docker** 的公開平台，
讓其他人直接打開網址就能使用。

- 平台：Streamlit Community Cloud
- 公開網址：<https://taiwan-coin-ai-zxc995116.streamlit.app>
- GitHub repo：<https://github.com/zxc995116-commits/coin>
- 進入點：`streamlit_app.py`
- 免費資源：約 2.7 GB RAM、CPU 推論、公開網址
- 限制：12 小時沒有流量會休眠；重新啟動後 Session 內的辨識紀錄會清空

> 為什麼不用 Hugging Face Docker？
> 2026 年起 HF 免費帳號建立 Docker／Gradio Space 需要 PRO；
> Streamlit Community Cloud 目前仍提供免費公開 App，且完全不需要 Docker。

---

## 1. 已經準備好的檔案

```text
streamlit_app.py            Streamlit 進入點（上傳、相機、辨識、下載）
requirements.txt            Python 套件，含 CPU 版 PyTorch
packages.txt                OpenCV 需要的 Linux 系統函式庫
.streamlit/config.toml      上傳大小 10 MB、主題設定
best.pt                     YOLO 偵測模型（約 6.5 MB）
models/coin_classifier.pt   ResNet18 面額分類器（約 45 MB）
```

兩個模型檔已經納入 git，Streamlit 部署時會直接從 repo 取得，不需要另外上傳。
`app.py`、`templates/`、`static/` 是本機 Flask 版，Streamlit 版會重用 `app.py`
裡的推論流程，所以這些檔案也要保留。

---

## 2. 第一次部署（只需要做一次）

1. 打開 <https://share.streamlit.io>，按 **Sign in with GitHub**。
   請使用擁有 `zxc995116-commits/coin` 的 GitHub 帳號登入。
2. 第一次登入時，GitHub 會詢問是否授權 Streamlit。若 repo 是私有的，
   要允許 Streamlit 讀取該 repo（Streamlit 會建立唯讀 Deploy Key）。
3. 直接打開 <https://share.streamlit.io/deploy>（或按 **Create app** → **Yup, I have an app**）。
   也可以試試下面這個會預先帶入設定的連結；若欄位沒有自動填入，再手動填：

   ```text
   https://share.streamlit.io/deploy?repository=zxc995116-commits/coin&branch=main&mainModule=streamlit_app.py
   ```

4. 填入以下設定：

   | 欄位 | 值 |
   |---|---|
   | Repository | `zxc995116-commits/coin` |
   | Branch | `main` |
   | Main file path | `streamlit_app.py` |
   | App URL（自訂子網域） | `taiwan-coin-ai-zxc995116` |

5. 開啟 **Advanced settings**，確認：

   - **Python version**：`3.13`（若選單沒有 3.13，選 `3.12` 也可以）
   - **Secrets**：不需要填
   - 不需要設定任何環境變數

6. 按 **Deploy**，然後看建置日誌。第一次會安裝 PyTorch、Ultralytics、
   OpenCV 等套件，通常需要 **5～10 分鐘**。
7. 建置完成後，網址會是：

   ```text
   https://taiwan-coin-ai-zxc995116.streamlit.app
   ```

   如果這個子網域已被別人使用，Streamlit 會要求換一個。換好之後，
   把新網址告訴我，或自行修改兩份簡報產生腳本裡的 `PUBLIC_URL` 後重新產生簡報。

8. **把 App 設為公開**：因為 GitHub repo 是私有的，Streamlit 預設會把 App
   設成私人。部署完成後，點右上角 **Share → Make this app public**，
   其他人才能不用登入就打開網址。
   （免費方案同時只能有 1 個私人 App；設成公開後就沒有這個限制。）

### 部署後檢查清單

- [ ] 用「無痕視窗」打開公開網址，不需要登入就能看到首頁
- [ ] 左側 Sidebar 顯示「YOLO 偵測模型：已載入」與「面額分類器：已載入」
- [ ] 上傳一張硬幣照片，能顯示標註圖、硬幣數與總金額
- [ ] 按「下載標註結果 PNG」可以下載
- [ ] 用手機打開同一個網址也能使用

---

## 3. 下一次要部署時怎麼做？

Streamlit Community Cloud 會監看 GitHub 的 `main` 分支。**平常更新不需要重新部署。**

### 情況 A：只改程式或文件（最常用）

```powershell
cd "C:\Users\AI LAB\Downloads\coin"
git add .
git commit -m "更新說明"
git push origin main
```

推送後 Streamlit 會自動重新建置，數十秒到幾分鐘後重新整理網頁即可。
若沒有自動更新，到 App 右上角 **Manage app → Reboot** 手動重啟。

### 情況 B：換模型

把新的 `best.pt` 或 `models/coin_classifier.pt` 覆蓋舊檔，然後：

```powershell
git add best.pt models/coin_classifier.pt
git commit -m "更新模型"
git push origin main
```

模型檔已在 git 追蹤清單中，不需要 `-f`。推送後到 **Manage app** 看建置狀態。

### 情況 C：改套件版本

修改 `requirements.txt` 或 `packages.txt` 後 push。Streamlit 會重新建立環境；
若套件沒有更新，按 **Manage app → Reboot**，必要時用 **Clear cache**。

### 情況 D：換公開網址

1. 修改 `training/build_simple_process_presentation.py` 與
   `training/build_process_presentation.py` 裡的 `PUBLIC_URL`。
2. 重新產生兩份簡報：

   ```powershell
   python training\build_simple_process_presentation.py
   python training\build_process_presentation.py
   ```

3. 執行 `git add . && git commit -m "更新公開網址" && git push origin main`。

---

## 4. 常見問題

### Build 失敗：`No module named 'torch'` 或安裝逾時

先看 **Manage app → Logs**。通常是第一次安裝太久或網路逾時，
按 **Reboot** 重試即可。`requirements.txt` 已指定 CPU 版 PyTorch，
不會下載將近 1 GB 的 CUDA 版本。

### App 啟動後顯示「YOLO 模型未載入」

確認模型有在 repo 裡：

```powershell
git ls-files best.pt models/coin_classifier.pt
```

如果沒有輸出，表示檔案沒有被提交：

```powershell
git add -f best.pt models/coin_classifier.pt
git commit -m "加入模型檔"
git push origin main
```

### 記憶體不足（App crashed / OOM）

免費方案約 2.7 GB RAM。請避免同時多人上傳大圖，或把圖片縮小到
長邊 1500 px 以內再上傳。若經常發生，考慮升級方案或改用有 GPU 的平台。

### 網頁顯示 Sleeping

免費 App 12 小時沒有流量會休眠。第一次打開需要幾十秒喚醒，屬正常現象。

### 看不到私有 repo

到 GitHub → **Settings → Applications → Streamlit**，確認已授權
`zxc995116-commits/coin`。重新整理 Streamlit 的 Create app 頁面即可。

### 朋友打開網址卻被要求登入

代表 App 還是私人狀態。用擁有者帳號打開 App，點右上角
**Share → Make this app public**，再請朋友用無痕視窗測試。

### 要改成別的進入點

在 **Manage app → Settings → General → Main file path** 修改，或重新部署時
把 Main file path 改成新的檔案。本專案的進入點固定是 `streamlit_app.py`。

---

## 5. 為什麼選這個平台？

| 平台 | 免費方案 | 對本專案的適合度 |
|---|---|---|
| Streamlit Community Cloud | 免信用卡、約 2.7 GB RAM、公開網址 | ✅ 本專案採用 |
| Hugging Face Spaces（Docker） | 2026 年起免費帳號需 PRO | △ 需付費 |
| Google Cloud Run | 有免費額度，但需綁信用卡 | △ 需信用卡 |
| Render | 免費 Web Service 只有 512 MB RAM | ❌ 跑不動 PyTorch |
| Vercel / Netlify | Serverless，不適合 PyTorch | ❌ 不適合 |
| PythonAnywhere | 免費方案限制套件與資源 | ❌ 不適合 |

---

## 6. 指令速查

```powershell
# 本機跑 Streamlit 版
streamlit run streamlit_app.py

# 本機跑 Flask 版
python app.py

# 重新產生兩份簡報
python training\build_simple_process_presentation.py
python training\build_process_presentation.py

# 部署（推上 GitHub 即自動重新部署）
git add .
git commit -m "更新內容"
git push origin main
```
