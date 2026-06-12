"""
Agent 基类
提供所有 Agent 的公共功能：LLM 实例管理、chain 构建、输出解析
"""
from abc import ABC, abstractmethod
from typing import Optional

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import Runnable

from llm_client import get_llm, invoke_with_retry
from logger import get_logger


class BaseAgent(ABC):
    """Agent 抽象基类"""

    # 子类需要覆盖的属性
    system_prompt: str = "You are a helpful AI assistant."
    human_prompt: str = "{input}"
    temperature: float = 0.3
    use_chat_history: bool = False
    max_retries: int = 3

    def __init__(self):
        self.logger = get_logger()
        self.llm = get_llm(temperature=self.temperature)
        self.output_parser = StrOutputParser()
        self.chain = self._build_chain()

    def _build_chain(self) -> Runnable:
        """构建 LangChain chain"""
        if self.use_chat_history:
            prompt = ChatPromptTemplate.from_messages([
                ("system", self.system_prompt),
                MessagesPlaceholder(variable_name="chat_history", optional=True),
                ("human", self.human_prompt),
            ])
        else:
            prompt = ChatPromptTemplate.from_messages([
                ("system", self.system_prompt),
                ("human", self.human_prompt),
            ])

        return prompt | self.llm | self.output_parser

    def invoke(self, inputs: dict, retry: bool = True) -> str:
        """
        调用 LLM chain

        Args:
            inputs: chain 输入参数
            retry: 是否启用自动重试

        Returns:
            LLM 输出字符串
        """
        if retry:
            return invoke_with_retry(self.chain, inputs, max_retries=self.max_retries)
        return self.chain.invoke(inputs)

    @staticmethod
    def parse_llm_output(output: str) -> dict:
        """
        解析 LLM 输出中 ---FILENAME:...--- 标记的文件内容
        返回 {filename: content}
        """
        from utils import parse_llm_output as _parse
        return _parse(output)

    @staticmethod
    def extract_json(output: str) -> Optional[str]:
        """
        从 LLM 输出中提取 JSON 字符串

        支持 ```json ... ``` 和 ``` ... ``` 格式

        Args:
            output: LLM 原始输出

        Returns:
            提取的 JSON 字符串，失败返回 None
        """
        import re

        # 尝试 ```json ... ``` 格式
        match = re.search(r"```json\s*([\s\S]*?)```", output)
        if match:
            return match.group(1).strip()

        # 尝试 ``` ... ``` 格式
        match = re.search(r"```\s*([\s\S]*?)```", output)
        if match:
            return match.group(1).strip()

        # 尝试直接的 JSON 对象
        stripped = output.strip()
        if stripped.startswith("{") and stripped.endswith("}"):
            return stripped

        return None
