"""
配置管理模块 V2
使用 Pydantic v2 BaseSettings 最佳实践
"""
import os
from pathlib import Path
from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings

# 加载环境变量
load_dotenv()


class Settings(BaseSettings):
    """项目配置"""

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }

    # LLM配置
    DEEPSEEK_API_KEY: str = Field(
        default="",
        description="DeepSeek API Key",
    )
    OPENAI_API_KEY: str = Field(
        default="",
        description="OpenAI API Key",
    )

    # 模型选择
    MODEL_PROVIDER: str = Field(
        default="deepseek",
        description="模型提供商: deepseek / openai",
    )
    MODEL_NAME: str = Field(
        default="deepseek-v4-pro",
        description="模型名称",
    )

    # 项目配置
    WORKSPACE_DIR: Path = Field(
        default=Path("./workspace"),
        description="输出目录",
    )
    MAX_ITERATIONS: int = Field(
        default=5,
        ge=1,
        le=20,
        description="最大迭代次数",
    )
    DEBUG_MODE: bool = Field(
        default=True,
        description="调试模式",
    )

    @property
    def workspace_path(self) -> Path:
        """确保 workspace 存在后返回路径"""
        self.WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
        return self.WORKSPACE_DIR


# 全局配置实例
settings = Settings()

# 确保 workspace 目录存在
settings.WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)


# 模型配置映射
MODEL_CONFIGS = {
    "deepseek": {
        "base_url": "https://api.deepseek.com",
        "api_key_env": "DEEPSEEK_API_KEY",
    },
    "openai": {
        "base_url": None,
        "api_key_env": "OPENAI_API_KEY",
    },
}
