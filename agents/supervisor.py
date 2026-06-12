"""
Supervisor Agent（项目经理/监督者）
负责协调各Agent的执行顺序，决策路由 + 规则兜底
"""
import json

from agents.base import BaseAgent


SUPERVISOR_PROMPT = """
你是一个软件项目的项目经理（Supervisor），负责协调产品经理、程序员、代码审查员和测试员的工作。

## 当前项目状态：
- 当前阶段：{current_stage}
- 迭代次数：{iteration_count}/{max_iterations}

## 各角色产出摘要：
{agent_outputs}

## 你的任务：
根据当前项目状态，判断下一步应该做什么。你需要输出一个JSON决策：

```json
{{
    "next_agent": "product_manager|programmer|code_reviewer|tester|end",
    "reason": "决策理由",
    "need_human_review": true/false,
    "human_review_type": "prd|code|none",
    "message": "给用户的状态更新消息"
}}
```

## 决策规则：
1. 刚开始（started）→ 产品经理生成PRD
2. PRD生成后 → 程序员写代码（需人类确认PRD）
3. 代码生成后 → 代码审查员review（需人类确认代码）
4. 代码审查通过后 → 测试员测试
5. 代码审查不通过 → 程序员修改
6. 测试通过 → 结束
7. 测试不通过且未达最大迭代 → 程序员修复
8. 测试不通过且已达最大迭代 → 结束（附带警告）
9. 如果迭代超过3次仍失败，建议人类介入

请只输出JSON，不要输出其他内容。
"""


class SupervisorAgent(BaseAgent):
    """项目经理/监督者Agent"""

    system_prompt = "你是一个软件项目的项目经理，负责协调多个AI智能体的工作。只输出JSON格式。"
    human_prompt = SUPERVISOR_PROMPT
    temperature = 0.1

    def decide(
        self,
        current_stage: str,
        iteration_count: int,
        max_iterations: int,
        agent_outputs: dict = None,
    ) -> dict:
        """
        根据当前状态做决策

        Args:
            current_stage: 当前阶段
            iteration_count: 当前迭代次数
            max_iterations: 最大迭代次数
            agent_outputs: 各Agent的产出摘要

        Returns:
            决策字典
        """
        outputs_str = ""
        if agent_outputs:
            for agent_name, output in agent_outputs.items():
                outputs_str += f"- {agent_name}: {output}\n"
        else:
            outputs_str = "暂无产出"

        result = self.invoke({
            "current_stage": current_stage,
            "iteration_count": iteration_count,
            "max_iterations": max_iterations,
            "agent_outputs": outputs_str,
        })

        # 提取并解析 JSON
        json_str = self.extract_json(result)

        try:
            if json_str:
                decision = json.loads(json_str)
                self.logger.debug(f"Supervisor LLM 决策: {decision.get('next_agent')}")
            else:
                raise ValueError("未能从 LLM 输出中提取 JSON")
        except (json.JSONDecodeError, ValueError) as e:
            self.logger.warning(
                f"Supervisor JSON 解析失败，使用规则兜底。错误: {e}\n"
                f"原始输出前200字: {result[:200]}"
            )
            decision = self._fallback_decision(
                current_stage, iteration_count, max_iterations, agent_outputs
            )
            decision["_fallback"] = True

        return decision

    def _fallback_decision(
        self,
        current_stage: str,
        iteration_count: int,
        max_iterations: int,
        agent_outputs: dict = None,
    ) -> dict:
        """规则兜底决策（LLM解析失败时使用）"""
        self.logger.info(f"使用规则兜底，当前阶段: {current_stage}")

        stage_map = {
            "started": {
                "next_agent": "product_manager",
                "reason": "项目启动，产品经理先分析需求生成PRD",
                "need_human_review": False,
                "human_review_type": "none",
                "message": "🚀 项目启动，产品经理开始分析需求...",
            },
            "prd_needs_revision": {
                "next_agent": "product_manager",
                "reason": "PRD需要修改，产品经理重新生成",
                "need_human_review": False,
                "human_review_type": "none",
                "message": "🔄 根据反馈修改PRD...",
            },
            "prd_approved": {
                "next_agent": "programmer",
                "reason": "PRD已确认，开始编写代码",
                "need_human_review": False,
                "human_review_type": "none",
                "message": "💻 PRD已确认，程序员开始编码",
            },
            "prd_generated": {
                "next_agent": "programmer",
                "reason": "PRD已生成，开始编写代码",
                "need_human_review": True,
                "human_review_type": "prd",
                "message": "📋 PRD生成完成，请确认后开始编码",
            },
            "code_approved": {
                "next_agent": "code_reviewer",
                "reason": "代码已确认，开始审查",
                "need_human_review": False,
                "human_review_type": "none",
                "message": "🔍 代码已确认，审查员开始审查",
            },
            "code_needs_revision": {
                "next_agent": "programmer",
                "reason": "代码需要修改，返回程序员",
                "need_human_review": False,
                "human_review_type": "none",
                "message": "🔧 根据反馈修改代码...",
            },
            "code_generated": {
                "next_agent": "code_reviewer",
                "reason": "代码已生成，需要进行代码审查",
                "need_human_review": True,
                "human_review_type": "code",
                "message": "💻 代码编写完成，请确认后进行审查",
            },
            "code_reviewed_pass": {
                "next_agent": "tester",
                "reason": "代码审查通过，开始测试",
                "need_human_review": False,
                "human_review_type": "none",
                "message": "✅ 代码审查通过，开始测试",
            },
            "code_reviewed_fail": {
                "next_agent": "programmer",
                "reason": "代码审查未通过，需要修复",
                "need_human_review": False,
                "human_review_type": "none",
                "message": "⚠️ 代码审查发现问题，返回程序员修复",
            },
            "test_passed": {
                "next_agent": "end",
                "reason": "测试通过，项目完成",
                "need_human_review": False,
                "human_review_type": "none",
                "message": "🎉 测试通过，项目完成！",
            },
        }

        # 测试失败的特殊处理
        if current_stage == "test_failed":
            if iteration_count >= max_iterations:
                return {
                    "next_agent": "end",
                    "reason": f"已达最大迭代次数({max_iterations})，终止流程",
                    "need_human_review": True,
                    "human_review_type": "code",
                    "message": f"⚠️ 已迭代{iteration_count}次仍未通过测试，建议人工介入",
                }
            elif iteration_count >= 3:
                return {
                    "next_agent": "programmer",
                    "reason": "多次测试失败，继续修复",
                    "need_human_review": True,
                    "human_review_type": "code",
                    "message": "⚠️ 多次测试未通过，建议人工检查代码",
                }
            else:
                return {
                    "next_agent": "programmer",
                    "reason": "测试未通过，返回程序员修复",
                    "need_human_review": False,
                    "human_review_type": "none",
                    "message": "❌ 测试未通过，自动修复中...",
                }

        decision = stage_map.get(
            current_stage,
            {
                "next_agent": "end",
                "reason": "未知状态，终止流程",
                "need_human_review": True,
                "human_review_type": "code",
                "message": "⚠️ 未知状态，请人工检查",
            },
        )

        return decision
