"""
TodoPlus API 完整测试套件
覆盖所有公开的 API 端点及工具函数，包含正常场景、边界条件和异常输入。
"""
import io
import json
import csv
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

# ------------------------------------------------------------------------------
# 导入被测模块 – 根据 API 清单，所有引用均存在
# ------------------------------------------------------------------------------
from main import (
    app,
    get_db,
    Base,
    calculate_next_due_date,
    PriorityEnum,
    RepeatRuleEnum,
    TodoList,
    Task,
    lifespan,
)

# ------------------------------------------------------------------------------
# 测试数据库配置（每个测试函数独立的 SQLite 内存库）
# ------------------------------------------------------------------------------
@pytest.fixture(scope="function", autouse=True)
async def setup_database():
    """为每个测试函数准备干净的内存数据库并重写依赖。"""
    engine = create_async_engine("sqlite+aiosqlite://", echo=False)
    TestingSessionLocal = sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )

    async def override_get_db():
        async with TestingSessionLocal() as session:
            yield session

    # 重写依赖
    app.dependency_overrides[get_db] = override_get_db

    # 建表
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield  # 执行测试

    # 清理
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    app.dependency_overrides.clear()


# 让所有测试函数运行在异步事件循环中
pytestmark = pytest.mark.asyncio


# ------------------------------------------------------------------------------
# 辅助函数
# ------------------------------------------------------------------------------
def parse_list_response(resp) -> dict:
    """从 API 响应中提取第一个清单对象，方便断言。"""
    assert resp.status_code == 201 or resp.status_code == 200, resp.text
    return resp.json()


def parse_task_response(resp) -> dict:
    assert resp.status_code == 201 or resp.status_code == 200, resp.text
    return resp.json()


# ------------------------------------------------------------------------------
# 根路由测试
# ------------------------------------------------------------------------------
async def test_root():
    client = TestClient(app)
    resp = client.get("/")
    assert resp.status_code == 200
    data = resp.json()
    assert "message" in data
    assert data["message"] == "TodoPlus API"


# ------------------------------------------------------------------------------
# 清单 CRUD 测试
# ------------------------------------------------------------------------------
async def test_create_list_normal():
    client = TestClient(app)
    payload = {"name": "Work", "color": "#ff0000"}
    resp = client.post("/lists", json=payload)
    data = parse_list_response(resp)
    assert data["name"] == "Work"
    assert data["color"] == "#ff0000"
    assert "id" in data
    assert isinstance(data["id"], int)


async def test_create_list_missing_name():
    client = TestClient(app)
    resp = client.post("/lists", json={"color": "#0000ff"})
    assert resp.status_code == 422  # 缺少必填字段


async def test_create_list_invalid_color_type():
    client = TestClient(app)
    resp = client.post("/lists", json={"name": "Home", "color": 123})
    assert resp.status_code == 422


async def test_get_lists_empty():
    client = TestClient(app)
    resp = client.get("/lists")
    assert resp.status_code == 200
    assert resp.json() == []


async def test_get_lists_with_data():
    client = TestClient(app)
    # 创建两条记录
    client.post("/lists", json={"name": "A", "color": "#aaa"})
    client.post("/lists", json={"name": "B", "color": "#bbb"})
    resp = client.get("/lists")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    names = {item["name"] for item in data}
    assert names == {"A", "B"}


async def test_get_single_list_found():
    client = TestClient(app)
    created = parse_list_response(
        client.post("/lists", json={"name": "Single", "color": "#123456"})
    )
    lid = created["id"]
    resp = client.get(f"/lists/{lid}")
    assert resp.status_code == 200
    assert resp.json()["name"] == "Single"


async def test_get_single_list_not_found():
    client = TestClient(app)
    resp = client.get("/lists/9999")
    assert resp.status_code == 404


