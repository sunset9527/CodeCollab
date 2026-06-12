"""
业务逻辑层
包含任务和清单的服务类
"""
from datetime import datetime, date, time
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func
from models import Task, TaskList
from schemas import TaskCreate, TaskUpdate, ListCreate, ListUpdate, TaskResponse, ListResponse, TaskDeleteResponse

class TaskService:
    def __init__(self, db: Session):
        self.db = db

    def create_task(self, task_data: TaskCreate) -> TaskResponse:
        task = Task(
            title=task_data.title,
            notes=task_data.notes,
            due_date=task_data.due_date,
            due_time=task_data.due_time,
            priority=task_data.priority,
            tags=task_data.tags,
            list_id=task_data.list_id,
        )
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        return self._to_response(task)

    def get_task_by_id(self, task_id: int) -> Optional[TaskResponse]:
        task = self.db.query(Task).filter(Task.id == task_id).first()
        if task:
            return self._to_response(task)
        return None

    def get_tasks(
        self,
        view: Optional[str] = None,
        list_id: Optional[int] = None,
        priority: Optional[str] = None,
        status: Optional[str] = None,
        search: Optional[str] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
    ) -> List[TaskResponse]:
        query = self.db.query(Task)
        # 视图过滤
        today = date.today()
        if view == "today":
            # 今天到期或无日期的任务
            query = query.filter(
                or_(
                    Task.due_date == today,
                    Task.due_date.is_(None)
                )
            )
        elif view == "planned":
            # 有截止日期且未完成
            query = query.filter(Task.due_date.isnot(None), Task.completed == False)
        # 清单过滤
        if list_id is not None:
            query = query.filter(Task.list_id == list_id)
        # 优先级过滤
        if priority:
            query = query.filter(Task.priority == priority)
        # 状态过滤
        if status == "completed":
            query = query.filter(Task.completed == True)
        elif status == "active":
            query = query.filter(Task.completed == False)
        # 关键词搜索
        if search:
            search_term = f"%{search}%"
            query = query.filter(
                or_(
                    Task.title.ilike(search_term),
                    Task.notes.ilike(search_term),
                    Task.tags.cast(String).ilike(search_term)  # SQLite JSON字段搜索
                )
            )
        # 日期范围
        if date_from:
            query = query.filter(Task.due_date >= date_from)
        if date_to:
            query = query.filter(Task.due_date <= date_to)

        # 排序：优先级高在前，然后截止时间早在前，然后创建时间早在前
        # 优先级映射：p1=1, p2=2, p3=3, None=4
        priority_order = func.case(
            (Task.priority == "p1", 1),
            (Task.priority == "p2", 2),
            (Task.priority == "p3", 3),
            else_=4,
        )
        query = query.order_by(
            priority_order,
            Task.due_date.asc().nullslast(),
            Task.due_time.asc().nullslast(),
            Task.created_at.asc(),
        )
        tasks = query.all()
        return [self._to_response(t) for t in tasks]

    def update_task(self, task_id: int, task_data: TaskUpdate) -> Optional[TaskResponse]:
        task = self.db.query(Task).filter(Task.id == task_id).first()
        if not task:
            return None
        update_data = task_data.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(task, field, value)
        self.db.commit()
        self.db.refresh(task)
        return self._to_response(task)

    def mark_complete(self, task_id: int, completed: bool) -> Optional[TaskResponse]:
        task = self.db.query(Task).filter(Task.id == task_id).first()
        if not task:
            return None
        task.completed = completed
        task.completed_at = datetime.utcnow() if completed else None
        self.db.commit()
        self.db.refresh(task)
        return self._to_response(task)

    def delete_task(self, task_id: int) -> Optional[TaskDeleteResponse]:
        task = self.db.query(Task).filter(Task.id == task_id).first()
        if not task:
            return None
        # 复制响应
        response = self._to_response(task)
        self.db.delete(task)
        self.db.commit()
        return response

    def _to_response(self, task: Task) -> TaskResponse:
        """将 ORM 对象转换为 Pydantic 响应模型"""
        return TaskResponse(
            id=task.id,
            title=task.title,
            notes=task.notes,
            due_date=task.due_date,
            due_time=task.due_time,
            priority=task.priority,
            tags=task.tags or [],
            completed=task.completed,
            completed_at=task.completed_at,
            created_at=task.created_at,
            updated_at=task.updated_at,
            list_id=task.list_id,
            list=ListResponse.from_orm(task.list) if task.list else None,
        )

class ListService:
    def __init__(self, db: Session):
        self.db = db

    def create_list(self, list_data: ListCreate) -> ListResponse:
        lst = TaskList(name=list_data.name, color=list_data.color)
        self.db.add(lst)
        self.db.commit()
        self.db.refresh(lst)
        return ListResponse.from_orm(lst)

    def get_all_lists(self) -> List[ListResponse]:
        lists = self.db.query(TaskList).all()
        return [ListResponse.from_orm(l) for l in lists]

    def update_list(self, list_id: int, list_data: ListUpdate) -> Optional[ListResponse]:
        lst = self.db.query(TaskList).filter(TaskList.id == list_id).first()
        if not lst:
            return None
        update_data = list_data.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(lst, field, value)
        self.db.commit()
        self.db.refresh(lst)
        return ListResponse.from_orm(lst)

    def delete_list(self, list_id: int, cascade: bool = False) -> bool:
        lst = self.db.query(TaskList).filter(TaskList.id == list_id).first()
        if not lst:
            return False
        if cascade:
            # 级联删除清单下的所有任务
            self.db.query(Task).filter(Task.list_id == list_id).delete()
        else:
            # 将任务移到未分类（list_id=None）
            self.db.query(Task).filter(Task.list_id == list_id).update({Task.list_id: None})
        self.db.delete(lst)
        self.db.commit()
        return True