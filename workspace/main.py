"""
待办事项管理程序 - TaskFlow Lite 后端 API
基于 FastAPI + SQLAlchemy + JWT 实现
"""

import os
import re
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel, EmailStr, Field, validator
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Boolean, Date, select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

# ---------------------------
# 应用配置
# ---------------------------
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./taskflow.db")
SECRET_KEY = os.getenv("SECRET_KEY", "supersecretkey")  # 生产环境请更换
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 天

# 业务常量
MAX_TASK_TITLE_LENGTH = 200
MAX_LIST_NAME_LENGTH = 20
MAX_LISTS_PER_USER = 10
MAX_UNCOMPLETED_TASKS = 500
MIN_PASSWORD_LENGTH = 6
MAX_LOGIN_ATTEMPTS = 5
LOCK_DURATION_MINUTES = 15

# ---------------------------
# 数据库设置（异步 SQLite）
# ---------------------------
engine = create_async_engine(DATABASE_URL, echo=False, future=True)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
Base = declarative_base()

# ---------------------------
# 数据库模型
# ---------------------------
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    failed_attempts = Column(Integer, default=0)
    locked_until = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    lists = relationship("TaskList", back_populates="user", cascade="all, delete-orphan")
    tasks = relationship("Task", back_populates="user", cascade="all, delete-orphan")


class TaskList(Base):
    __tablename__ = "task_lists"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(MAX_LIST_NAME_LENGTH), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    user = relationship("User", back_populates="lists")
    tasks = relationship("Task", back_populates="list")


class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(MAX_TASK_TITLE_LENGTH), nullable=False)
    completed = Column(Boolean, default=False, nullable=False)
    priority = Column(String, default="中")  # 高/中/低
    due_date = Column(Date, nullable=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    list_id = Column(Integer, ForeignKey("task_lists.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    user = relationship("User", back_populates="tasks")
    list = relationship("TaskList", back_populates="tasks")


# ---------------------------
# Pydantic 模型（请求/响应）
# ---------------------------
class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=MIN_PASSWORD_LENGTH)
    confirm_password: str

    @validator("confirm_password")
    def passwords_match(cls, v, values):
        if "password" in values and v != values["password"]:
            raise ValueError("两次输入的密码不一致")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    id: int
    email: str

    class Config:
        orm_mode = True


class TaskListCreate(BaseModel):
    name: str = Field(..., max_length=MAX_LIST_NAME_LENGTH)


class TaskListUpdate(BaseModel):
    name: str = Field(..., max_length=MAX_LIST_NAME_LENGTH)


class TaskListResponse(BaseModel):
    id: int
    name: str

    class Config:
        orm_mode = True


class TaskCreate(BaseModel):
    title: str = Field(..., max_length=MAX_TASK_TITLE_LENGTH)
    due_date: Optional[str] = None  # ISO format date
    priority: str = Field("中", regex="^(高|中|低)$")
    list_id: Optional[int] = None

    @validator("due_date")
    def validate_due_date(cls, v):
        if v:
            try:
                date_obj = datetime.strptime(v, "%Y-%m-%d").date()
                if date_obj < datetime.utcnow().date():
                    raise ValueError("截止日期不能是过去的日期")
                if date_obj > datetime.utcnow().date() + timedelta(days=730):  # 2年
                    raise ValueError("截止日期不能超过未来两年")
            except ValueError:
                raise ValueError("日期格式无效，正确格式：YYYY-MM-DD")
        return v


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=MAX_TASK_TITLE_LENGTH)
    due_date: Optional[str] = None
    priority: Optional[str] = Field(None, regex="^(高|中|低)$")

    @validator("due_date")
    def validate_due_date(cls, v):
        if v:
            try:
                date_obj = datetime.strptime(v, "%Y-%m-%d").date()
            except ValueError:
                raise ValueError("日期格式无效，正确格式：YYYY-MM-DD")
        return v


class TaskStatusUpdate(BaseModel):
    completed: bool


class TaskResponse(BaseModel):
    id: int
    title: str
    completed: bool
    priority: str
    due_date: Optional[str] = None
    list_id: Optional[int] = None
    created_at: datetime

    class Config:
        orm_mode = True

    @validator("due_date", pre=True)
    def format_due_date(cls, v):
        if v:
            return v.isoformat() if isinstance(v, datetime) else str(v)
        return None


class TaskDeleteResponse(BaseModel):
    message: str = "任务已删除"


class ListDeleteResponse(BaseModel):
    message: str = "清单已删除"


# ---------------------------
# 工具函数与依赖
# ---------------------------
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(lambda: AsyncSessionLocal()),
) -> User:
    token = credentials.credentials
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="无效的认证令牌")
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="无效的认证令牌")

    async with db as session:
        result = await session.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()
        if user is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户不存在")
        # 检查锁定状态
        if user.locked_until and user.locked_until > datetime.now(timezone.utc):
            raise HTTPException(status_code=status.HTTP_423_LOCKED, detail="账户已锁定，请稍后再试")
        return user


