---
title: Taiwan Coin AI
emoji: 🪙
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
pinned: false
---

# 台幣硬幣 AI 智慧辨識系統

上傳一張新台幣硬幣照片，系統會自動偵測硬幣、標註位置、統計各面額數量與總金額。

- YOLOv8n 物件偵測 + ResNet18 面額分類
- Flask + OpenCV + SQLite
- 一般 CPU 即可執行，不需要 GPU

> 免費 Space 的資料為臨時儲存，容器重新啟動後會重置。
