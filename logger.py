"""
统一日志系统
支持控制台 + 文件输出，DEBUG 模式控制日志级别
"""
import logging
import sys
from pathlib import Path
from logging.handlers import RotatingFileHandler


def setup_logger(
    name: str = "codecollab",
    log_dir: Path = None,
    debug: bool = False,
) -> logging.Logger:
    """
    创建配置好的 logger 实例

    Args:
        name: logger 名称
        log_dir: 日志文件目录
        debug: 是否开启 DEBUG 模式

    Returns:
        配置完毕的 Logger
    """
    logger = logging.getLogger(name)

    # 避免重复添加 handler
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG if debug else logging.INFO)

    # 日志格式
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%H:%M:%S",
    )

    # 控制台 handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.DEBUG if debug else logging.INFO)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # 文件 handler（带轮转）
    if log_dir:
        log_dir = Path(log_dir)
        log_dir.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_dir / "codecollab.log",
            maxBytes=5 * 1024 * 1024,  # 5MB
            backupCount=3,
            encoding="utf-8",
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger


# 默认 logger 实例（延迟初始化）
_logger: logging.Logger | None = None


def get_logger() -> logging.Logger:
    """获取全局 logger 实例"""
    global _logger
    if _logger is None:
        from config import settings

        _logger = setup_logger(
            name="codecollab",
            log_dir=settings.WORKSPACE_DIR / "logs",
            debug=settings.DEBUG_MODE,
        )
    return _logger