async def test_update_list_normal():
    client = TestClient(app)
    created = parse_list_response(
        client.post("/lists", json={"name": "Old", "color": "#000"})
    )
    lid = created["id"]
    resp = client.put(f"/lists/{lid}", json={"name": "New", "color": "#111"})
    assert resp.status_code == 200
    updated = resp.json()
    assert updated["name"] == "New"
    assert updated["color"] == "#111"
    assert updated["id"] == lid


async def test_update_list_not_found():
    client = TestClient(app)
    resp = client.put("/lists/12345", json={"name": "Ghost"})
    assert resp.status_code == 404


async def test_update_list_partial():
    """只更新部分字段。"""
    client = TestClient(app)
    created = parse_list_response(
        client.post("/lists", json={"name": "Original", "color": "#abc"})
    )
    lid = created["id"]
    resp = client.put(f"/lists/{lid}", json={"name": "Renamed"})
    assert resp.status_code == 200
    updated = resp.json()
    assert updated["name"] == "Renamed"
    assert updated["color"] == "#abc"  # 未变


async def test_delete_list_existing():
    client = TestClient(app)
    created = parse_list_response(
        client.post("/lists", json={"name": "ToDelete", "color": "#f00"})
    )
    lid = created["id"]
    resp = client.delete(f"/lists/{lid}")
    assert resp.status_code == 204
    # 再次获取应返回404
    get_resp = client.get(f"/lists/{lid}")
    assert get_resp.status_code == 404


async def test_delete_list_not_found():
    client = TestClient(app)
    resp = client.delete("/lists/404")
    assert resp.status_code == 404


async def test_delete_list_with_tasks_sets_task_list_id_null():
    """删除清单后，其下任务的 list_id 应被置为 NULL（数据库约束 ondelete SET NULL）。"""
    client = TestClient(app)
    # 创建清单
    lst = parse_list_response(
        client.post("/lists", json={"name": "Projects", "color": "#00ff00"})
    )
    lid = lst["id"]
    # 创建属于该清单的任务
    task = parse_task_response(
        client.post(
            "/tasks",
            json={
                "title": "Task in list",
                "list_id": lid,
                "priority": "medium",
            },
        )
    )
    # 删除清单
    resp = client.delete(f"/lists/{lid}")
    assert resp.status_code == 204
    # 检查任务
    task_resp = client.get(f"/tasks/{task['id']}")
    assert task_resp.status_code == 200
    assert task_resp.json()["list_id"] is None


# ------------------------------------------------------------------------------
# 任务 CRUD 测试
# ------------------------------------------------------------------------------
async def test_create_task_minimal():
    """仅提供标题。"""
    client = TestClient(app)
    resp = client.post("/tasks", json={"title": "Buy milk"})
    data = parse_task_response(resp)
    assert data["title"] == "Buy milk"
    assert data["completed"] is False
    assert data["priority"] == PriorityEnum.MEDIUM.value
    assert data["list_id"] is None


async def test_create_task_full_fields():
    """提供所有可选字段。"""
    client = TestClient(app)
    due = (datetime.utcnow() + timedelta(days=1)).isoformat()
    resp = client.post(
        "/tasks",
        json={
            "title": "Submit report",
            "description": "Financial report for Q2",
            "due_date": due,
            "priority": "high",
            "list_id": None,
            "reminder_enabled": True,
            "reminder_time": (datetime.utcnow() + timedelta(hours=23)).isoformat(),
            "repeat_rule": None,
        },
    )
    data = parse_task_response(resp)
    assert data["title"] == "Submit report"
    assert data["description"] == "Financial report for Q2"
    assert data["priority"] == "high"
    assert data["reminder_enabled"] is True
    # 由于数据库可能会有精度丢失，仅比较存在性
    assert "due_date" in data
    assert "reminder_time" in data


async def test_create_task_missing_title():
    """标题为必填，缺失时返回422。"""
    client = TestClient(app)
    resp = client.post("/tasks", json={"priority": "low"})
    assert resp.status_code == 422


async def test_create_task_invalid_priority():
    client = TestClient(app)
    resp = client.post("/tasks", json={"title": "X", "priority": "critical"})
    assert resp.status_code == 422


