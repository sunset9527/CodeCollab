markdown
# TaskFlow Lite - 待办事项管理 API

基于 FastAPI 构建的轻量级任务管理后端，提供完整的用户认证、任务与清单管理功能，满足 PRD 中的 P0 与 P1 需求。

## 功能特性

- **用户认证**：邮箱注册、登录，JWT 鉴权，密码强度校验，登录失败锁定。
- **任务管理**：创建、查看（全部/今天/已完成）、修改状态、内联编辑、删除。
- **清单分类**：多清单管理，每个用户最多 10 个，支持重命名与删除。
- **搜索过滤**：关键词搜索标题，按优先级、清单、日期范围组合过滤。
- **截止日提醒**：提供今日到期未完成任务查询接口，供前端浏览器通知使用。
- **数据安全**：用户数据隔离，输入校验，SQL 注入防护（ORM）。

## 技术栈

- **Web 框架**：FastAPI
- **数据库**：SQLite（异步驱动 `aiosqlite`），可扩展至 PostgreSQL
- **ORM**：SQLAlchemy (async)
- **认证**：JWT (python-jose) + passlib (bcrypt)
- **数据校验**：Pydantic

## 快速开始

### 环境要求

- Python 3.8+
- pip

### 安装依赖

```bash
pip install -r requirements.txt
```

### 启动服务

```bash
uvicorn main:app --reload
```

默认运行在 `http://127.0.0.1:8000`。

### API 文档

启动后访问：
- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

## 项目结构

整个应用集中在一个 `main.py` 文件中，便于快速部署和演示。包含：

- 数据库模型定义（User, TaskList, Task）
- Pydantic 请求/响应模型
- 认证与鉴权依赖
- 所有路由处理函数

### 数据库初始化

首次启动时，FastAPI 的 `startup` 事件会自动创建所有表（SQLite 文件 `taskflow.db`）。

## 核心接口一览

| 方法   | 路径                       | 描述                     |
|--------|----------------------------|--------------------------|
| POST   | /register                  | 用户注册                 |
| POST   | /login                     | 用户登录，返回 JWT       |
| GET    | /tasks                     | 获取任务列表（支持筛选） |
| POST   | /tasks                     | 创建任务                 |
| PUT    | /tasks/{id}                | 更新任务信息             |
| PATCH  | /tasks/{id}/status         | 切换完成状态             |
| DELETE | /tasks/{id}                | 删除任务                 |
| GET    | /lists                     | 获取所有清单             |
| POST   | /lists                     | 创建清单                 |
| PUT    | /lists/{id}                | 重命名清单               |
| DELETE | /lists/{id}                | 删除清单                 |
| GET    | /tasks/due-today           | 今日到期未完成任务       |

### 认证方式

登录成功后获得 `access_token`，在后续请求头中添加：
```
Authorization: Bearer <access_token>
```

## 配置说明

可通过环境变量覆盖默认配置：

- `SECRET_KEY`：JWT 签名密钥（生产环境务必修改）
- `DATABASE_URL`：数据库连接串（默认使用 SQLite）

## 业务规则

- 密码长度至少 6 位
- 任务标题最多 200 字符
- 清单名称最多 20 字符
- 单个用户最多 10 个清单
- 单个用户最多 500 条未完成任务
- 截止日期不能早于今天，且不超过未来两年
- 连续登录失败 5 次锁定 15 分钟

## 测试验证

可使用内置的 Swagger UI 进行接口测试，或编写自动化测试脚本。

### 示例流程

1. 注册新用户
2. 登录获取 token
3. 创建个人清单和工作清单
4. 创建若干任务，设置截止日期和优先级
5. 切换视图查询任务
6. 修改任务状态、编辑标题
7. 删除任务或清单

所有接口均返回标准 HTTP 状态码和 JSON 响应。

## 生产部署建议

- 将 SQLite 替换为 PostgreSQL，并配置连接池
- 设置 CORS 允许源为实际前端域名
- 使用强随机 `SECRET_KEY`
- 考虑增加速率限制和更完善的日志记录
- 前端项目需另行开发，本仓库仅提供后端 API

## 许可证

MIT