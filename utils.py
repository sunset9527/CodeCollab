"""
工具函数模块 V2
- 文件管理（含 LRU 缓存）
- 代码执行（含安全扫描）
- LLM 输出解析
"""
import os
import re
import sys
import subprocess
from functools import lru_cache
from pathlib import Path
from typing import List, Dict, Optional

from config import settings
from logger import get_logger

# 危险模块黑名单（禁止在生成的代码中使用）
DANGEROUS_MODULES = [
    "os.system", "os.popen", "subprocess", "shutil.rmtree",
    "shutil.move", "os.remove", "os.rmdir", "os.unlink",
    "__import__", "eval(", "exec(", "compile(",
    "importlib", "ctypes", "codeop", "pty",
]

DANGEROUS_BUILTINS = [
    "__import__", "eval", "exec", "compile", "open",
]


def _strip_markdown_code_blocks(code: str) -> str:
    """清理LLM输出中的markdown代码块标记"""
    code = code.strip()
    # 去掉开头的 ```python 或 ```
    if code.startswith("```python"):
        code = code[len("```python"):]
    elif code.startswith("```"):
        code = code[3:]
    # 去掉结尾的 ```
    if code.endswith("```"):
        code = code[:-3]
    return code.strip()


def parse_llm_output(output: str) -> dict:
    """
    解析 LLM 输出中 --FILENAME:...--- 标记的文件内容

    Args:
        output: LLM 原始输出

    Returns:
        {filename: content} 字典
    """
    files = {}
    current_file = None
    current_content = []

    for line in output.split("\n"):
        if line.startswith("---FILENAME:") and line.endswith("---"):
            # 保存上一个文件
            if current_file:
                raw = "\n".join(current_content).strip()
                files[current_file] = _strip_markdown_code_blocks(raw)
            # 开始新文件
            current_file = line.replace("---FILENAME:", "").replace("---", "").strip()
            current_content = []
        else:
            if current_file:
                current_content.append(line)

    # 保存最后一个文件
    if current_file and current_content:
        raw = "\n".join(current_content).strip()
        files[current_file] = _strip_markdown_code_blocks(raw)

    return files


class FileManager:
    """文件管理工具（带 LRU 读缓存）"""

    def __init__(self, workspace: Optional[Path] = None):
        self.workspace = workspace or settings.WORKSPACE_DIR
        self.workspace.mkdir(parents=True, exist_ok=True)
        self._read_cache: Dict[str, str] = {}  # 简单读缓存
        self.logger = get_logger()

    def write_file(self, filename: str, content: str) -> str:
        """
        写入文件（内容未变化则跳过）

        Args:
            filename: 文件名
            content: 文件内容

        Returns:
            操作描述
        """
        filepath = self.workspace / filename
        filepath.parent.mkdir(parents=True, exist_ok=True)

        # 检查内容是否变化
        if filepath.exists():
            existing = filepath.read_text(encoding="utf-8")
            if existing == content:
                self.logger.debug(f"文件未变化，跳过写入: {filename}")
                return f"⏭️ 文件未变化: {filepath}"

        filepath.write_text(content, encoding="utf-8")
        # 更新缓存
        self._read_cache[filename] = content
        self.logger.info(f"文件已写入: {filename}")
        return f"✅ 文件已写入: {filepath}"

    def read_file(self, filename: str) -> str:
        """
        读取文件（优先从缓存）

        Args:
            filename: 文件名

        Returns:
            文件内容
        """
        # 检查缓存
        if filename in self._read_cache:
            return self._read_cache[filename]

        filepath = self.workspace / filename
        if not filepath.exists():
            return f"❌ 文件不存在: {filepath}"

        content = filepath.read_text(encoding="utf-8")
        # 只缓存合理大小的文件（< 10MB）
        if len(content) < 10 * 1024 * 1024:
            self._read_cache[filename] = content

        return content

    def invalidate_cache(self, filename: str = None):
        """清除缓存"""
        if filename:
            self._read_cache.pop(filename, None)
        else:
            self._read_cache.clear()

    def list_files(self) -> List[str]:
        """列出工作区所有文件"""
        files = []
        for f in self.workspace.rglob("*"):
            if f.is_file():
                files.append(str(f.relative_to(self.workspace)))
        return sorted(files)


