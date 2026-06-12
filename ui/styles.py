"""
UI 配置 — 纯 Streamlit 原生，几乎零 CSS
"""
import streamlit as st

AGENT_THEME = {
    "supervisor":       {"color": "#a78bfa", "icon": "🎯", "label": "项目经理"},
    "product_manager":  {"color": "#60a5fa", "icon": "📋", "label": "产品经理"},
    "programmer":       {"color": "#34d399", "icon": "💻", "label": "程序员"},
    "code_reviewer":    {"color": "#fbbf24", "icon": "🔍", "label": "代码审查"},
    "tester":           {"color": "#f472b6", "icon": "🧪", "label": "测试员"},
}


def get_agent_color(key: str) -> str:
    return AGENT_THEME.get(key, {}).get("color", "#9ca3af")


def css_inject():
    """只加必要的微调，不覆盖 Streamlit 原生样式"""
    st.markdown("""
    <style>
    /* 头部渐变 */
    .hero-banner {
        background: linear-gradient(135deg, #1e1b4b 0%, #312e81 50%, #0f172a 100%);
        border: 1px solid #312e81;
        border-radius: 16px;
        padding: 28px 28px 24px 28px;
        margin-bottom: 20px;
    }
    .hero-banner h1 { margin: 0 0 6px 0; font-size: 1.7rem; }
    .hero-banner p  { margin: 0; color: #a5b4fc; font-size: 0.9rem; }

    /* 审查面板 */
    .review-banner {
        border: 2px dashed #f59e0b;
        border-radius: 12px;
        padding: 20px 24px;
        margin: 16px 0;
    }

    /* 迭代项 */
    .tl-row {
        display: flex; align-items: flex-start; gap: 14px;
        padding: 10px 16px; margin-bottom: 4px;
        border-left: 3px solid #374151;
        border-radius: 0 6px 6px 0;
    }
    .tl-row.ok  { border-left-color: #22c55e; }
    .tl-row.bad { border-left-color: #ef4444; }
    .tl-step { font-weight: 700; min-width: 48px; font-size: 0.82rem; color: #9ca3af; }
    .tl-body { flex: 1; font-size: 0.84rem; }
    .tl-time { font-size: 0.72rem; color: #6b7280; white-space: nowrap; }

    /* 按钮微调 */
    .stButton > button { border-radius: 8px !important; font-weight: 500 !important; }
    </style>
    """, unsafe_allow_html=True)
