"""
多智能体协作工作流 V2
- Supervisor中心化编排
- Human-in-the-loop 支持（暂停-恢复机制）
- 迭代历史记录与可视化
- 日志系统支持
"""
from typing import TypedDict, Annotated, Sequence, Optional
import operator
from datetime import datetime

from langgraph.graph import StateGraph, END
from langchain_core.messages import BaseMessage, HumanMessage

from agents import (
    ProductManagerAgent, ProgrammerAgent, TesterAgent,
    CodeReviewerAgent, SupervisorAgent,
)
from config import settings
from utils import file_manager
from logger import get_logger


class IterationRecord(TypedDict):
    iteration: int
    stage: str
    agent: str
    summary: str
    success: bool
    details: str
    timestamp: str


class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], operator.add]
    user_request: str
    prd_document: str
    prd_approved: bool
    code_files: dict
    code_approved: bool
    review_result: dict
    test_result: dict
    iteration_count: int
    max_iterations: int
    status: str
    iteration_history: list
    supervisor_decision: dict
    human_feedback: str
    auto_approve: bool
    current_agent: str
    error_message: str
    pending_review: str  # "prd" | "code" | ""


class CodeCollabWorkflowV2:
    """多智能体协作工作流 V2 - Supervisor编排 + HITL 暂停/恢复"""

    def __init__(self):
        self.logger = get_logger()
        self.pm_agent = ProductManagerAgent()
        self.programmer_agent = ProgrammerAgent()
        self.tester_agent = TesterAgent()
        self.reviewer_agent = CodeReviewerAgent()
        self.supervisor_agent = SupervisorAgent()
        self.workflow = self._build_graph()

    def _build_graph(self) -> StateGraph:
        workflow = StateGraph(AgentState)
        workflow.add_node("supervisor", self._supervisor_node)
        workflow.add_node("product_manager", self._product_manager_node)
        workflow.add_node("programmer", self._programmer_node)
        workflow.add_node("code_reviewer", self._code_reviewer_node)
        workflow.add_node("tester", self._tester_node)
        workflow.add_node("human_review", self._human_review_node)
        workflow.set_entry_point("supervisor")

        workflow.add_conditional_edges(
            "supervisor", self._route_from_supervisor,
            {
                "product_manager": "product_manager",
                "programmer": "programmer",
                "code_reviewer": "code_reviewer",
                "tester": "tester",
                "human_review": "human_review",
                "end": END,
            }
        )

        workflow.add_edge("product_manager", "supervisor")
        workflow.add_edge("programmer", "supervisor")
        workflow.add_edge("code_reviewer", "supervisor")
        workflow.add_edge("tester", "supervisor")
        workflow.add_edge("human_review", "supervisor")

        return workflow.compile()

    def _add_iteration_record(self, state: AgentState, agent: str, stage: str,
                              summary: str, success: bool, details: str = "") -> list:
        history = list(state.get("iteration_history", []))
        history.append(IterationRecord(
            iteration=len(history) + 1,
            stage=stage, agent=agent, summary=summary,
            success=success,
            details=details[:500] if details else "",
            timestamp=datetime.now().strftime("%H:%M:%S"),
        ))
        return history

    # ========== 节点 ==========

    def _supervisor_node(self, state: AgentState) -> dict:
        current_stage = state["status"]
        iteration_count = state["iteration_count"]
        max_iterations = state["max_iterations"]

        # pending_human 状态 → 直接结束当前 invoke，等外部注入反馈后再恢复
        if current_stage == "pending_human":
            self.logger.info("Supervisor: 暂停中，等待人类输入后恢复...")
            return {
                "supervisor_decision": {
                    "next_agent": "end",
                    "reason": "等待人类输入",
                    "need_human_review": False,
                    "human_review_type": "none",
                    "message": "⏸️ 等待人类审查...",
                },
                "current_agent": "end",
            }

        agent_outputs = {}
        if state.get("prd_document"):
            agent_outputs["产品经理"] = f"PRD已生成（{len(state['prd_document'])}字）"
        if state.get("code_files"):
            agent_outputs["程序员"] = f"代码已生成（{len(state['code_files'])}个文件）"
        if state.get("review_result"):
            review = state["review_result"]
            s = "通过" if review.get("approved") else "未通过"
            agent_outputs["代码审查"] = f"审查{s}（评分: {review.get('overall_score', 'N/A')}）"
        if state.get("test_result"):
            test = state["test_result"]
            s = "通过" if test.get("success") else "未通过"
            agent_outputs["测试员"] = f"测试{s}"

        is_auto = state.get("auto_approve", False)

        # ── 规则强制：关键节点必须人类审查，不依赖 LLM 决策 ──
        if current_stage == "prd_generated" and not is_auto:
            self.logger.info("Supervisor: PRD已生成 → 强制人类审查")
            return {
                "supervisor_decision": {
                    "next_agent": "human_review",
                    "reason": "PRD已生成，需要人类确认",
                    "need_human_review": True,
                    "human_review_type": "prd",
                    "message": "📋 PRD生成完成，请确认",
                },
                "current_agent": "human_review",
            }

        if current_stage == "code_generated" and not is_auto:
            self.logger.info("Supervisor: 代码已生成 → 强制人类审查")
            return {
                "supervisor_decision": {
                    "next_agent": "human_review",
                    "reason": "代码已生成，需要人类确认",
                    "need_human_review": True,
                    "human_review_type": "code",
                    "message": "💻 代码生成完成，请确认",
                },
                "current_agent": "human_review",
        }

        if not agent_outputs:
            self.logger.info("Supervisor: 启动 → 产品经理")
            return {
                "supervisor_decision": {
                    "next_agent": "product_manager",
                    "reason": "项目启动", "need_human_review": False,
                    "human_review_type": "none",
                    "message": "🚀 项目启动，产品经理开始分析需求...",
                },
                "current_agent": "product_manager",
            }

        # 其他阶段 → 调用 LLM 决策
        decision = self.supervisor_agent.decide(
            current_stage=current_stage,
            iteration_count=iteration_count,
            max_iterations=max_iterations,
            agent_outputs=agent_outputs,
        )

        # auto 模式下强制跳过所有人类审查
        if is_auto:
            decision["need_human_review"] = False
            decision["human_review_type"] = "none"

        self.logger.info(
            f"Supervisor: → {decision.get('next_agent','end')} | {decision.get('reason','')}"
        )
        return {
            "supervisor_decision": decision,
            "current_agent": decision.get("next_agent", "end"),
        }

    def _route_from_supervisor(self, state: AgentState) -> str:
        decision = state.get("supervisor_decision", {})
        next_agent = decision.get("next_agent", "end")

        # 需要人类审查
        if decision.get("need_human_review") and decision.get("human_review_type") != "none":
            review_type = decision.get("human_review_type", "none")
            if review_type == "prd" and state.get("prd_document"):
                return "human_review"
            elif review_type == "code" and state.get("code_files"):
                return "human_review"
            elif next_agent != "end":
                return next_agent

        return next_agent

    def _product_manager_node(self, state: AgentState) -> dict:
        self.logger.info("产品经理: 生成 PRD...")
        prd = self.pm_agent.generate_prd(state["user_request"])
        file_manager.write_file("PRD.md", prd)
        self.logger.info("产品经理: 完成")

        is_auto = state.get("auto_approve", False)
        new_status = "prd_approved" if is_auto else "prd_generated"

        return {
            "prd_document": prd,
            "prd_approved": is_auto,
            "status": new_status,
            "iteration_history": self._add_iteration_record(
                state, "产品经理", "prd_generated",
                f"PRD已生成（{len(prd)}字）", True,
            ),
        }

    def _programmer_node(self, state: AgentState) -> dict:
        is_fix = state.get("test_result") and not state["test_result"].get("success")
        is_review_fix = state.get("review_result") and not state["review_result"].get("approved")

        if is_fix:
            self.logger.info("程序员: 根据测试反馈修复...")
        elif is_review_fix:
            self.logger.info("程序员: 根据审查反馈修改...")
        else:
            self.logger.info("程序员: 编写代码...")

        test_feedback = ""
        if is_fix and state.get("test_result"):
            test_feedback = state["test_result"].get("bug_report") or state["test_result"].get("test_output", "")
        review_feedback = ""
        if is_review_fix and state.get("review_result"):
            issues = state["review_result"].get("issues", [])
            review_feedback = "\n".join(
                f"- [{i.get('severity')}] {i.get('description')} → {i.get('suggestion')}"
                for i in issues
            )
        combined = ""
        if test_feedback:
            combined += f"## 测试反馈\n{test_feedback}\n\n"
        if review_feedback:
            combined += f"## 代码审查反馈\n{review_feedback}\n\n"

        existing_code = ""
        if state.get("code_files"):
            existing_code = "\n".join(f"- {f}" for f in state["code_files"])

        code_files = self.programmer_agent.generate_code(
            state["prd_document"], existing_code, combined,
        )
        self.logger.info(f"程序员: 完成（{len(code_files)} 文件）")

        return {
            "code_files": code_files,
            "code_approved": False,
            "iteration_count": state["iteration_count"] + 1,
            "status": "code_generated",
            "iteration_history": self._add_iteration_record(
                state, "程序员", "code_generated",
                f"代码已生成（{len(code_files)}文件）", True,
                f"修复: {'有' if combined else '无'}",
            ),
        }

    def _code_reviewer_node(self, state: AgentState) -> dict:
        self.logger.info("代码审查员: 审查中...")
        all_code = "\n\n".join(
            f"# === {f} ===\n{c}" for f, c in state["code_files"].items()
        )
        review = self.reviewer_agent.review_code(state["prd_document"], all_code)
        approved = review.get("approved", False)

        if approved:
            self.logger.info(f"代码审查: 通过（{review.get('overall_score')}/10）")
        else:
            crit = sum(1 for i in review.get("issues", []) if i.get("severity") == "critical")
            maj = sum(1 for i in review.get("issues", []) if i.get("severity") == "major")
            self.logger.warning(f"代码审查: 未通过（critical:{crit} major:{maj}）")

        report = self.reviewer_agent.format_review_report(review)
        file_manager.write_file("CODE_REVIEW.md", report)

        return {
            "review_result": review,
            "status": "code_reviewed_pass" if approved else "code_reviewed_fail",
            "iteration_history": self._add_iteration_record(
                state, "代码审查员",
                "code_reviewed_pass" if approved else "code_reviewed_fail",
                f"审查{'通过' if approved else '未通过'}（{review.get('overall_score')}/10）",
                approved,
                f"发现 {len(review.get('issues',[]))} 个问题",
            ),
        }

    def _tester_node(self, state: AgentState) -> dict:
        self.logger.info("测试员: 执行测试...")
        all_code = "\n\n".join(
            f"# === {f} ===\n{c}" for f, c in state["code_files"].items()
        )
        test_result = self.tester_agent.generate_and_run_tests(
            state["prd_document"], all_code,
        )

        if test_result["success"]:
            self.logger.info("测试员: 全部通过！")
        else:
            self.logger.warning("测试员: 发现 Bug")

        return {
            "test_result": test_result,
            "status": "test_passed" if test_result["success"] else "test_failed",
            "iteration_history": self._add_iteration_record(
                state, "测试员",
                "test_passed" if test_result["success"] else "test_failed",
                "测试通过" if test_result["success"] else "测试未通过",
                test_result["success"],
                test_result.get("test_output", "")[:200],
            ),
        }

    def _human_review_node(self, state: AgentState) -> dict:
        """
        人类审查节点:
        - "approved" → 通过，继续流程
        - 有反馈文本 → 退回修改
        - 无反馈 + auto_approve → 自动通过
        - 无反馈 + 非 auto → 暂停！等用户操作
        """
        decision = state.get("supervisor_decision", {})
        review_type = decision.get("human_review_type", "none")
        feedback = state.get("human_feedback", "")
        is_auto = state.get("auto_approve", False)

        # --- 已有反馈：处理 ---
        if feedback == "approved":
            self.logger.info(f"人类审查: 已批准（{review_type}）")
            if review_type == "prd":
                return {"prd_approved": True, "status": "prd_approved", "human_feedback": "", "pending_review": ""}
            elif review_type == "code":
                return {"code_approved": True, "status": "code_approved", "human_feedback": "", "pending_review": ""}

        elif feedback and feedback != "approved":
            self.logger.info(f"人类审查: 退回修改（{review_type}: {feedback[:80]}）")
            if review_type == "prd":
                return {"prd_approved": False, "status": "prd_needs_revision", "human_feedback": "", "pending_review": ""}
            elif review_type == "code":
                return {"code_approved": False, "status": "code_needs_revision", "human_feedback": "", "pending_review": ""}

        # --- 无反馈：自动模式 → 直接通过 ---
        if is_auto:
            self.logger.info(f"人类审查: 自动模式，跳过（{review_type}）")
            if review_type == "prd":
                return {"prd_approved": True, "status": "prd_approved", "human_feedback": "", "pending_review": ""}
            elif review_type == "code":
                return {"code_approved": True, "status": "code_approved", "human_feedback": "", "pending_review": ""}

        # --- 无反馈 + 手动模式 → 暂停！---
        self.logger.info(f"人类审查: ⏸️ 暂停，等待用户输入（{review_type}）")
        return {
            "human_feedback": "",
            "status": "pending_human",
            "pending_review": review_type,  # "prd" or "code"
        }

    # ========== 运行入口 ==========

    def run(self, user_request: str = "", max_iterations: int = None,
            auto_approve: bool = False, resume_state: dict = None) -> dict:
        """
        运行 / 恢复工作流

        Args:
            user_request: 用户需求（首次运行）
            max_iterations: 最大迭代次数
            auto_approve: 自动跳过审查
            resume_state: 暂停状态的恢复（包含 human_feedback）

        Returns:
            当前状态（可能包含 pending_review 表示暂停中）
        """
        if resume_state:
            # 恢复模式：从前一个状态继续
            resume_state["human_feedback"] = resume_state.get("human_feedback", "")
            resume_state["pending_review"] = ""
            resume_state["status"] = "resuming"
            initial_state = resume_state
            self.logger.info(f"▶️ 恢复工作流（反馈: {resume_state.get('human_feedback','')[:50]}）")
        else:
            initial_state = {
                "user_request": user_request,
                "messages": [HumanMessage(content=user_request)],
                "prd_document": "",
                "prd_approved": False,
                "code_files": {},
                "code_approved": False,
                "review_result": {},
                "test_result": {},
                "iteration_count": 0,
                "max_iterations": max_iterations or settings.MAX_ITERATIONS,
                "status": "started",
                "iteration_history": [],
                "supervisor_decision": {},
                "human_feedback": "",
                "auto_approve": auto_approve,
                "current_agent": "supervisor",
                "error_message": "",
                "pending_review": "",
            }
            self.logger.info("=" * 50)
            self.logger.info(f"🚀 开始（需求: {user_request[:50]}...）")
            self.logger.info(f"最大迭代: {initial_state['max_iterations']} | 自动: {auto_approve}")
            self.logger.info("=" * 50)

        result = self.workflow.invoke(initial_state)

        # 检测是否暂停
        if result.get("status") == "pending_human":
            self.logger.info(f"⏸️ 工作流暂停，等待人类审查: {result.get('pending_review')}")
        else:
            self.logger.info("=" * 50)
            self.logger.info(f"🎉 完成！文件: {list(result.get('code_files',{}).keys())}")
            self.logger.info("=" * 50)

        return result

    def get_iteration_summary(self, state: AgentState) -> str:
        history = state.get("iteration_history", [])
        if not history:
            return "暂无迭代记录"
        lines = ["# 📊 迭代历史\n"]
        for r in history:
            emoji = "✅" if r["success"] else "❌"
            lines.append(
                f"- **第{r['iteration']}步** [{r['timestamp']}] "
                f"{emoji} {r['agent']}: {r['summary']}"
            )
            if r.get("details"):
                lines.append(f"  - 详情: {r['details']}")
        return "\n".join(lines)


def main():
    import sys

    if len(sys.argv) < 2:
        print("使用方法: python workflow.py \"需求描述\" [--auto]")
        print("  --auto  自动跳过人类审查")
        return

    user_request = sys.argv[1]
    auto_approve = "--auto" in sys.argv
    workflow = CodeCollabWorkflowV2()

    result = workflow.run(user_request, auto_approve=auto_approve)

    # 检查是否暂停
    if result.get("status") == "pending_human":
        print(f"\n⏸️ 工作流暂停，需要人类审查: {result.get('pending_review')}")
        print("请通过 Streamlit 界面输入反馈后恢复。")
    else:
        print("\n" + workflow.get_iteration_summary(result))


if __name__ == "__main__":
    main()