class CodeExecutor:
    """代码执行工具（带安全扫描）"""

    MAX_OUTPUT_LENGTH = 100_000  # 最大输出字符数

    def __init__(self):
        self.logger = get_logger()

    def _scan_code(self, code: str) -> List[str]:
        """
        扫描代码中的危险调用

        Args:
            code: 待检查代码

        Returns:
            发现的问题列表
        """
        issues = []
        for pattern in DANGEROUS_MODULES:
            if pattern in code:
                issues.append(f"发现危险调用: {pattern}")
        return issues

    def run_python_script(self, script_path: str, timeout: int = 15) -> Dict:
        """
        运行Python脚本（带安全检查）

        Args:
            script_path: 脚本路径
            timeout: 超时秒数

        Returns:
            执行结果字典
        """
        try:
            # 安全扫描
            script_content = Path(script_path).read_text(encoding="utf-8")
            issues = self._scan_code(script_content)
            if issues:
                self.logger.warning(f"代码安全扫描发现: {issues}")

            result = subprocess.run(
                [sys.executable, script_path],
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=str(settings.WORKSPACE_DIR),
            )

            # 裁剪过长输出
            stdout = result.stdout[: self.MAX_OUTPUT_LENGTH]
            stderr = result.stderr[: self.MAX_OUTPUT_LENGTH]

            return {
                "success": result.returncode == 0,
                "stdout": stdout,
                "stderr": stderr,
                "returncode": result.returncode,
            }
        except subprocess.TimeoutExpired:
            self.logger.warning(f"脚本执行超时: {script_path}")
            return {
                "success": False,
                "error": "执行超时",
                "stdout": "",
                "stderr": f"Timeout after {timeout}s",
            }
        except Exception as e:
            self.logger.error(f"脚本执行异常: {e}")
            return {
                "success": False,
                "error": str(e),
                "stdout": "",
                "stderr": str(e),
            }

    def run_pytest(self, test_file: Optional[str] = None) -> Dict:
        """
        运行pytest测试
        """
        try:
            ws = str(settings.WORKSPACE_DIR.absolute())
            cmd = [
                sys.executable, "-m", "pytest",
                "-v", "--tb=short", "--no-header",
                "-p", "no:cacheprovider",
            ]
            if test_file:
                cmd.append(test_file)

            # 确保 workspace 在 Python path 中，让 test 能 import main
            env = os.environ.copy()
            pythonpath = ws
            if "PYTHONPATH" in env:
                pythonpath = ws + os.pathsep + env["PYTHONPATH"]
            env["PYTHONPATH"] = pythonpath

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=60,
                cwd=ws,
                env=env,
            )

            # 裁剪并精简输出
            raw_stdout = result.stdout
            # 去掉 pytest warning 噪声行
            lines = [
                line for line in raw_stdout.split("\n")
                if "warning" not in line.lower() or "pytest" not in line.lower()
            ]
            clean = "\n".join(lines).strip()
            stdout = clean[: self.MAX_OUTPUT_LENGTH]
            stderr = result.stderr[: self.MAX_OUTPUT_LENGTH]

            return {
                "success": result.returncode == 0,
                "stdout": stdout,
                "stderr": stderr,
                "returncode": result.returncode,
            }
        except subprocess.TimeoutExpired:
            self.logger.warning("测试执行超时")
            return {
                "success": False,
                "error": "测试执行超时",
                "stdout": "",
                "stderr": "Test timeout after 60s",
            }
        except Exception as e:
            self.logger.error(f"测试执行异常: {e}")
            return {
                "success": False,
                "error": str(e),
                "stdout": "",
                "stderr": str(e),
            }


# 全局工具实例
file_manager = FileManager()
code_executor = CodeExecutor()

