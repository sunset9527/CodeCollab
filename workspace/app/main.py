```python
"""
学生管理系统 (Student Management System, SMS) - 主入口
FastAPI 应用实例及启动配置
"""
from fastapi import FastAPI
from app.database import engine, Base
from app.routers import router

# 创建数据库表（开发环境使用，生产应使用 Alembic 迁移）
Base.metadata.create_all(bind=engine)

app = FastAPI(title="学生管理系统 API", version="1.0.0")

# 包含所有子路由
app.include_router(router, prefix="/api/v1")


@app.get("/")
def root():
    return {"message": "欢迎使用学生管理系统，请访问 /docs 查看API文档"}
```