# ---------------------------
# FastAPI 应用初始化
# ---------------------------
app = FastAPI(title="TaskFlow Lite API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 开发阶段允许所有源，生产需限制
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


# ---------------------------
# 认证路由
# ---------------------------
@app.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(body: RegisterRequest):
    async with AsyncSessionLocal() as db:
        # 检查邮箱是否已注册
        result = await db.execute(select(User).where(User.email == body.email))
        existing_user = result.scalar_one_or_none()
        if existing_user:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="该邮箱已注册")

        # 创建新用户
        new_user = User(
            email=body.email,
            password_hash=hash_password(body.password),
        )
        db.add(new_user)
        try:
            await db.commit()
            await db.refresh(new_user)
            return new_user
        except IntegrityError:
            await db.rollback()
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="该邮箱已注册")


@app.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest):
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(User).where(User.email == body.email))
        user = result.scalar_one_or_none()
        if user is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="邮箱或密码错误")

        # 检查锁定
        now = datetime.now(timezone.utc)
        if user.locked_until and user.locked_until > now:
            raise HTTPException(status_code=status.HTTP_423_LOCKED, detail="账户已锁定，请稍后再试")

        if not verify_password(body.password, user.password_hash):
            # 增加失败次数
            user.failed_attempts += 1
            if user.failed_attempts >= MAX_LOGIN_ATTEMPTS:
                user.locked_until = now + timedelta(minutes=LOCK_DURATION_MINUTES)
            await db.commit()
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="邮箱或密码错误")

        # 登录成功，重置失败计数
        user.failed_attempts = 0
        user.locked_until = None
        await db.commit()

        access_token = create_access_token(data={"sub": user.email})
        return {"access_token": access_token, "token_type": "bearer"}


# ---------------------------
# 清单管理路由
# ---------------------------
@app.get("/lists", response_model=List[TaskListResponse])
async def get_lists(current_user: User = Depends(get_current_user)):
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(TaskList).where(TaskList.user_id == current_user.id)
        )
        lists = result.scalars().all()
        return lists


@app.post("/lists", response_model=TaskListResponse, status_code=status.HTTP_201_CREATED)
async def create_list(
    body: TaskListCreate,
    current_user: User = Depends(get_current_user),
):
    async with AsyncSessionLocal() as db:
        # 检查清单数量限制
        count_result = await db.execute(
            select(func.count()).select_from(TaskList).where(TaskList.user_id == current_user.id)
        )
        count = count_result.scalar()
        if count >= MAX_LISTS_PER_USER:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"最多只能创建 {MAX_LISTS_PER_USER} 个清单")

        new_list = TaskList(name=body.name, user_id=current_user.id)
        db.add(new_list)
        try:
            await db.commit()
            await db.refresh(new_list)
            return new_list
        except IntegrityError:
            await db.rollback()
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="创建失败")


@app.put("/lists/{list_id}", response_model=TaskListResponse)
async def rename_list(
    list_id: int,
    body: TaskListUpdate,
    current_user: User = Depends(get_current_user),
):
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(TaskList).where(TaskList.id == list_id, TaskList.user_id == current_user.id)
        )
        task_list = result.scalar_one_or_none()
        if not task_list:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="清单不存在")
        task_list.name = body.name
        await db.commit()
        await db.refresh(task_list)
        return task_list


@app.delete("/lists/{list_id}", response_model=ListDeleteResponse)
async def delete_list(
    list_id: int,
    current_user: User = Depends(get_current_user),
):
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(TaskList).where(TaskList.id == list_id, TaskList.user_id == current_user.id)
        )
        task_list = result.scalar_one_or_none()
        if not task_list:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="清单不存在")

        # 根据需求，删除清单时可以选择迁移任务到默认清单，或一并删除任务。这里采用一并删除任务。
        # 或者我们先将该清单下的任务取消归属（设置为 None），以保留任务但移除清单关联。
        # 这里为简单，同时删除关联任务（实际产品中通常提示用户选择）。
        # 注意：cascade 设置了 delete-orphan，但手动删除清单前要先清除任务关联
        # 我们选择将任务 list_id 设为 None，这样任务不会丢失，但归属变为“无清单”
        await db.execute(
            Task.__table__.update()
            .where(Task.list_id == list_id, Task.user_id == current_user.id)
            .values(list_id=None)
        )
        await db.delete(task_list)
        await db.commit()
        return {"message": "清单已删除"}


