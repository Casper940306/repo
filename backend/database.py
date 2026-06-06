from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.declarative import declarative_base

# 設定 SQLite 資料庫的儲存位置 (之後會自動產生一個 auth.db 檔案)
SQLALCHEMY_DATABASE_URL = "sqlite:///./auth.db"

# 建立資料庫引擎
engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)

# 建立會話工廠 (負責之後跟資料庫溝通)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 建立基底類別 (給之後的資料表繼承用的)
Base = declarative_base()

# 這個函數之後會用來發送資料庫請求
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()