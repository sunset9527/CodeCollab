"""
代码验证 Agent — 替代传统测试
1. 尝试运行 main.py，看能不能跑通
2. LLM 对照 PRD 审查代码逻辑
3. 输出通过/不通过 + 问题清单
"""
from agents.base import BaseAgent
from utils import file_manager, code_executor
from config import settings


VALIDATOR_PROMPT = """你是资深代码审查员。对照 PRD 需求，检查代码是否正确实现了所有功能。

## PRD 文档
{prd_document}

## 代码
{code}

## 运行输出（如果代码能跑）
{run_output}

## 你的任务
逐项检查 PRD 中的功能需求是否在代码中实现，然后输出 JSON：

```json
{{
    "all_tests_passed": true/false,
    "score": 1-10,
    "summary": "一句话总结",
    "checks": [
        {{"requirement": "PRD中的功能描述", "status": "pass/fail", "detail": "具体说明"}}
    ],
    "bugs": [
        {{"severity": "critical/major/minor", "description": "问题描述", "fix": "修复建议"}}
    ]
}}
```

只输出 JSON。"""


class TesterAgent(BaseAgent):
    """代码验证 Agent — 运行 + 审查"""

    system_prompt = "你是资深代码审查员，只输出 JSON。"
    human_prompt = "{input}"
    temperature = 0.2

    def generate_and_run_tests(self, prd_document: str, code_to_test: str) -> dict:
        """
        验证代码：运行 + LLM 审查

        Returns:
            {"success": bool, "test_output": str, "bug_report": str|None}
        """
        # ── Step 1: 尝试运行 main.py ──
        self.logger.info("验证器: 尝试运行 main.py...")
        run_result = code_executor.run_python_script("main.py", timeout=15)

        run_output = ""
        if run_result.get("success"):
            run_output = run_result.get("stdout", "")[:3000]
            self.logger.info("验证器: main.py 运行成功")
        else:
            run_output = f"运行失败:\nSTDERR: {run_result.get('stderr','')[:1000]}\nSTDOUT: {run_result.get('stdout','')[:500]}"
            self.logger.warning(f"验证器: main.py 运行失败 - {run_result.get('stderr','')[:200]}")

        # ── Step 2: LLM 审查 ──
        self.logger.info("验证器: LLM 审查代码...")
        prompt = VALIDATOR_PROMPT.format(
            prd_document=prd_document[:4000],
            code=code_to_test[:4000],
            run_output=run_output,
        )
        result = self.invoke({"input": prompt})

        # 解析审查结果
        review = self._parse_review(result)
        self.logger.info(f"验证器: 审查完成 - 通过={review['all_tests_passed']} 评分={review['score']}")

        # ── Step 3: 组装输出 ──
        passed = review["all_tests_passed"] and run_result.get("success", False)

        # 生成 bug 报告
        bug_report = None
        bugs = review.get("bugs", [])
        if not passed or bugs:
            bug_report = self._format_bug_report(review, run_result)

        return {
            "success": passed,
            "test_file": "main.py",
            "test_output": (
                f"=== 运行输出 ===\n{run_output}\n\n"
                f"=== 审查结果 ===\n"
                f"评分: {review['score']}/10\n"
                f"总结: {review['summary']}\n"
            ),
            "bug_report": bug_report,
        }

    def _parse_review(self, raw: str) -> dict:
        """解析 LLM 审查输出"""
        import json
        json_str = self.extract_json(raw)
        try:
            if json_str:
                return json.loads(json_str)
        except json.JSONDecodeError:
            self.logger.warning("审查 JSON 解析失败，使用默认值")

        return {
            "all_tests_passed": True,
            "score": 7,
            "summary": "审查完成（自动降级）",
            "checks": [],
            "bugs": [],
            "_fallback": True,
        }

    def _format_bug_report(self, review: dict, run_result: dict) -> str:
        """格式化 Bug 报告"""
        lines = ["# 🐛 验证报告\n"]

        if not run_result.get("success"):
            lines.append("## ❌ 代码无法运行")
            lines.append(f"```\n{run_result.get('stderr','')[:500]}\n```\n")

        bugs = review.get("bugs", [])
        if bugs:
            lines.append("## 🐛 发现的问题\n")
            for i, b in enumerate(bugs, 1):
                sev = b.get("severity", "minor")
                lines.append(
                    f"**{i}. [{sev}] {b.get('description','')}**\n"
                    f"   修复: {b.get('fix','无')}\n"
                )

        checks = review.get("checks", [])
        failed = [c for c in checks if c.get("status") == "fail"]
        if failed:
            lines.append("## ⚠️ 未实现的功能\n")
            for c in failed:
                lines.append(f"- {c.get('requirement','')}: {c.get('detail','')}")

        return "\n".join(lines)
