"""
可复用 UI 组件 — 依赖 Streamlit 原生组件，最小化自定义 HTML
"""
import streamlit as st
from ui.styles import AGENT_THEME


def render_hero():
    """页面头部 — 简单的渐变 banner"""
    st.markdown("""
    <div class="hero-banner">
        <h1>🤖 CodeCollab AI <span style="font-size:0.65rem;opacity:0.45;">V2</span></h1>
        <p>多智能体协作编程系统 — 需求分析 → 编码 → 审查 → 测试，全流程自动化</p>
    </div>
    """, unsafe_allow_html=True)


def render_agent_status(current_agent: str = None, completed_agents: set = None):
    """
    5 个 Agent 状态卡片 — 用 st.metric 做，干净
    """
    completed = completed_agents or set()
    agents = ["supervisor", "product_manager", "programmer", "code_reviewer", "tester"]
    cols = st.columns(5)

    for i, agent in enumerate(agents):
        t = AGENT_THEME[agent]

        if agent == current_agent:
            status = "⏳ 执行中"
            delta_color = "off"
        elif agent in completed:
            status = "✅ 已完成"
            delta_color = "normal"
        else:
            status = "○ 待命"
            delta_color = "off"

        with cols[i]:
            # 用原生 metric 作为卡片
            st.metric(
                label=f"{t['icon']}  {t['label']}",
                value=status,
                delta=None,
            )


def render_iteration_history(history: list):
    """迭代时间线"""
    if not history:
        st.info("📋 暂无迭代记录")
        return

    for r in history:
        agent = r.get("agent", "")
        summary = r.get("summary", "")
        ok = r.get("success", True)
        iteration = r.get("iteration", 0)
        timestamp = r.get("timestamp", "")
        details = r.get("details", "")
        stage = r.get("stage", "")

        t = AGENT_THEME.get(stage, {"icon": "⚪"})
        icon = t["icon"]
        si = "✅" if ok else "❌"
        css = "ok" if ok else "bad"

        st.markdown(f"""
        <div class="tl-row {css}">
            <div class="tl-step">#{iteration}</div>
            <div class="tl-body">
                <strong>{icon} {agent}</strong>
                &nbsp;<span style="color:#9ca3af;">{si} {summary}</span>
            </div>
            <div class="tl-time">{timestamp}</div>
        </div>
        """, unsafe_allow_html=True)

        if details:
            with st.expander(f"📋 第{iteration}步详情"):
                st.code(details, language="text")


def render_review_panel(review_type: str, content):
    """人类审查面板"""
    if review_type == "prd":
        st.markdown('<div class="review-banner"><h3>👤 请审查 PRD 文档</h3>'
                     '<p>产品经理已生成需求文档，请确认是否符合预期。</p></div>',
                     unsafe_allow_html=True)
        with st.expander("📄 PRD 文档", expanded=True):
            st.markdown(content)

        col1, col2 = st.columns([3, 1])
        with col1:
            feedback = st.text_area("修改意见（留空即无意见）", key="prd_feedback_input",
                                    label_visibility="collapsed",
                                    placeholder="需要修改的内容...")
        with col2:
            if st.button("✅ 确认通过", key="approve_prd", type="primary", use_container_width=True):
                st.session_state.pending_review = None
                st.session_state.human_feedback = "approved"
                st.rerun()
            if st.button("🔄 退回修改", key="reject_prd", use_container_width=True):
                if feedback:
                    st.session_state.pending_review = None
                    st.session_state.human_feedback = feedback
                    st.rerun()
                else:
                    st.warning("请填写修改意见")

    elif review_type == "code":
        st.markdown('<div class="review-banner"><h3>👤 请审查生成代码</h3>'
                     '<p>程序员已完成编码，请确认代码质量。</p></div>',
                     unsafe_allow_html=True)
        if isinstance(content, dict):
            for fname, fc in content.items():
                with st.expander(f"📄 {fname}", expanded=(fname == "main.py")):
                    lang = "python" if fname.endswith(".py") else "markdown"
                    st.code(fc, language=lang)

        col1, col2 = st.columns([3, 1])
        with col1:
            feedback = st.text_area("修改意见（留空即无意见）", key="code_feedback_input",
                                    label_visibility="collapsed",
                                    placeholder="需要修改的内容...")
        with col2:
            if st.button("✅ 确认通过", key="approve_code", type="primary", use_container_width=True):
                st.session_state.pending_review = None
                st.session_state.human_feedback = "approved"
                st.rerun()
            if st.button("🔄 退回修改", key="reject_code", use_container_width=True):
                if feedback:
                    st.session_state.pending_review = None
                    st.session_state.human_feedback = feedback
                    st.rerun()
                else:
                    st.warning("请填写修改意见")


