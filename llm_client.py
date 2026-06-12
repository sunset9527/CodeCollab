"""
LLM 客户端封装 V2
- LLMPool：按 (provider, model, temperature) 缓存实例，共享连接池
- 带指数退避的重试机制
- 可配置超时
"""
import time
from functools import lru_cache
from typing import Optional

from langchain_openai import ChatOpenAI
from langchain_core.runnables import Runnable

from config import settings, MODEL_CONFIGS


class LLMPool:
    """LLM 实例池，按参数缓存复用"""

    _instances: dict[tuple, ChatOpenAI] = {}

    @classmethod
    def get(
        cls,
        model_provider: Optional[str] = None,
        model_name: Optional[str] = None,
        temperature: float = 0.7,
    ) -> ChatOpenAI:
        """
        获取或创建 LLM 实例

        Args:
            model_provider: 模型提供商 (deepseek / openai)
            model_name: 模型名称
            temperature: 温度参数

        Returns:
            ChatOpenAI 实例（带重试配置）
        """
        provider = model_provider or settings.MODEL_PROVIDER
        model = model_name or settings.MODEL_NAME
        cache_key = (provider, model, temperature)

        if cache_key not in cls._instances:
            cls._instances[cache_key] = cls._create_instance(provider, model, temperature)

        return cls._instances[cache_key]

    @classmethod
    def _create_instance(
        cls, provider: str, model: str, temperature: float
    ) -> ChatOpenAI:
        """创建新的 LLM 实例"""
        config = MODEL_CONFIGS.get(provider, MODEL_CONFIGS["deepseek"])

        api_key = getattr(settings, config["api_key_env"], "")
        if not api_key:
            raise ValueError(f"请在 .env 文件中配置 {config['api_key_env']}")

        kwargs = {
            "model": model,
            "api_key": api_key,
            "temperature": temperature,
            "max_retries": 3,
            "request_timeout": 120.0,
        }

        if config["base_url"]:
            kwargs["base_url"] = config["base_url"]

        return ChatOpenAI(**kwargs)

    @classmethod
    def clear(cls):
        """清空所有缓存实例"""
        cls._instances.clear()

    @classmethod
    def info(cls) -> dict:
        """返回当前池状态"""
        return {
            "instance_count": len(cls._instances),
            "keys": [f"{p}/{m}/t={t}" for (p, m, t) in cls._instances],
        }


def get_llm(
    model_provider: Optional[str] = None,
    model_name: Optional[str] = None,
    temperature: float = 0.7,
) -> ChatOpenAI:
    """
    获取 LLM 实例（委托给 LLMPool）

    Args:
        model_provider: 模型提供商
        model_name: 模型名称
        temperature: 温度参数

    Returns:
        ChatOpenAI 实例
    """
    return LLMPool.get(model_provider, model_name, temperature)


def invoke_with_retry(
    chain: Runnable,
    inputs: dict,
    max_retries: int = 3,
    base_delay: float = 1.0,
) -> str:
    """
    带指数退避的 chain.invoke 包装

    Args:
        chain: LangChain Runnable
        inputs: 输入字典
        max_retries: 最大重试次数
        base_delay: 基础延迟秒数（指数增长）

    Returns:
        LLM 输出字符串

    Raises:
        RuntimeError: 所有重试均失败
    """
    from logger import get_logger

    logger = get_logger()
    last_error = None

    for attempt in range(max_retries + 1):
        try:
            if attempt > 0:
                logger.warning(f"LLM 调用重试 ({attempt}/{max_retries})...")
            return chain.invoke(inputs)
        except Exception as e:
            last_error = e
            if attempt < max_retries:
                delay = base_delay * (2 ** attempt)
                logger.warning(
                    f"LLM 调用失败: {e}，{delay:.1f}s 后重试 ({attempt + 1}/{max_retries})"
                )
                time.sleep(delay)
            else:
                logger.error(f"LLM 调用失败，已达最大重试次数: {e}")

    raise RuntimeError(f"LLM 调用在 {max_retries} 次重试后仍然失败") from last_error
