"""
UI 状态管理模块
"""
import streamlit as st


def init_session_state():
    """初始化 session state — 幂等操作"""
    defaults = {
        "workflow_running": False,
        "workflow_result": None,
        "iteration_history": [],
        "stream_log": [],
        "current_agent": None,
        "pending_review": None,
        "prd_content": "",
        "code_content": {},
        "review_result": None,
        "human_feedback": "",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def reset_session():
    """完全重置 session state"""
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    init_session_state()


def update_agent_status(agent: str):
    """更新当前活跃 Agent"""
    st.session_state.current_agent = agent


def add_iteration_record(record: dict):
    """追加迭代记录"""
    history = list(st.session_state.get("iteration_history", []))
    history.append(record)
    st.session_state.iteration_history = history


def add_log_entry(entry: str):
    """追加日志条目"""
    logs = list(st.session_state.get("stream_log", []))
    logs.append(entry)
    st.session_state.stream_log = logs
