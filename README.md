# Whisper Transcriber 🎤

一個基於 **OpenAI Whisper** 與 **Streamlit** 的逐字稿工具。  
支援 MP3 音檔上傳、自動轉錄、多語言選擇，並提供進度條與剩餘時間顯示。  
適合用於會議錄音、訪談、Podcast 等情境。

---

## ✨ 功能特色
- 🔊 **音檔上傳**：支援 MP3（可擴充至其他格式）
- 🌐 **多語言支援**：可自動偵測或手動選擇（中文、英文、日文、韓文…）
- ⚙️ **模型選擇**：支援 Whisper 不同大小的模型（`tiny` → `large`）
- 📈 **進度顯示**：具體的進度條、已用時間、剩餘時間估算
- 🖥️ **直覺 UI**：Streamlit 網頁介面操作簡單
- 🖱️ **一鍵啟動**：提供 Windows CMD 啟動器，免去繁瑣命令

---

## 🚀 安裝與使用

### 1. 下載與環境準備
確保系統已安裝：
- **Python 3.10 以上**（建議 3.10–3.12）
- **[FFmpeg](https://ffmpeg.org/download.html)**（需包含 `ffprobe`）

### 2. 建立虛擬環境並安裝需求套件
在專案資料夾中執行：

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements_win_py313.txt
```

### 3. 啟動工具
直接雙擊：
```
start_whisper_app_simple.cmd
```
然後在瀏覽器中開啟 [http://localhost:8501](http://localhost:8501) 🎉

---

## 📂 專案結構
```
whisper-transcriber/
│
├─ app.py                       # 主程式（Streamlit UI）
├─ requirements_win_py313.txt    # 需求套件（Windows / Python 3.13）
├─ start_whisper_app_simple.cmd  # 一鍵啟動器
├─ start_whisper_app_debug.cmd   # 偵錯啟動器（記錄安裝/執行訊息）
├─ .gitignore
└─ README.md
```

---

## 🖼️ 預覽截圖
（可自行加上 UI 畫面）
```
![UI 預覽](docs/screenshot.png)
```

---

## ⚠️ 注意事項
- 首次執行時，Whisper 模型會自動下載，需等待數分鐘
- 沒有 GPU 也能跑，但速度較慢；若有 NVIDIA CUDA，建議安裝對應的 PyTorch GPU 版
- 如果 8501 port 被占用，可以在啟動器裡將 `--server.port 8501` 改成 `8502`

---

## 📜 授權
MIT License  
可自由使用、修改與分享

---
