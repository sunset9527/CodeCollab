"""
Pydantic 模型（请求/响应 schema）
"""
from datetime import date, time, datetime
from typing import List, Optional
from pydantic import BaseModel, Field

# ---------- 任务 Schema ----------
class RawTaskCreate(BaseModel):
    """支持原始文本或字段创建"""
    raw_text: Optional[str] = None          # 自然语言输入
    title: Optional[str] = None
    due_date: Optional[date] = None
    due_time: Optional[time] = None
    priority: Optional[str] = None          # p1, p2, p3
    list_id: Optional[int] = None
    tags: List[str] = []
    notes: Optional[str] = ""

class TaskCreate(BaseModel):
    """标准任务创建"""
    title: str
    due_date: Optional[date] = None
    due_time: Optional[time] = None
    priority: Optional[str] = None
    list_id: Optional[int] = None
    tags: List[str] = []
    notes: Optional[str] = ""

class TaskUpdate(BaseModel):
    """任务更新（所有字段可选）"""
    title: Optional[str] = None
    notes: Optional[str] = None
    due_date: Optional[date] = None
    due_time: Optional[time] = None
    priority: Optional[str] = None
    list_id: Optional[int] = None
    tags: Optional[List[str]] = None

class TaskComplete(BaseModel):
    completed: bool

class TaskResponse(BaseModel):
    id: int
    title: str
    notes: str
    due_date: Optional[date] = None
    due_time: Optional[time] = None
    priority: Optional[str] = None
    tags: List[str] = []
    completed: bool
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    list_id: Optional[int] = None
    list: Optional['ListResponse'] = None   # 关联清单信息

    class Config:
        orm_mode = True

class TaskDeleteResponse(TaskResponse):
    """删除响应，返回完整任务信息"""
    pass

# ---------- 清单 Schema ----------
class ListCreate(BaseModel):
    name: str
    color: Optional[str] = "#3498db"

class ListUpdate(BaseModel):
    name: Optional[str] = None
    color: Optional[str] = None

class ListResponse(BaseModel):
    id: int
    name: str
    color: str
    created_at: datetime
    updated_at: datetime

    class Config:
        orm_mode = True

# 解决前向引用
TaskResponse.update_forward_refs()