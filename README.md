# Local AI Chatbot

這是一個基於本機端 AI 模型運行的聊天室專案。前端使用原生的 HTML/JS 建立，後端透過 FastAPI 處理 API 請求，並使用 Docker Compose 將 Ollama (AI 引擎) 與後端服務整合部署。

## 系統架構
* **前端**: 獨立的 HTML/JS 網頁介面 (`frontend.html`)
* **後端**: FastAPI (Python)
* **AI 引擎**: Ollama (預設使用 `gemma3:4b` 模型)
* **環境部署**: Docker Compose

---

## 環境部署與執行流程

### 1. 先決條件 (Prerequisites)
在開始之前，請確保你的電腦已經安裝了以下工具：
* [Git](https://git-scm.com/)
* [Docker Desktop](https://www.docker.com/products/docker-desktop/) (請確保 Docker 引擎正在運行)

### 2. 取得專案程式碼
打開終端機，將專案複製到本機：
```bash
git clone https://github.com/shihfulo/2026-AI-.git
cd 2026-AI-
```

### 3. 啟動 Docker 服務
在專案根目錄下，執行以下指令來建立並啟動所有容器（包含 Python 後端與 Ollama）：
```bash
docker compose up --build -d
```
*(第一次執行時，Docker 會需要幾分鐘的時間下載必備的環境映像檔)*

### 4. 下載 AI 模型 (重要)
雖然伺服器已經啟動，但 Docker 內部的 Ollama 還沒有載入語言模型。請在終端機執行以下指令，讓 Ollama 下載 `gemma3:4b` 模型：
```bash
docker exec -it ollama ollama pull gemma3:4b
```
*(模型檔案較大，下載時間取決於你的網路速度，請耐心等待進度條跑完)*

### 5. 開始對話
模型下載完成後，你不需要重啟任何東西。直接在你的電腦上點擊打開 `frontend.html` 檔案，即可在瀏覽器中開始與 AI 對話。

---

## 疑難排解 (Troubleshooting)
* **無法連線到後端**：請確認 Docker 容器是否有正常運行，可以輸入 `docker ps` 檢查 `my-backend` 與 `ollama` 的狀態。
* **發送訊息後沒反應或跳出錯誤**：請確認步驟 4 的模型已經 100% 下載完成。
