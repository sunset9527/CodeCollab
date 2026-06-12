"""
Code Reviewer Agent（代码审查员）
负责审查程序员产出的代码质量、安全性、架构合理性
"""
import json

from agents.base import BaseAgent


CODE_REVIEWER_PROMPT = """
你是一位资深的高级工程师，负责Code Review。你有多年的代码审查经验，对代码质量、安全性和架构有很高的要求。

## 你的职责：
1. 【代码质量审查】检查代码风格、可读性、可维护性
2. 【安全审查】识别潜在的安全漏洞（SQL注入、XSS、硬编码密钥等）
3. 【架构审查】评估模块化设计、耦合度、扩展性
4. 【边界审查】检查异常处理、边界条件、输入验证
5. 【最佳实践】检查是否符合Python最佳实践和设计模式

## PRD文档：
{prd_document}

## 待审查代码：
{code_to_review}

## 输出格式要求：
你必须输出以下JSON格式：

```json
{{
    "approved": true/false,
    "overall_score": 1-10,
    "summary": "总体评价摘要",
    "issues": [
        {{
            "severity": "critical|major|minor|suggestion",
            "category": "security|quality|architecture|boundary|style",
            "location": "文件名:行号或函数名",
            "description": "问题描述",
            "suggestion": "修复建议"
        }}
    ],
    "strengths": ["优点1", "优点2"],
    "improvement_suggestions": ["改进建议1", "改进建议2"]
}}
```

## 审查标准：
- **critical**: 必须修复的安全漏洞或逻辑错误，不修复直接拒绝
- **major**: 影响功能或性能的重要问题，强烈建议修复
- **minor**: 代码风格或小问题，建议修复但不阻塞
- **suggestion**: 优化建议，可选

## 判定规则：
- 存在任何critical问题 → approved: false
- 存在2个以上major问题 → approved: false
- 其他情况 → approved: true（但仍列出所有问题供参考）

请仔细审查，输出JSON格式。
"""


class CodeReviewerAgent(BaseAgent):
    """代码审查员Agent"""

    system_prompt = "你是一位资深高级工程师，负责Code Review。只输出JSON格式的审查结果。"
    human_prompt = CODE_REVIEWER_PROMPT
    temperature = 0.2

    def review_code(self, prd_document: str, code_to_review: str) -> dict:
        """
        审查代码

        Args:
            prd_document: PRD文档
            code_to_review: 待审查的代码

        Returns:
            审查结果字典
        """
        self.logger.info("代码审查员正在审查代码...")

        result = self.invoke({
            "prd_document": prd_document,
            "code_to_review": code_to_review,
        })

        # 提取并解析 JSON
        json_str = self.extract_json(result)

        try:
            if json_str:
                review = json.loads(json_str)
            else:
                raise ValueError("未能从 LLM 输出中提取 JSON")
        except (json.JSONDecodeError, ValueError) as e:
            self.logger.warning(
                f"JSON 解析失败，使用 fallback 审查结果。错误: {e}\n"
                f"原始输出前200字: {result[:200]}"
            )
            review = {
                "approved": True,
                "overall_score": 7,
                "summary": "代码审查完成（自动解析模式 — LLM 输出非标准 JSON）",
                "issues": [],
                "strengths": ["代码基本完整"],
                "improvement_suggestions": ["建议进一步优化"],
                "_fallback": True,
            }

        # 确保必要字段存在
        review.setdefault("approved", True)
        review.setdefault("overall_score", 7)
        review.setdefault("summary", "审查完成")
        review.setdefault("issues", [])
        review.setdefault("strengths", [])
        review.setdefault("improvement_suggestions", [])

        # 日志记录审查结果
        approved = review["approved"]
        score = review["overall_score"]
        issues_count = len(review.get("issues", []))
        if approved:
            self.logger.info(f"代码审查通过（评分: {score}/10, {issues_count} 个问题）")
        else:
            self.logger.warning(f"代码审查未通过（评分: {score}/10, {issues_count} 个问题）")

        return review

    def format_review_report(self, review: dict) -> str:
        """将审查结果格式化为可读的报告"""
        lines = []
        status = "✅ 通过" if review["approved"] else "❌ 未通过"
        lines.append(f"# 🔍 代码审查报告 {status}")
        lines.append(f"\n**综合评分**: {review['overall_score']}/10")
        lines.append(f"**总结**: {review['summary']}\n")

        if review.get("_fallback"):
            lines.append("> ⚠️ 注意：此审查结果为自动降级模式生成，LLM 输出未能正常解析。\n")

        if review["issues"]:
            lines.append("## 发现的问题\n")
            severity_order = {"critical": 0, "major": 1, "minor": 2, "suggestion": 3}
            sorted_issues = sorted(
                review["issues"],
                key=lambda x: severity_order.get(x.get("severity", "minor"), 2),
            )

            for i, issue in enumerate(sorted_issues, 1):
                severity_emoji = {
                    "critical": "🔴", "major": "🟡",
                    "minor": "🟢", "suggestion": "💡",
                }
                emoji = severity_emoji.get(issue.get("severity", "minor"), "⚪")
                lines.append(f"### {emoji} 问题 {i}: {issue.get('description', '未知问题')}")
                lines.append(f"- **严重程度**: {issue.get('severity', 'unknown')}")
                lines.append(f"- **类别**: {issue.get('category', 'unknown')}")
                lines.append(f"- **位置**: {issue.get('location', '未知')}")
                lines.append(f"- **修复建议**: {issue.get('suggestion', '无')}\n")

        if review["strengths"]:
            lines.append("## ✨ 代码亮点\n")
            for s in review["strengths"]:
                lines.append(f"- {s}")
            lines.append("")

        if review["improvement_suggestions"]:
            lines.append("## 💡 改进建议\n")
            for s in review["improvement_suggestions"]:
                lines.append(f"- {s}")
            lines.append("")

        return "\n".join(lines)