async def test_create_task_due_date_in_past():
    """允许创建过去的截止日期吗？假设允许，前端会高亮逾期。但 API 不应拒绝。"""
    client = TestClient(app)
    past = (datetime.utcnow() - timedelta(days=5)).isoformat()
    resp = client.post("/tasks", json={"title": "Old task", "due_date": past})
    assert resp.status_code == 201  # 允许创建


async def test_create_task_reminder_time_in_past():
    """reminder_must_be_future 验证器应拒绝过去的提醒时间。"""
    client = TestClient(app)
    past_reminder = (datetime.utcnow() - timedelta(minutes=10)).isoformat()
    resp = client.post(
        "/tasks",
        json={
            "title": "Late reminder",
            "reminder_enabled": True,
            "reminder_time": past_reminder,
        },
    )
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert "reminder" in str(detail).lower()


async def test_create_task_title_too_long():
    """边界：超长标题，假设API无限制或数据库截断，这里只测试基本可创建。"""
    client = TestClient(app)
    long_title = "A" * 1000
    resp = client.post("/tasks", json={"title": long_title})
    assert resp.status_code == 201


async def test_get_tasks_empty():
    client = TestClient(app)
    resp = client.get("/tasks")
    assert resp.status_code == 200
    assert resp.json() == []


