# 🤖 CodeCollab AI - 多智能体协作编程系统

基于 LangGraph 构建的多Agent协作编程系统，模拟真实软件开发流程。

## ✨ 功能特性

- 📋 **产品经理Agent**: 分析用户需求，生成专业PRD文档
- 💻 **程序员Agent**: 根据PRD编写高质量Python代码
- 🧪 **测试员Agent**: 编写单元测试，执行测试并生成Bug报告
- 🔄 **智能迭代闭环**: 测试不通过自动返回程序员修复
- 🎨 **Web界面**: 基于Streamlit的友好交互界面
- 📦 **一键导出**: 代码打包下载

## 🏗️ 系统架构

```
用户需求
    ↓
📋 产品经理Agent → 生成PRD文档
    ↓
💻 程序员Agent → 编写代码 + README
    ↓
🧪 测试员Agent → 编写测试 + 执行测试
    ↓
✅ 测试通过? → 是: 交付 | 否: 返回程序员修复
```

## 🚀 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置API Key

复制 `.env.example` 为 `.env`，填入你的API Key：

```env
DEEPSEEK_API_KEY=your_api_key_here
# 或使用 OpenAI
# OPENAI_API_KEY=your_api_key_here
# MODEL_PROVIDER=openai
```

### 3. 运行

#### 方式一：命令行运行

```bash
python workflow.py "写一个待办事项管理程序，支持添加、删除、标记完成"
```

#### 方式二：Web界面运行（推荐）

```bash
streamlit run app.py
```

然后访问 http://localhost:8501

## 📁 项目结构

```
codecollab/
├── agents/
│   ├── __init__.py
│   ├── product_manager.py   # 产品经理Agent
│   ├── programmer.py        # 程序员Agent
│   └── tester.py            # 测试员Agent
├── utils.py                 # 工具函数（文件管理、代码执行）
├── workflow.py              # LangGraph工作流定义
├── app.py                   # Streamlit Web界面
├── config.py                # 配置管理
├── llm_client.py            # LLM客户端封装
├── requirements.txt         # 依赖列表
├── .env.example             # 环境变量模板
└── workspace/               # 生成的代码和文件（自动创建）
    ├── PRD.md
    ├── main.py
    ├── README.md
    ├── requirements.txt
    └── test_main.py
```

## 🎯 使用示例

### 示例1：简单的计算器

```bash
python workflow.py "写一个计算器程序，支持加减乘除运算"
```

### 示例2：数据处理工具

```bash
python workflow.py "写一个CSV文件处理工具，支持数据清洗、统计分析"
```

## 🧠 技术栈

| 技术 | 用途 |
|------|------|
| **LangGraph** | Agent工作流编排 |
| **LangChain** | LLM应用框架 |
| **DeepSeek / OpenAI** | 大语言模型 |
| **Streamlit** | Web界面 |
| **pytest** | 测试框架 |
| **Pydantic** | 数据验证 |

## 📝 Agent设计详解

### 产品经理Agent
- 理解用户模糊需求
- 生成结构化PRD文档
- 定义验收标准和排期

### 程序员Agent
- 技术选型与架构设计
- 编写高质量Python代码
- 根据Bug反馈修复代码

### 测试员Agent
- 设计全面的测试用例
- 编写pytest单元测试
- 执行测试并生成Bug报告

## 🔧 配置说明

在 `.env` 文件中可以配置：

```env
# 模型选择
MODEL_PROVIDER=deepseek    # deepseek / openai
MODEL_NAME=deepseek-chat   # 模型名称

# 项目配置
WORKSPACE_DIR=./workspace  # 输出目录
MAX_ITERATIONS=5           # 最大迭代次数
DEBUG_MODE=True            # 调试模式
```

## 🎓 学习要点

这个项目展示了以下核心技术：

1. **多智能体协作**: 不同角色Agent分工协作
2. **状态管理**: LangGraph的State机制
3. **条件分支**: 根据测试结果决定下一步
4. **工具封装**: 文件操作、代码执行沙箱
5. **提示工程**: 专业角色的Prompt设计

## 📄 许可证

MIT License

## 🤝 贡献

欢迎提交Issue和Pull Request！

---

**简历亮点关键词**：
- 多智能体协作系统
- LangGraph工作流编排
- ReAct / Plan-and-Execute范式
- 代码生成与自动测试
- 工程化落地能力
- 完整的闭环反馈机制