from fastapi import FastAPI, File, UploadFile
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
import requests
import logging
import os
import shutil
import json
from fastapi.responses import StreamingResponse
import asyncio
from fastapi.concurrency import run_in_threadpool
import time

from langchain_community.embeddings import OllamaEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_community.document_loaders import PyMuPDFLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

# 設定日誌，確保在 Docker 中能看到訊息
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class Message(BaseModel):
    message: str

# 啟動時載入資料庫
logger.info("正在載入向量資料庫...")
embeddings = OllamaEmbeddings(
    model="nomic-embed-text",
    base_url="http://ollama:11434"
)
db = Chroma(persist_directory="./chroma_db", embedding_function=embeddings)
logger.info("資料庫載入完成！")

DOCS_DIR = "./docs"
os.makedirs(DOCS_DIR, exist_ok=True)

@app.post("/api/upload")
def upload_file(file: UploadFile = File(...)):
    # 這是同步產生器
    def log_generator():
        try:
            # 1. 儲存檔案
            file_location = os.path.join(DOCS_DIR, file.filename)
            with open(file_location, "wb+") as f:
                shutil.copyfileobj(file.file, f)
            
            msg1 = f"📥 檔案已儲存: {file.filename}"
            logger.info(msg1)
            yield json.dumps({"log": msg1}) + "\n"
            
            # 2. 準備讀取
            msg2 = "⏳ 正在啟動 PDF 解析器..."
            logger.info(msg2)
            yield json.dumps({"log": msg2}) + "\n"
            
            if file.filename.endswith(".pdf"):
                loader = PyMuPDFLoader(file_location)
            else:
                loader = TextLoader(file_location, autodetect_encoding=True)
            
            # 3. 執行讀取 (同步執行，FastAPI 會自動在後台執行緒跑這段)
            documents = loader.load()
            
            msg3 = f"⏳ 成功讀取 {len(documents)} 頁，準備寫入資料庫..."
            logger.info(msg3)
            yield json.dumps({"log": msg3}) + "\n"

            # 4. 切分與寫入
            text_splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
            chunks = text_splitter.split_documents(documents)
            
            db.add_documents(chunks)
            if hasattr(db, 'persist'):
                db.persist()
                
            # 5. 完成
            final_msg = f"✅ 處理完成！共加入 {len(chunks)} 個區塊。"
            logger.info(final_msg)
            yield json.dumps({"status": "success", "message": final_msg, "log": "✅ 處理完畢！"}) + "\n"

        except Exception as e:
            err_msg = f"❌ 錯誤: {str(e)}"
            logger.error(err_msg)
            yield json.dumps({"status": "error", "message": str(e), "log": err_msg}) + "\n"

    # 返回串流
    return StreamingResponse(log_generator(), media_type="application/x-ndjson")
    

@app.post("/api/chat")
def chat(msg: Message):
    user_question = msg.message

    # 階段 1：針對英文資料庫優化的搜尋關鍵字
    keyword_prompt = f"""你是一個翻譯專家與技術文件分析師。
    請將使用者的問題轉化為 3-5 個「最精確的英文技術關鍵字」。

    問題：{user_question}
    請直接回覆英文關鍵字，不要有額外文字。
    """
    
    try:
        kw_response = requests.post("http://ollama:11434/api/generate", 
                                    json={"model": "gemma3:4b", "prompt": keyword_prompt, "stream": False})
        search_query = kw_response.json().get("response", user_question).strip()
        logger.info(f"🔍 轉化後的英文關鍵字: {search_query}")
    except Exception:
        search_query = user_question

    # 階段 2：資料檢索
    docs = db.max_marginal_relevance_search(search_query, k=5, fetch_k=20)
    context = ""
    for i, doc in enumerate(docs):
        context += f"[文件內容 {i+1}]:\n{doc.page_content}\n\n"

    # 階段 3：結構化回答 (強勢排版)
    final_prompt = f"""請根據提供的英文參考資料，以專業助理的身份回答問題。
    
【參考資料】
{context if context.strip() else "（未找到相關內容）"}

【回覆規範】
1. 必須使用「中文」回覆。
2. 請使用以下結構排版：
   - ## 💡 核心概念：(用一句話解釋這是什麼)
   - ## 📋 詳細說明：(分點條列資料中的重要細節)
   - ## ⚙️ 實際操作：(如果有提到步驟，請列出 1. 2. 3.)
3. 如果資料庫沒有相關資訊，請直接回答「抱歉，資料庫中沒有相關記錄」。
4. 專業術語請保留 (英文)。

使用者問題：{user_question}
"""

    try:
        response = requests.post("http://ollama:11434/api/generate", 
                                 json={"model": "gemma3:4b", "prompt": final_prompt, "stream": False})
        data = response.json()
        return {"reply": data.get("response", "AI 沒有回傳內容")}
    except Exception as e:
        return {"reply": f"連線錯誤：{str(e)}"}