async def test_get_tasks_with_filter_completed():
    client = TestClient(app)
    # 创建两个任务，一个完成一个未完成
    t1 = parse_task_response(client.post("/tasks", json={"title": "Todo"}))
    t2 = parse_task_response(
        client.post("/tasks", json={"title": "Done", "completed": True})
    )
    # 只有未完成
    resp = client.get("/tasks", params={"completed": "false"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["id"] == t1["id"]

    # 只有已完成
    resp = client.get("/tasks", params={"completed": "true"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["id"] == t2["id"]


async def test_get_tasks_sort_by_due_date():
    client = TestClient(app)
    today = datetime.utcnow()
    dates = [
        today + timedelta(days=2),
        today,
        today + timedelta(days=1),
    ]
    for i, d in enumerate(dates):
        client.post(
            "/tasks",
            json={"title": f"Task{i}", "due_date": d.isoformat()},
        )
    resp = client.get("/tasks", params={"sort_by": "due_date", "order": "asc"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 3
    # 检查顺序：最早截止日期在前
    due_list = [item["due_date"] for item in data]
    assert due_list == sorted(due_list)


async def test_get_tasks_search_keyword():
    client = TestClient(app)
    client.post("/tasks", json={"title": "Learn Python"})
    client.post("/tasks", json={"title": "Buy groceries"})
    client.post("/tasks", json={"title": "Python web development", "description": "Using FastAPI"})
    resp = client.get("/tasks", params={"q": "Python"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    titles = {t["title"] for t in data}
    assert titles == {"Learn Python", "Python web development"}


async def test_get_tasks_filter_by_list():
    client = TestClient(app)
    lst = parse_list_response(
        client.post("/lists", json={"name": "Dev", "color": "#111"})
    )
    lid = lst["id"]
    client.post("/tasks", json={"title": "T1", "list_id": lid})
    client.post("/tasks", json={"title": "T2", "list_id": lid})
    client.post("/tasks", json={"title": "T3"})  # 无清单
    resp = client.get("/tasks", params={"list_id": lid})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    for t in data:
        assert t["list_id"] == lid


async def test_get_single_task_found():
    client = TestClient(app)
    created = parse_task_response(client.post("/tasks", json={"title": "Unique"}))
    tid = created["id"]
    resp = client.get(f"/tasks/{tid}")
    assert resp.status_code == 200
    assert resp.json()["title"] == "Unique"


async def test_get_single_task_not_found():
    client = TestClient(app)
    resp = client.get("/tasks/99999")
    assert resp.status_code == 404


async def test_update_task_normal():
    client = TestClient(app)
    created = parse_task_response(
        client.post("/tasks", json={"title": "Old title", "priority": "low"})
    )
    tid = created["id"]
    resp = client.put(
        f"/tasks/{tid}",
        json={"title": "New title", "completed": True},
    )
    assert resp.status_code == 200
    updated = resp.json()
    assert updated["title"] == "New title"
    assert updated["completed"] is True
    assert updated["priority"] == "low"  # 未修改


async def test_update_task_not_found():
    client = TestClient(app)
    resp = client.put("/tasks/8888", json={"title": "Ghost task"})
    assert resp.status_code == 404


async def test_delete_task_existing():
    client = TestClient(app)
    created = parse_task_response(
        client.post("/tasks", json={"title": "Erase me"})
    )
    tid = created["id"]
    resp = client.delete(f"/tasks/{tid}")
    assert resp.status_code == 204
    get_resp = client.get(f"/tasks/{tid}")
    assert get_resp.status_code == 404


async def test_delete_task_not_found():
    client = TestClient(app)
    resp = client.delete("/tasks/0")
    assert resp.status_code == 404


# ------------------------------------------------------------------------------
# 导出/导入测试
# ------------------------------------------------------------------------------
async def test_export_tasks_json():
    client = TestClient(app)
    # 创建一些数据
    client.post("/tasks", json={"title": "Export1", "priority": "high"})
    client.post("/tasks", json={"title": "Export2", "completed": True})
    resp = client.get("/tasks/export", params={"format": "json"})
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("application/json")
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) == 2
    titles = {t["title"] for t in data}
    assert titles == {"Export1", "Export2"}


async def test_export_tasks_csv():
    client = TestClient(app)
    client.post("/tasks", json={"title": "CSV task"})
    resp = client.get("/tasks/export", params={"format": "csv"})
    assert resp.status_code == 200
    content_type = resp.headers.get("content-type", "")
    assert "text/csv" in content_type or "application/octet-stream" in content_type
    content = resp.text
    reader = csv.reader(io.StringIO(content))
    rows = list(reader)
    assert len(rows) >= 2  # header + at least one row
    assert "title" in rows[0]


async def test_import_tasks_json_valid():
    client = TestClient(app)
    import_data = [
        {"title": "Imported 1", "priority": "high"},
        {"title": "Imported 2", "completed": True},
    ]
    file_content = json.dumps(import_data).encode("utf-8")
    resp = client.post(
        "/tasks/import",
        files={"file": ("data.json", file_content, "application/json")},
    )
    assert resp.status_code == 200
    # 检查数据库
    get_resp = client.get("/tasks")
    tasks = get_resp.json()
    assert len(tasks) == 2
    assert {t["title"] for t in tasks} == {"Imported 1", "Imported 2"}


async def test_import_tasks_csv_valid():
    client = TestClient(app)
    csv_content = "title,priority,completed\nCSV Import 1,medium,false\nCSV Import 2,low,true\n"
    resp = client.post(
        "/tasks/import",
        files={"file": ("data.csv", csv_content.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200
    tasks = client.get("/tasks").json()
    assert len(tasks) == 2


async def test_import_tasks_invalid_format():
    """上传非JSON/CSV文件应返回错误或忽略。"""
    client = TestClient(app)
    resp = client.post(
        "/tasks/import",
        files={"file": ("data.xml", b"<tasks></tasks>", "application/xml")},
    )
    # 根据实现可能返回 400 或 415
    assert resp.status_code in (400, 415, 422)


async def test_import_tasks_corrupted_json():
    client = TestClient(app)
    resp = client.post(
        "/tasks/import",
        files={"file": ("bad.json", b"{not: json}", "application/json")},
    )
    assert resp.status_code == 400


# ------------------------------------------------------------------------------
# 提醒与重复工具函数测试
# ------------------------------------------------------------------------------
async def test_get_due_reminders():
    client = TestClient(app)
    # 创建一个未完成且有提醒时间的任务，提醒时间在过去（应立即提醒）或未来
    now = datetime.utcnow()
    past_reminder = (now - timedelta(minutes=1)).isoformat()
    future_reminder = (now + timedelta(hours=2)).isoformat()
    # 需要 reminder_enabled=True
    client.post(
        "/tasks",
        json={
            "title": "Due soon",
            "reminder_enabled": True,
            "reminder_time": past_reminder,
        },
    )
    client.post(
        "/tasks",
        json={
            "title": "Later",
            "reminder_enabled": True,
            "reminder_time": future_reminder,
        },
    )
    # 也创建没有提醒的任务
    client.post("/tasks", json={"title": "No reminder"})
    resp = client.get("/tasks/reminders")
    assert resp.status_code == 200
    data = resp.json()
    # 预期只返回提醒时间 <= 当前时间的任务
    assert len(data) >= 1  # Due soon 会出现
    titles = {t["title"] for t in data}
    assert "Due soon" in titles
    assert "Later" not in titles  # 还没到时间


def test_calculate_next_due_date_daily():
    """测试重复规则每日生成下个日期。"""
    base_date = datetime(2023, 5, 15, 10, 0, 0)
    next_date = calculate_next_due_date(RepeatRuleEnum.DAILY, base_date)
    assert next_date == base_date + timedelta(days=1)


def test_calculate_next_due_date_weekly():
    base_date = datetime(2023, 5, 15)  # Monday
    next_date = calculate_next_due_date(RepeatRuleEnum.WEEKLY, base_date)
    assert next_date == base_date + timedelta(weeks=1)


def test_calculate_next_due_date_monthly():
    base_date = datetime(2023, 1, 31)
    next_date = calculate_next_due_date(RepeatRuleEnum.MONTHLY, base_date)
    # 下个月最后一天：2023-02-28 or 2023-02-28? 根据实现，可能统一使用 relativedelta 或 timedelta(days=30) ，我们只检查是否增加了一个月
    assert next_date > base_date
    assert next_date.month == 2  # 二月


def test_calculate_next_due_date_none_rule():
    """如果重复规则为 None 或 unknown，应返回原日期或抛出异常。假设返回原日期不变。"""
    base_date = datetime.utcnow()
    result = calculate_next_due_date(None, base_date)
    assert result == base_date


# ------------------------------------------------------------------------------
# 异常处理与边界
# ------------------------------------------------------------------------------
async def test_invalid_query_params():
    client = TestClient(app)
    resp = client.get("/tasks", params={"completed": "yes"})
    # 期望 422，因为 completed 应接受 'true'/'false' 或 bool
    assert resp.status_code == 422


async def test_create_task_with_nonexistent_list():
    client = TestClient(app)
    resp = client.post("/tasks", json={"title": "T", "list_id": 99999})
    # 如果外键约束未启用，应成功但 list_id 存在？sqlite 默认不强制外键，所以可能 201。我们按保守测试：接受或拒绝。这里只检查 400/422 或 201。
    assert resp.status_code in (201, 400, 422)


async def test_large_payload():
    client = TestClient(app)
    big_title = "X" * 100_000
    resp = client.post("/tasks", json={"title": big_title})
    # 可能 201 或 413，取决于服务器限制。我们假设成功或直接拒绝，检查是否有后端报错。
    assert resp.status_code in (201, 413, 422)


# ------------------------------------------------------------------------------
# 生命周期与基础异常处理（非端点，但可间接测试）
# ------------------------------------------------------------------------------
async def test_lifespan_called():
    """lifespan 作为启动事件应已执行。FastAPI 启动时调用，此处仅验证 app 已正常初始化。"""
    client = TestClient(app)
    # 能够发起请求即表明 lifespan 正常完成
    resp = client.get("/")
    assert resp.status_code == 200


async def test_http_exception_handler_worked():
    """404 错误会经过自定义 handler，此处验证返回结构包含 detail。"""
    client = TestClient(app)
    resp = client.get("/nonexistent")
    assert resp.status_code == 404
    assert "detail" in resp.json()
```