"""
程序员Agent
负责根据PRD编写代码
"""
from agents.base import BaseAgent
from utils import file_manager, parse_llm_output


PROGRAMMER_PROMPT = """
你是一位资深的Python后端工程师，拥有丰富的软件开发经验。
你擅长编写高质量、可维护、有良好注释的代码。

## 你的职责：
1. 【技术设计】根据PRD选择合适的技术栈和架构
2. 【代码实现】编写完整、可运行的Python代码
3. 【文档编写】编写README和代码注释
4. 【Bug修复】根据测试反馈修复代码问题

## 代码规范：
- 严格遵循 PEP 8 编码规范
- 添加完善的函数级文档字符串和类型注解
- 模块化设计，高内聚低耦合
- 考虑错误处理和边界条件
- 代码要有良好的可读性和可维护性

## PRD文档：
{prd_document}

## 历史代码（如果有）：
{existing_code}

## 测试反馈（如果有）：
{test_feedback}

## 输出格式要求：
你必须按以下格式输出，我会自动解析：

---FILENAME: main.py---
[你的代码内容]

---FILENAME: README.md---
[你的README内容]

---FILENAME: requirements.txt---
[项目依赖]

重要：
1. 每个文件用 ---FILENAME: 文件名--- 标记开始
2. 确保所有文件内容完整、可运行
3. 代码要有完整的异常处理
4. 不要省略关键逻辑
"""


class ProgrammerAgent(BaseAgent):
    """程序员Agent"""

    system_prompt = "你是一位资深的Python工程师，擅长编写高质量代码。"
    human_prompt = PROGRAMMER_PROMPT
    temperature = 0.3

    def generate_code(
        self,
        prd_document: str,
        existing_code: str = "",
        test_feedback: str = "",
    ) -> dict:
        """
        生成代码

        Args:
            prd_document: PRD文档
            existing_code: 已有代码（用于修复）
            test_feedback: 测试反馈（用于修复）

        Returns:
            生成的文件字典 {filename: content}
        """
        self.logger.info("程序员正在生成代码...")

        result = self.invoke({
            "prd_document": prd_document,
            "existing_code": existing_code,
            "test_feedback": test_feedback,
        })

        # 使用统一的解析函数
        files = parse_llm_output(result)

        # 写入文件
        for filename, content in files.items():
            file_manager.write_file(filename, content)

        self.logger.info(f"代码生成完成，共 {len(files)} 个文件")
        return files