# ---------------------------
# 任务管理路由
# ---------------------------
@app.get("/tasks", response_model=List[TaskResponse])
async def get_tasks(
    view: str = Query("all", regex="^(all|today|completed)$"),
    search: Optional[str] = None,
    priority: Optional[str] = Query(None, regex="^(高|中|低)$"),
    list_id: Optional[int] = None,
    due_after: Optional[str] = None,  # YYYY-MM-DD
    due_before: Optional[str] = None,
    current_user: User = Depends(get_current_user),
):
    async with AsyncSessionLocal() as db:
        query = select(Task).where(Task.user_id == current_user.id)

        if view == "today":
            today = datetime.utcnow().date()
            query = query.where(Task.due_date == today)
        elif view == "completed":
            query = query.where(Task.completed == True)
        else:
            # "all" 默认不过滤完成状态，但可以根据需求决定是否包含已完成
            pass

        if search:
            query = query.where(Task.title.ilike(f"%{search}%"))
        if priority:
            query = query.where(Task.priority == priority)
        if list_id is not None:
            query = query.where(Task.list_id == list_id)
        if due_after:
            try:
                after_date = datetime.strptime(due_after, "%Y-%m-%d").date()
                query = query.where(Task.due_date >= after_date)
            except ValueError:
                raise HTTPException(status_code=400, detail="due_after 日期格式无效")
        if due_before:
            try:
                before_date = datetime.strptime(due_before, "%Y-%m-%d").date()
                query = query.where(Task.due_date <= before_date)
            except ValueError:
                raise HTTPException(status_code=400, detail="due_before 日期格式无效")

        query = query.order_by(Task.created_at.desc())
        result = await db.execute(query)
        tasks = result.scalars().all()
        return tasks


@app.post("/tasks", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
async def create_task(
    body: TaskCreate,
    current_user: User = Depends(get_current_user),
):
    async with AsyncSessionLocal() as db:
        # 检查未完成任务数量限制
        count_result = await db.execute(
            select(func.count()).select_from(Task).where(
                Task.user_id == current_user.id, Task.completed == False
            )
        )
        count = count_result.scalar()
        if count >= MAX_UNCOMPLETED_TASKS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"未完成任务不能超过 {MAX_UNCOMPLETED_TASKS} 条，请先完成或删除一些任务",
            )

        due_date = None
        if body.due_date:
            due_date = datetime.strptime(body.due_date, "%Y-%m-%d").date()

        # 如果提供了 list_id，验证其属于当前用户
        if body.list_id:
            list_result = await db.execute(
                select(TaskList).where(TaskList.id == body.list_id, TaskList.user_id == current_user.id)
            )
            task_list = list_result.scalar_one_or_none()
            if not task_list:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="清单不存在")

        new_task = Task(
            title=body.title,
            priority=body.priority,
            due_date=due_date,
            list_id=body.list_id,
            user_id=current_user.id,
        )
        db.add(new_task)
        await db.commit()
        await db.refresh(new_task)
        return new_task


@app.put("/tasks/{task_id}", response_model=TaskResponse)
async def update_task(
    task_id: int,
    body: TaskUpdate,
    current_user: User = Depends(get_current_user),
):
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Task).where(Task.id == task_id, Task.user_id == current_user.id)
        )
        task = result.scalar_one_or_none()
        if not task:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="任务不存在")

        update_data = body.dict(exclude_unset=True)
        if "title" in update_data:
            task.title = update_data["title"]
        if "priority" in update_data:
            task.priority = update_data["priority"]
        if "due_date" in update_data:
            if update_data["due_date"]:
                task.due_date = datetime.strptime(update_data["due_date"], "%Y-%m-%d").date()
            else:
                task.due_date = None
        # 标题非空验证（Pydantic 确保不为空）
        await db.commit()
        await db.refresh(task)
        return task


@app.patch("/tasks/{task_id}/status", response_model=TaskResponse)
async def update_task_status(
    task_id: int,
    body: TaskStatusUpdate,
    current_user: User = Depends(get_current_user),
):
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Task).where(Task.id == task_id, Task.user_id == current_user.id)
        )
        task = result.scalar_one_or_none()
        if not task:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="任务不存在")

        task.completed = body.completed
        await db.commit()
        await db.refresh(task)
        return task


@app.delete("/tasks/{task_id}", response_model=TaskDeleteResponse)
async def delete_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
):
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Task).where(Task.id == task_id, Task.user_id == current_user.id)
        )
        task = result.scalar_one_or_none()
        if not task:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="任务不存在")

        await db.delete(task)
        await db.commit()
        return {"message": "任务已删除"}


# ---------------------------
# 提醒接口（前台轮询或一次性获取今日到期未完成任务）
# ---------------------------
@app.get("/tasks/due-today", response_model=List[TaskResponse])
async def get_due_today_tasks(
    current_user: User = Depends(get_current_user),
):
    async with AsyncSessionLocal() as db:
        today = datetime.utcnow().date()
        result = await db.execute(
            select(Task).where(
                Task.user_id == current_user.id,
                Task.due_date == today,
                Task.completed == False,
            )
        )
        tasks = result.scalars().all()
        return tasks


# ---------------------------
# 健康检查与根路径
# ---------------------------
@app.get("/")
async def root():
    return {"message": "TaskFlow Lite API 运行中"}