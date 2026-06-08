from fastapi import FastAPI, File, UploadFile, Form, Depends,Response,Cookie
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
import requests
import logging
import os
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(os.path.dirname(BASE_DIR), "frontend")
import uuid
import shutil
import json
from fastapi.responses import StreamingResponse,FileResponse,RedirectResponse
import asyncio
from fastapi.concurrency import run_in_threadpool
import time
import bcrypt

from fastapi import HTTPException, Depends, Request
from sqlalchemy.orm import Session
import re
import schemas
from database import get_db

import database
import models
from database import engine
# 告訴 SQLAlchemy：把 models 裡面定義的資料表全部建立到資料庫裡
models.Base.metadata.create_all(bind=engine)

from langchain_community.embeddings import OllamaEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_community.document_loaders import PyMuPDFLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

# 設定日誌，確保在 Docker 中能看到訊息
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI()

##密碼加密
def get_password_hash(password: str) -> str:
    # bcrypt 需要將字串轉成 bytes 才能加密
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8') # 轉回字串存入資料庫

def verify_password(plain_password: str, hashed_password: str) -> bool:
    # 驗證時也需要雙方都是 bytes 格式
    return bcrypt.checkpw(
        plain_password.encode('utf-8'), 
        hashed_password.encode('utf-8')
    )
##密碼加密

# 操作日誌紀錄函式
def log_operation(db: Session, username: str, action: str, details: str = None, ip: str = None):
    new_log = models.OperationLog(
        username=username,
        action=action,
        details=details,
        ip_address=ip
    )
    db.add(new_log)
    db.commit()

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

### API 路由定義 ###
#註冊
def validate_password_strength(password: str) -> bool:
    # 正規表達式：至少 8 碼，包含小寫 (a-z) 與大寫 (A-Z)
    pattern = r'^(?=.*[a-z])(?=.*[A-Z]).{8,}$'
    return bool(re.match(pattern, password))

@app.post("/api/register")
def register(user: schemas.UserAuth, db: Session = Depends(get_db)):
    # 檢查密碼強度
    if not validate_password_strength(user.password):
        raise HTTPException(status_code=400, detail="密碼強度不足：需至少8碼，且包含大小寫英文字母。")
    
    # 檢查帳號是否已存在
    existing_user = db.query(models.User).filter(models.User.username == user.username).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="帳號已被使用。")

    # 密碼加密後存入資料庫
    new_user = models.User(
        username=user.username,
        password_hash=get_password_hash(user.password)
    )
    db.add(new_user)
    db.commit()
    return {"status": "success", "message": "註冊成功！"}


@app.get("/")
def get_login_page():
    file_path = os.path.join(FRONTEND_DIR, "login.html")
    return FileResponse(file_path)

@app.get("/chat")
def get_chat_page(username: str = Cookie(None)):
    if not username:
        # 如果沒有通行證，直接在後端強制轉址回首頁
        return RedirectResponse(url="/")
    
    # 使用絕對路徑讀取 chat.html
    file_path = os.path.join(FRONTEND_DIR, "chat.html")
    return FileResponse(file_path)

#登入
@app.post("/api/login")
def login(user: schemas.UserAuth, request: Request, response: Response, db: Session = Depends(get_db)):
    # 統一錯誤訊息，不洩漏帳號是否存在
    generic_error_msg = "帳號或密碼錯誤"
    
    db_user = db.query(models.User).filter(models.User.username == user.username).first()
    
    # 若帳號不存在，或密碼比對失敗
    if not db_user or not verify_password(user.password, db_user.password_hash):
        # 紀錄登入失敗 (包含輸入的帳號與 IP)
        client_ip = request.client.host
        failed_attempt = models.FailedLogin(username=user.username, ip_address=client_ip)
        db.add(failed_attempt)
        db.commit()
        
        raise HTTPException(status_code=401, detail=generic_error_msg)
    
    log_operation(db, user.username, "LOGIN", "使用者成功登入", request.client.host)
    response.set_cookie(key="username", value=user.username, httponly=True,path="/")
    return {"status": "success", "message": "登入成功"}

@app.post("/api/upload")
def upload_file(
    request: Request,                   # 👈 接收請求資訊 (為了抓 IP)
    file: UploadFile = File(...), 
    username: str = Cookie(None),       # 👈 接收前端傳來的使用者帳號
    sql_db: Session = Depends(get_db)   # 👈 接收 SQLite 資料庫連線 (改名為 sql_db 避免衝突)
):
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB 
    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="檔案太大！請上傳小於 10MB 的檔案。")
    
    original_filename = file.filename
    file_ext = os.path.splitext(original_filename)[1].lower() 
    safe_filename = f"{uuid.uuid4().hex}{file_ext}"
    # 這是同步產生器
    def log_generator():
        try:
            # 1. 儲存檔案
            
            file_location = os.path.join(DOCS_DIR, safe_filename)
            with open(file_location, "wb+") as f:
                shutil.copyfileobj(file.file, f)
            
            msg1 = f"📥 檔案已儲存: {safe_filename}"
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

            # 4. 切分與寫入 (這邊的 db 是你原本的 Chroma 向量資料庫)
            text_splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
            chunks = text_splitter.split_documents(documents)
            
            db.add_documents(chunks)
            if hasattr(db, 'persist'):
                db.persist()
                
            # 5. 完成
            final_msg = f"✅ 處理完成！共加入 {len(chunks)} 個區塊。"
            logger.info(final_msg)

            # 👇 核心修改：當一切都成功處理完畢後，把紀錄寫進 SQLite
            # 注意這裡使用的是剛剛改名的 sql_db
            log_operation(sql_db, username, "UPLOAD", f"上傳檔案：{original_filename} (存為 {safe_filename})", request.client.host)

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