def render_result_tabs(result: dict):
    """结果展示"""
    t1, t2, t3, t4 = st.tabs(["📁 生成文件", "🔍 代码审查", "🧪 测试结果", "📊 完整历史"])

    with t1:
        st.subheader("📁 生成的文件")
        code_files = result.get("code_files", {})
        if code_files:
            for fname, fc in code_files.items():
                with st.expander(f"📄 {fname}"):
                    st.code(fc, language="python" if fname.endswith(".py") else "markdown")
        else:
            st.warning("未生成代码文件")

        prd = result.get("prd_document", "")
        if prd:
            with st.expander("📄 PRD.md"):
                st.markdown(prd)

        # ZIP 下载
        from config import settings
        import shutil, os
        ws = settings.WORKSPACE_DIR
        if ws.exists():
            zp = ws / "code_output"
            try:
                shutil.make_archive(str(zp), 'zip', str(ws))
                zf = f"{zp}.zip"
                if os.path.exists(zf):
                    with open(zf, "rb") as f:
                        st.download_button("📦 下载全部代码 (ZIP)", f,
                                           file_name="codecollab_output.zip",
                                           mime="application/zip", use_container_width=True)
            except Exception:
                pass

    with t2:
        st.subheader("🔍 代码审查报告")
        rev = result.get("review_result")
        if rev:
            c1, c2 = st.columns(2)
            c1.metric("综合评分", f"{rev.get('overall_score','?')}/10")
            c2.metric("审查结果", "✅ 通过" if rev.get("approved") else "❌ 未通过")

            issues = rev.get("issues", [])
            if issues:
                st.markdown("#### 问题列表")
                sev = {"critical": "🔴", "major": "🟡", "minor": "🟢", "suggestion": "💡"}
                for i, iss in enumerate(issues, 1):
                    e = sev.get(iss.get("severity", ""), "⚪")
                    st.markdown(
                        f"{e} **{iss.get('description','')}**  \n"
                        f"`{iss.get('severity')}` · {iss.get('category')} · {iss.get('location')}  \n"
                        f"→ {iss.get('suggestion','')}"
                    )
            if rev.get("strengths"):
                st.markdown("#### ✨ 亮点")
                for s in rev["strengths"]:
                    st.markdown(f"- {s}")
            if rev.get("improvement_suggestions"):
                st.markdown("#### 💡 建议")
                for s in rev["improvement_suggestions"]:
                    st.markdown(f"- {s}")
            if rev.get("_fallback"):
                st.caption("⚠️ 降级模式")
        else:
            st.info("未执行代码审查")

    with t3:
        st.subheader("🧪 测试结果")
        tr = result.get("test_result")
        if tr:
            if tr.get("success"):
                st.success("✅ 所有测试通过")
            else:
                st.error("❌ 测试未通过")
            out = tr.get("test_output", "")
            if out:
                with st.expander("测试输出", expanded=not tr.get("success", True)):
                    st.code(out, language="text")
            br = tr.get("bug_report")
            if br:
                with st.expander("🐛 Bug 报告", expanded=True):
                    st.markdown(br)
        else:
            st.info("未执行测试")

    with t4:
        st.subheader("📊 完整迭代历史")
        render_iteration_history(result.get("iteration_history", []))
        hist = result.get("iteration_history", [])
        if hist:
            c1, c2, c3 = st.columns(3)
            c1.metric("总步骤", len(hist))
            c2.metric("成功", sum(1 for r in hist if r.get("success")))
            c3.metric("失败", sum(1 for r in hist if not r.get("success")))
