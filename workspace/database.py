"""
数据库连接与会话管理
使用 SQLite 本地存储，便于演示
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from datetime import datetime

SQLALCHEMY_DATABASE_URL = "sqlite:///./taskflow.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

# 为 created_at 和 updated_at 设置默认值
from sqlalchemy import event
from sqlalchemy.orm import Mapper

@event.listens_for(Base, "before_insert", propagate=True)
def set_timestamps_on_insert(mapper, connection, target):
    now = datetime.utcnow()
    if hasattr(target, "created_at") and target.created_at is None:
        target.created_at = now
    if hasattr(target, "updated_at") and target.updated_at is None:
        target.updated_at = now

@event.listens_for(Base, "before_update", propagate=True)
def set_timestamps_on_update(mapper, connection, target):
    now = datetime.utcnow()
    if hasattr(target, "updated_at"):
        target.updated_at = now