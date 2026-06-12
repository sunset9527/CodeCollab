```python
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# 使用 SQLite 简化部署，实际生产可替换为 PostgreSQL
SQLALCHEMY_DATABASE_URL = "sqlite:///./sms.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """
    依赖注入：获取数据库会话
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```