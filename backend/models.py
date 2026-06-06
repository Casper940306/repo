from sqlalchemy import Column, Integer, String, DateTime
from database import Base
from datetime import datetime

# 定義「使用者」資料表
class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    password_hash = Column(String)  # 這裡只存加密後的密碼，不存明文

# 定義「登入失敗紀錄」資料表
class FailedLogin(Base):
    __tablename__ = "failed_logins"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, index=True)
    ip_address = Column(String)
    attempt_time = Column(DateTime, default=datetime.utcnow)

class OperationLog(Base):
    __tablename__ = "operation_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, index=True)       # 誰做的
    action = Column(String, index=True)         # 做了什麼 (例如：LOGIN, UPLOAD, DELETE)
    details = Column(String, nullable=True)     # 詳細資訊 (例如：上傳了 report.pdf)
    ip_address = Column(String, nullable=True)  # 來源 IP
    timestamp = Column(DateTime, default=datetime.utcnow) # 發生時間