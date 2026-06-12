"""
CodeCollab AI V2 — Streamlit Web 界面
支持 HITL 暂停/恢复
"""
import streamlit as st
import os

st.set_page_config(
    page_title="CodeCollab AI",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

from ui.styles import css_inject
from ui.state import init_session_state, reset_session
from ui.components import (
    render_hero,
    render_agent_status,
    render_iteration_history,
    render_review_panel,
    render_result_tabs,
)

init_session_state()
css_inject()


def do_workflow(user_request: str, api_key: str, max_iterations: int,
                auto_approve: bool, resume_state: dict = None) -> dict | None:
    """执行/恢复工作流"""
    os.environ["DEEPSEEK_API_KEY"] = api_key
    from workflow import CodeCollabWorkflowV2

    wf = CodeCollabWorkflowV2()
    bar = st.progress(0, text="🚀 初始化...")

    try:
        result = wf.run(
            user_request=user_request,
            max_iterations=max_iterations,
            auto_approve=auto_approve,
            resume_state=resume_state,
        )

        status = result.get("status", "")
        pmap = {
            "started": 5, "prd_generated": 20, "prd_approved": 30,
            "code_generated": 50, "code_reviewed_pass": 65, "code_reviewed_fail": 55,
            "code_approved": 70, "test_passed": 95, "test_failed": 80,
            "pending_human": 40,
        }
        bar.progress(min(pmap.get(status, 50), 100), text=f"📊 {status}")

        if result.get("status") != "pending_human":
            bar.progress(100, text="🎉 完成！")

        return result

    except Exception as e:
        bar.progress(0, text="❌ 错误")
        st.error(str(e))
        with st.expander("详情"):
            st.exception(e)
        return None


def main():
    render_hero()

    # ---- 侧边栏 ----
    with st.sidebar:
        st.header("⚙️ 配置")
        api_key = st.text_input("DeepSeek API Key", type="password",
                                value=os.getenv("DEEPSEEK_API_KEY", ""))
        max_iterations = st.slider("最大迭代次数", 1, 10, 5)
        auto_approve = st.checkbox("🤖 自动审批", False,
                                   help="跳过人类审查，全程自动")
        st.markdown("---")
        st.markdown("### 🏗️ 系统特性")
        st.markdown("""
        - 🎯 项目经理协调调度
        - 🔍 代码审查质量把关
        - 👤 人类确认关键节点
        - 📊 迭代历史可视化
        """)
        st.markdown("---")
        if st.button("🔄 重置会话", use_container_width=True):
            reset_session()
            st.rerun()

    # ---- 输入区 ----
    st.subheader("📝 输入需求")
    user_request = st.text_area(
        "需求", placeholder="例如：写一个待办事项管理程序...",
        height=100, label_visibility="collapsed",
    )
    c1, c2, c3 = st.columns([1, 1, 3])
    with c1:
        start_btn = st.button("🚀 开始开发", type="primary", use_container_width=True)
    with c2:
        if st.button("🧹 清空", use_container_width=True):
            reset_session()
            st.rerun()

    # ---- Agent 状态 ----
    st.markdown("---")
    st.subheader("👥 智能体状态")

    # stage → agent key 映射
    _STAGE_AGENT_MAP = {
        "prd_generated": "product_manager",
        "prd_approved": "product_manager",
        "code_generated": "programmer",
        "code_approved": "programmer",
        "code_reviewed_pass": "code_reviewer",
        "code_reviewed_fail": "code_reviewer",
        "test_passed": "tester",
        "test_failed": "tester",
    }
    completed = set()
    if st.session_state.iteration_history:
        for r in st.session_state.iteration_history:
            stage = r.get("stage", "")
            agent_key = _STAGE_AGENT_MAP.get(stage, "")
            if agent_key:
                completed.add(agent_key)
    render_agent_status(
        current_agent=st.session_state.current_agent,
        completed_agents=completed,
    )

    # ========================================
    # 核心逻辑：处理 "暂停等待人类审查" 状态
    # ========================================
    last_result = st.session_state.get("workflow_result") or {}

    # 检测：上一次结果是 pending + 现在有反馈 → 恢复执行
    if (last_result.get("status") == "pending_human"
            and st.session_state.get("human_feedback")):
        feedback = st.session_state.human_feedback
        resume_state = dict(last_result)
        resume_state["human_feedback"] = feedback
        st.session_state.human_feedback = ""  # 清掉

        with st.spinner("▶️ 恢复执行中..."):
            result = do_workflow("", api_key, max_iterations, auto_approve,
                                 resume_state=resume_state)
        if result:
            _apply_result(result)
            st.rerun()
        return

    # 检测：上一次结果是 pending → 展示审查面板
    if last_result.get("status") == "pending_human":
        pending_type = last_result.get("pending_review", "prd")
        st.markdown("---")
        render_review_panel(
            pending_type,
            last_result.get("prd_document", "") if pending_type == "prd"
            else last_result.get("code_files", {}),
        )
        return  # 停在这里，等用户操作

    # ---- 迭代历史 ----
    st.markdown("---")
    with st.expander("📊 迭代历史", expanded=bool(st.session_state.iteration_history)):
        render_iteration_history(st.session_state.iteration_history)

    # ========================================
    # 首次启动
    # ========================================
    if start_btn and user_request and api_key:
        with st.spinner("🚀 运行中..."):
            result = do_workflow(user_request, api_key, max_iterations, auto_approve)
        if result:
            _apply_result(result)
            if result.get("status") == "pending_human":
                st.rerun()  # 刷新展示审查面板
            else:
                st.success("✅ 开发完成！")
                st.markdown("---")
                render_result_tabs(result)

    elif start_btn and not api_key:
        st.warning("⚠️ 请先输入 API Key")
    elif start_btn and not user_request:
        st.warning("⚠️ 请输入需求描述")


def _apply_result(result: dict):
    """将 workflow 结果写回 session_state"""
    st.session_state.workflow_result = result
    st.session_state.iteration_history = result.get("iteration_history", [])
    st.session_state.prd_content = result.get("prd_document", "")
    st.session_state.code_content = result.get("code_files", {})
    st.session_state.review_result = result.get("review_result")
    st.session_state.current_agent = result.get("current_agent", "")


if __name__ == "__main__":
    main()
