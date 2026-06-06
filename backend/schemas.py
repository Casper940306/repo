from pydantic import BaseModel

# --- 登入系統用的 ---
class UserAuth(BaseModel):
    username: str
    password: str

# --- AI 聊天用的 ---
class ChatRequest(BaseModel):
    message: str