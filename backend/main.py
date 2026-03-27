from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import requests
import os

app = FastAPI()

# 允許前端跨域呼叫 API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 設定 Ollama 的網址 (預設指向 Docker 內部的 ollama 容器)
OLLAMA_API_URL = os.getenv("OLLAMA_API_URL", "http://ollama:11434")

class ChatRequest(BaseModel):
    message: str

@app.post("/api/chat")
def chat_with_gemma(request: ChatRequest):
    payload = {
        "model": "gemma3:4b",
        "messages": [
            {"role": "user", "content": request.message}
        ],
        "stream": False
    }

    try:
        # 向 Ollama 發送請求
        response = requests.post(f"{OLLAMA_API_URL}/api/chat", json=payload)
        response.raise_for_status() 
        
        # 回傳 AI 的回覆
        result = response.json()
        return {"reply": result["message"]["content"]}
        
    except requests.exceptions.RequestException as e:
        raise HTTPException(status_code=500, detail=f"無法連線至 Ollama: {str(e)}")