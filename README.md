# Local AI Chatbot (RAG 強化版)

這是一個基於本機端 AI 模型運行的聊天室專案。前端使用原生的 HTML/JS 建立，後端透過 FastAPI 處理 API 請求。本系統具備 **RAG (檢索增強生成)** 功能，能根據使用者提供的 PDF 文件內容進行精準回答，並支援 Markdown 格式顯示。

## 系統架構

* **前端**: 獨立的 HTML/JS 網頁介面，支援 Markdown 渲染 (frontend.html)。
* **後端**: FastAPI (Python)，處理業務邏輯與向量資料庫檢索。
* **AI 引擎**: Ollama (預設使用 `gemma3:4b` 模型)。
* **向量資料庫**: ChromaDB (搭配 `nomic-embed-text` 模型)。
* **環境部署**: Docker Compose 一鍵部署。

## 環境部署與執行流程

### 1. 先決條件 (Prerequisites)

在開始之前，請確保你的電腦已經安裝了以下工具：
* **Git**
* **Docker Desktop** (請確保 Docker 引擎正在運行)

### 2. 取得專案程式碼

打開終端機，將專案複製到本機：
```bash
git clone [https://github.com/shihfulo/2026-AI-.git](https://github.com/shihfulo/2026-AI-.git)
cd 2026-AI-
```

### 3. 啟動 Docker 服務

在專案根目錄下，執行以下指令來建立並啟動所有容器：
```bash
docker compose up --build -d
```
*(第一次執行時，Docker 會需要幾分鐘的時間下載必備的環境映像檔)*

### 4. 下載 AI 模型 (重要)

本系統需要下載兩個模型：一個負責對話，一個負責將文件向量化。請在終端機執行：
```bash
# 下載主對話模型
docker exec -it ollama ollama pull gemma3:4b

# 下載向量模型 (RAG 檢索必備)
docker exec -it ollama ollama pull nomic-embed-text
```

### 5. 建立知識庫 (RAG 初始化)

請將你的 PDF 檔案放入 `backend/docs/` 資料夾中，然後執行以下指令讓 AI 學習文件內容：
```bash
docker exec -it my-backend python build_db.py
```
*(當你新增或刪除 PDF 文件時，請再次執行此指令以更新資料庫)*

### 6. 開始對話

模型下載與資料庫建立完成後，直接在瀏覽器中打開 `frontend.html` 檔案，即可開始與 AI 對話。系統會自動根據你的問題檢索相關的 PDF 內容。

## 疑難排解 (Troubleshooting)

* **無法連線到後端**：請確認 Docker 容器是否有正常運行，輸入 `docker ps` 檢查 `my-backend` 與 `ollama` 的狀態。
* **回答找不到相關資訊**：請確認 `backend/docs/` 內是否有放入 PDF，並確認是否已執行「步驟 5」建立向量資料庫。
* **文字沒有正確換行或排版**：請確認 `frontend.html` 已經正確引入 `marked.js` 以便渲染 Markdown 格式。
