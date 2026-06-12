"""
数据库模型定义
使用 SQLAlchemy ORM
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Date, Time, JSON, ForeignKey
from sqlalchemy.orm import relationship
from database import Base

class TaskList(Base):
    __tablename__ = "lists"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False, unique=True)
    color = Column(String, default="#3498db")  # 默认蓝色
    created_at = Column(DateTime, default=None)
    updated_at = Column(DateTime, default=None, onupdate=None)

    tasks = relationship("Task", back_populates="list", cascade="save-update, merge")

class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    notes = Column(String, default="")
    due_date = Column(Date, nullable=True)
    due_time = Column(Time, nullable=True)      # 具体时间，可选
    priority = Column(String, default=None)     # p1, p2, p3 或 None
    tags = Column(JSON, default=[])             # 标签列表，如 ["个人", "急"]
    completed = Column(Boolean, default=False)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=None)
    updated_at = Column(DateTime, default=None, onupdate=None)
    list_id = Column(Integer, ForeignKey("lists.id"), nullable=True)

    list = relationship("TaskList", back_populates="tasks")