"""
main.py - NL2SQL Streamlit Application with Role-Based Access Control
"""
import sys, os
sys.path.insert(0, "/app")

import uuid
import logging
import streamlit as st
import pandas as pd

from database     import initialize_database, get_schema
from llm_service  import generate_sql, generate_answer, suggest_chart, check_ollama_health
from sql_executor import execute_query
from chart_service import make_chart
from email_service import send_report
from scheduler    import add_job, remove_job, list_jobs, pause_job, resume_job
from auth         import (
    ROLES, get_role_schema, mask_rows,
    can, get_row_limit, get_allowed_tables,
    validate_query_tables, list_users,
    create_user, toggle_user,
    initialize_users,
)
from login_page import render_login

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ── Page Config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="NL2SQL — AI Query Assistant",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

GLOBAL_CSS = """
<style>
  @import url('https://fonts.googleapis.com/css2?family=Syne:wght@400;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap');

  html, body, [class*="css"] { font-family: 'Syne', sans-serif !important; }
  .stApp  { background: #050913; color: #e2e8f0; }
  #MainMenu, footer, header { visibility: hidden; }

  [data-testid="stSidebar"] {
    background: linear-gradient(180deg,#0a0e1a 0%,#0d1424 100%);
    border-right: 1px solid #1e293b;
  }

  .nl-card {
    background: #0d1220; border: 1px solid #1e293b;
    border-radius: 14px; padding: 18px 22px; margin-bottom: 14px;
  }
  .nl-card-accent  { border-left: 4px solid #6366f1; }
  .nl-card-success { border-left: 4px solid #10b981; }
  .nl-card-warn    { border-left: 4px solid #f59e0b; }
  .nl-card-denied  { border-left: 4px solid #ef4444; background: #130a0a; }

  .hero-title {
    font-size: 2rem; font-weight: 800;
    background: linear-gradient(135deg,#6366f1 0%,#8b5cf6 50%,#38bdf8 100%);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    margin: 0; line-height: 1.2;
  }
  .hero-sub { color: #475569; font-size: .9rem; margin-top: 4px; }

  .sql-block {
    background: #040810; border: 1px solid #1e40af; border-radius: 10px;
    padding: 14px; font-family: 'JetBrains Mono',monospace;
    font-size: .8rem; color: #60a5fa; white-space: pre-wrap; line-height: 1.6;
  }

  .role-badge {
    display: inline-flex; align-items: center; gap: 6px;
    border-radius: 99px; padding: 4px 12px;
    font-size: .75rem; font-weight: 700;
    letter-spacing: .03em; border: 1px solid currentColor;
  }

  .perm-chip {
    display: inline-block; border-radius: 6px;
    padding: 2px 9px; font-size: .7rem; font-weight: 600;
    margin: 2px; letter-spacing: .03em;
  }
  .chip-on  { background: #052e16; color: #4ade80; border: 1px solid #166534; }
  .chip-off { background: #1c0a0a; color: #f87171; border: 1px solid #7f1d1d; }

  .tbl-tag {
    display: inline-block; border-radius: 6px;
    padding: 3px 10px; margin: 3px;
    font-size: .72rem; font-weight: 600; letter-spacing: .04em;
    background: #1e3a5f; color: #93c5fd; border: 1px solid #1d4ed8;
  }
  .tbl-tag-denied {
    background: #1c0f0f; color: #fca5a5; border: 1px solid #7f1d1d;
  }

  .status-dot { display:inline-block; width:8px; height:8px;
                border-radius:50%; margin-right:5px; }
  .dot-green  { background:#10b981; box-shadow:0 0 6px #10b981; }
  .dot-red    { background:#ef4444; box-shadow:0 0 6px #ef4444; }

  .answer-text { font-size: 1rem; line-height: 1.7; color: #cbd5e1; }

  .stButton > button {
    background: linear-gradient(135deg,#4f46e5,#7c3aed) !important;
    color: white !important; border: none !important;
    border-radius: 8px !important; font-weight: 700 !important;
    transition: opacity .2s !important;
  }
  .stButton > button:hover { opacity: .85 !important; }

  .stTextArea textarea, .stTextInput input {
    background: #0f172a !important; color: #e2e8f0 !important;
    border: 1px solid #334155 !important; border-radius: 8px !important;
  }

  .stTabs [data-baseweb="tab-list"] { background: #0d1220; border-radius: 10px; gap: 2px; }
  .stTabs [data-baseweb="tab"] { color: #64748b !important; font-weight: 600 !important; }
  .stTabs [aria-selected="true"] { background: #1e293b !important; color: #6366f1 !important; }

  hr { border-color: #1e293b !important; }
  .stSpinner > div { border-top-color: #6366f1 !important; }
</style>
"""
st.markdown(GLOBAL_CSS, unsafe_allow_html=True)

# ── Session State Init ────────────────────────────────────────────────────────
for key, default in {
    "auth_user":          None,
    "auth_role":          None,
    "auth_name":          None,
    "auth_username":      None,
    "query_result":       None,
    "current_sql":        "",
    "current_question":   "",
    "current_answer":     "",
    "chart_suggestion":   None,
    "history":            [],
    "full_schema":        None,
}.items():
    if key not in st.session_state:
        st.session_state[key] = default


@st.cache_resource
def setup_db():
    initialize_database()
    initialize_users()
    return get_schema()

if st.session_state.full_schema is None:
    with st.spinner("Initialising database..."):
        st.session_state.full_schema = setup_db()

# ── Auth Gate ─────────────────────────────────────────────────────────────────
if not st.session_state.auth_user:
    render_login()
    st.stop()

ROLE_KEY  = st.session_state.auth_role
ROLE_CFG  = ROLES[ROLE_KEY]
USER_NAME = st.session_state.auth_name
IS_ADMIN  = (ROLE_KEY == "analytics_admin")
ALL_TABLES = ["customers","orders","order_items","products","categories","regions"]
ALLOWED_TABLES = get_allowed_tables(ROLE_KEY)

role_schema = get_role_schema(ROLE_KEY, st.session_state.full_schema)

SAMPLE_QUESTIONS = {
    "analytics_admin": [
        "Top 5 products by total revenue this year?",
        "Monthly revenue trend for the last 6 months?",
        "Revenue breakdown by region and category?",
        "Which customers have the highest lifetime value?",
        "Show cancelled orders count by month",
    ],
    "digital_marketing": [
        "Which product categories are most popular by order count?",
        "Show customer count by city",
        "What is the average order value by customer tier?",
        "Top 10 best-selling products this quarter?",
        "How many new customers joined each month?",
    ],
    "leadership": [
        "What is the total revenue this year?",
        "Revenue by region — which region performs best?",
        "What is the overall order fulfilment rate?",
        "Which product category drives the most revenue?",
        "Show monthly revenue trend",
    ],
    "revops": [
        "What is the revenue pipeline by order status?",
        "Average revenue per order by region?",
        "Which regions have the highest cancellation rates?",
        "Monthly order volume trend?",
        "Top customers by total spend this year?",
    ],
    "growth_marketing": [
        "How many customers joined each month this year?",
        "Which customer tier has highest average order value?",
        "Top growing product categories by order count?",
        "Customer count by city?",
        "Which products are bought most by Gold tier customers?",
    ],
}

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(
        f'<div style="padding:14px 0 6px;">'
        f'<div style="font-size:1.25rem;font-weight:800;color:#e2e8f0">'
        f'{ROLE_CFG["icon"]} {USER_NAME}</div>'
        f'<span class="role-badge" style="color:{ROLE_CFG["color"]};'
        f'border-color:{ROLE_CFG["color"]};background:{ROLE_CFG["badge_bg"]};margin-top:6px;">'
        f'{ROLE_CFG["label"]}</span></div>',
        unsafe_allow_html=True,
    )

    perms_html = "".join([
        f'<span class="perm-chip {"chip-on" if v else "chip-off"}">'
        f'{"✓" if v else "✗"} {k}</span>'
        for k, v in {
            "Schedule": can(ROLE_KEY,"can_schedule"),
            "Email":    can(ROLE_KEY,"can_email"),
            "View SQL": can(ROLE_KEY,"can_see_sql"),
            "Export":   can(ROLE_KEY,"can_export_csv"),
        }.items()
    ])
    st.markdown(perms_html, unsafe_allow_html=True)
    st.caption(f"Row limit: {get_row_limit(ROLE_KEY)}")

    st.markdown("---")
    st.markdown("**🗄️ Table Access**")
    tbl_html = "".join([
        f'<span class="tbl-tag">{t}</span>' if t in ALLOWED_TABLES
        else f'<span class="tbl-tag tbl-tag-denied">🔒 {t}</span>'
        for t in ALL_TABLES
    ])
    st.markdown(f'<div style="line-height:2.2">{tbl_html}</div>', unsafe_allow_html=True)

    st.markdown("---")
    healthy, status_msg = check_ollama_health()
    dot = "dot-green" if healthy else "dot-red"
    st.markdown(f'<span class="status-dot {dot}"></span>{status_msg}', unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("**💡 Suggested Questions**")
    for q in SAMPLE_QUESTIONS.get(ROLE_KEY, []):
        if st.button(q, key=f"sq_{q[:20]}", use_container_width=True):
            st.session_state["_prefill"] = q

    st.markdown("---")
    st.markdown("**📋 Your Schema**")
    with st.expander("View accessible tables"):
        st.code(role_schema, language="sql")

    st.markdown("---")
    if st.button("🚪 Sign Out", use_container_width=True):
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()

# ── Header ────────────────────────────────────────────────────────────────────
ch1, ch2 = st.columns([5,2])
with ch1:
    st.markdown('<h1 class="hero-title">Natural Language → SQL</h1>', unsafe_allow_html=True)
    st.markdown(
        f'<p class="hero-sub">Welcome, {USER_NAME} · '
        f'<span style="color:{ROLE_CFG["color"]}">{ROLE_CFG["label"]}</span> · '
        f'{ROLE_CFG["description"]}</p>',
        unsafe_allow_html=True,
    )
with ch2:
    st.markdown(
        f'<div style="text-align:right;padding-top:18px;color:#475569;font-size:.8rem">'
        f'{len(ALLOWED_TABLES)}/{len(ALL_TABLES)} tables &nbsp;|&nbsp; '
        f'Max {get_row_limit(ROLE_KEY)} rows</div>',
        unsafe_allow_html=True,
    )
st.markdown("---")

# ── Tabs ──────────────────────────────────────────────────────────────────────
if IS_ADMIN:
    tab_query, tab_schedule, tab_history, tab_admin = st.tabs(
        ["🔍 Query","⏰ Schedule","📜 History","👥 User Management"]
    )
else:
    tab_query, tab_schedule, tab_history = st.tabs(
        ["🔍 Query","⏰ Schedule","📜 History"]
    )

# ════════════════════════════════════════════════════════════════════════════
# TAB 1 — QUERY
# ════════════════════════════════════════════════════════════════════════════
with tab_query:
    prefill = st.session_state.pop("_prefill","")
    question = st.text_area(
        "Ask a question about your data",
        value=prefill,
        placeholder="Type your question in plain English…",
        height=90,
    )

    bc1, bc2, _ = st.columns([1,1,6])
    with bc1: run_btn   = st.button("⚡ Run Query", use_container_width=True)
    with bc2: clear_btn = st.button("🗑 Clear",     use_container_width=True)

    if clear_btn:
        for k in ["query_result","current_sql","current_question","current_answer","chart_suggestion"]:
            st.session_state[k] = None if k=="query_result" else ""
        st.rerun()

    if run_btn and question.strip():
        if not check_ollama_health()[0]:
            st.error("❌ Ollama is not reachable.")
        else:
            with st.spinner("🧠 Generating SQL…"):
                try:
                    sql = generate_sql(question, role_schema)
                    st.session_state.current_sql      = sql
                    st.session_state.current_question = question
                except Exception as e:
                    st.error(f"❌ SQL generation failed: {e}")
                    sql = None

            if sql:
                # Table-level access enforcement
                ok, deny_msg = validate_query_tables(sql, ROLE_KEY)
                if not ok:
                    st.markdown(
                        f'<div class="nl-card nl-card-denied">'
                        f'🔒 <strong>Access Denied</strong><br>{deny_msg}</div>',
                        unsafe_allow_html=True,
                    )
                else:
                    with st.spinner("⚙️ Running query…"):
                        result = execute_query(sql)
                        if result["success"] and result["rows"]:
                            result["rows"] = result["rows"][:get_row_limit(ROLE_KEY)]
                            result["row_count"] = len(result["rows"])
                        st.session_state.query_result = result

                    if result["success"] and result["rows"]:
                        masked = mask_rows(result["rows"], ROLE_KEY)

                        with st.spinner("✍️ Generating answer…"):
                            answer = generate_answer(question, sql, masked)
                            st.session_state.current_answer = answer

                        with st.spinner("📊 Suggesting chart…"):
                            suggestion = suggest_chart(question, result["columns"])
                            st.session_state.chart_suggestion = suggestion

                        st.session_state.query_result["rows"] = masked
                        st.session_state.history.append({
                            "question": question, "sql": sql,
                            "rows": masked, "columns": result["columns"],
                            "answer": answer,
                        })

    result = st.session_state.query_result
    if result:
        if not result["success"]:
            st.markdown(
                f'<div class="nl-card nl-card-warn">❌ <strong>Error:</strong> {result["error"]}</div>',
                unsafe_allow_html=True,
            )
        else:
            m1,m2,m3,m4 = st.columns(4)
            m1.metric("Rows",       result["row_count"])
            m2.metric("Columns",    len(result["columns"]))
            m3.metric("Query Time", f'{result["execution_time_ms"]} ms')
            m4.metric("Role Limit", f'{get_row_limit(ROLE_KEY)} rows')
            st.markdown("---")

            if st.session_state.current_answer:
                st.markdown(
                    f'<div class="nl-card nl-card-accent"><strong>💬 Answer</strong><br>'
                    f'<p class="answer-text">{st.session_state.current_answer}</p></div>',
                    unsafe_allow_html=True,
                )

            if can(ROLE_KEY,"can_see_sql"):
                with st.expander("🔍 Generated SQL"):
                    st.markdown(
                        f'<div class="sql-block">{st.session_state.current_sql}</div>',
                        unsafe_allow_html=True,
                    )
            else:
                st.caption("🔒 SQL visibility is restricted for your role.")

            st.markdown("**📋 Results**")
            df = pd.DataFrame(result["rows"])
            st.dataframe(df, use_container_width=True, height=min(380,60+len(df)*35))

            if can(ROLE_KEY,"can_export_csv"):
                st.download_button("⬇️ Download CSV",
                    df.to_csv(index=False).encode(), "results.csv", "text/csv")
            else:
                st.caption("🔒 CSV export is restricted for your role.")

            st.markdown("---")
            st.markdown("**📊 Visualisation**")
            suggestion = st.session_state.chart_suggestion or {}
            cols = result["columns"]
            vc1,vc2,vc3 = st.columns(3)
            with vc1: chart_type = st.selectbox("Chart type",["auto","bar","line","pie","scatter","none"])
            with vc2: x_col = st.selectbox("X axis",["(auto)"]+cols)
            with vc3: y_col = st.selectbox("Y axis",["(auto)"]+cols)

            fx = suggestion.get("chart_type","none") if chart_type=="auto" else chart_type
            xx = suggestion.get("x_column") if x_col=="(auto)" else x_col
            yx = suggestion.get("y_column") if y_col=="(auto)" else y_col

            if suggestion.get("reason") and chart_type=="auto":
                st.caption(f"💡 {suggestion['reason']}")

            if st.button("🎨 Generate Chart"):
                fig = make_chart(fx, result["rows"], xx, yx,
                                 title=st.session_state.current_question[:80])
                if fig: st.plotly_chart(fig, use_container_width=True)
                else:   st.info("ℹ️ Adjust chart type / axes to generate a chart.")

            st.markdown("---")
            if can(ROLE_KEY,"can_email"):
                st.markdown("**📧 Send by Email**")
                with st.expander("Email Configuration"):
                    recip_str = st.text_input("Recipients",placeholder="a@co.com, b@co.com")
                    subj      = st.text_input("Subject",value=f"[NL2SQL] {st.session_state.current_question[:50]}")
                    att_csv   = st.checkbox("Attach CSV",value=True) if can(ROLE_KEY,"can_export_csv") else False
                    if st.button("📤 Send Now"):
                        recips = [r.strip() for r in recip_str.split(",") if r.strip()]
                        if recips:
                            ok2, msg2 = send_report(
                                recips, subj,
                                st.session_state.current_question,
                                st.session_state.current_sql,
                                result["rows"],
                                st.session_state.current_answer,
                                attach_csv=att_csv,
                            )
                            st.success(msg2) if ok2 else st.error(msg2)
                        else:
                            st.warning("Enter at least one recipient.")
            else:
                st.caption("🔒 Email is not enabled for your role.")

# ════════════════════════════════════════════════════════════════════════════
# TAB 2 — SCHEDULE
# ════════════════════════════════════════════════════════════════════════════
with tab_schedule:
    if not can(ROLE_KEY,"can_schedule"):
        st.markdown(
            '<div class="nl-card nl-card-denied">🔒 <strong>Access Restricted</strong><br>'
            'Scheduling is not available for your role.</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown("**⏰ Schedule Automated Reports**")
        if not st.session_state.current_sql:
            st.info("💡 Run a query first, then schedule it here.")
        else:
            st.markdown(
                f'<div class="nl-card nl-card-accent"><strong>Query:</strong> '
                f'{st.session_state.current_question}</div>',
                unsafe_allow_html=True,
            )
            sc1,sc2 = st.columns(2)
            with sc1:
                jname  = st.text_input("Job Name", value=st.session_state.current_question[:40])
                jhour  = st.slider("Hour (IST)",0,23,9)
                jmin   = st.selectbox("Minute",[0,15,30,45])
            with sc2:
                jdays  = st.multiselect("Days",["mon","tue","wed","thu","fri","sat","sun"],
                                        default=["mon","tue","wed","thu","fri"])
                jrecip = st.text_input("Recipients",placeholder="a@co.com, b@co.com")
                jsubj  = st.text_input("Subject",value=f"[Scheduled] {st.session_state.current_question[:40]}")
            if st.button("📅 Create Schedule"):
                rlist = [r.strip() for r in jrecip.split(",") if r.strip()]
                if rlist and jdays:
                    ok3,msg3 = add_job(str(uuid.uuid4())[:8],jname,
                                       st.session_state.current_question,
                                       st.session_state.current_sql,
                                       rlist,jsubj,jhour,jmin,",".join(jdays))
                    st.success(msg3) if ok3 else st.error(msg3)
                else:
                    st.warning("Fill recipients and select at least one day.")

        st.markdown("---")
        st.markdown("**Active Jobs**")
        for job in list_jobs():
            jc1,jc2,jc3,jc4 = st.columns([3,2,1,1])
            with jc1: st.markdown(f"**{job['name']}**"); st.caption(job["trigger"])
            with jc2: st.markdown(f"🕐 `{job['next_run']}`")
            with jc3:
                if st.button("⏸",key=f"p_{job['id']}"): _,m=pause_job(job["id"]); st.info(m); st.rerun()
            with jc4:
                if st.button("🗑",key=f"d_{job['id']}"): _,m=remove_job(job["id"]); st.info(m); st.rerun()
            st.divider()

# ════════════════════════════════════════════════════════════════════════════
# TAB 3 — HISTORY
# ════════════════════════════════════════════════════════════════════════════
with tab_history:
    st.markdown("**📜 Query History** *(this session)*")
    history = st.session_state.history
    if not history:
        st.info("No queries yet.")
    else:
        for i, entry in enumerate(reversed(history)):
            with st.expander(f"#{len(history)-i}  {entry['question'][:80]}", expanded=(i==0)):
                st.markdown(f"**Answer:** {entry['answer']}")
                if can(ROLE_KEY,"can_see_sql"):
                    st.code(entry["sql"], language="sql")
                st.markdown(f"**Rows:** {len(entry['rows'])}")
                if st.button("↩ Re-run", key=f"rr_{i}"):
                    st.session_state["_prefill"] = entry["question"]
                    st.rerun()
        if st.button("🗑 Clear History"):
            st.session_state.history = []
            st.rerun()

# ════════════════════════════════════════════════════════════════════════════
# TAB 4 — USER MANAGEMENT (Admin only)
# ════════════════════════════════════════════════════════════════════════════
if IS_ADMIN:
    with tab_admin:
        st.markdown("**👥 User Management** *(Admin only)*")

        with st.expander("➕ Create New User"):
            nc1,nc2 = st.columns(2)
            with nc1:
                nu = st.text_input("Username",key="nu_u")
                nf = st.text_input("Full Name",key="nu_f")
            with nc2:
                np = st.text_input("Password",type="password",key="nu_p")
                nr = st.selectbox("Role",list(ROLES.keys()),
                                  format_func=lambda k:f"{ROLES[k]['icon']} {ROLES[k]['label']}",
                                  key="nu_r")
            if st.button("Create User"):
                if nu and nf and np:
                    ok4,msg4 = create_user(nu,np,nf,nr)
                    st.success(msg4) if ok4 else st.error(msg4)
                    if ok4: st.rerun()
                else:
                    st.warning("Fill all fields.")

        st.markdown("---")
        st.markdown("**🔐 Role Permission Matrix**")
        hcols = st.columns([2,1,1,1,1,1,1])
        for col,h in zip(hcols,["Role","Tables","Schedule","Email","View SQL","Export","Rows"]):
            col.markdown(f"**{h}**")
        for rk,rv in ROLES.items():
            rc = st.columns([2,1,1,1,1,1,1])
            rc[0].markdown(f'<span style="color:{rv["color"]};font-weight:700">{rv["icon"]} {rv["label"]}</span>',unsafe_allow_html=True)
            rc[1].markdown(f'`{len(rv["allowed_tables"])}/6`')
            for i,perm in enumerate(["can_schedule","can_email","can_see_sql","can_export_csv"]):
                v = rv.get(perm,False)
                rc[i+2].markdown(f'<span class="perm-chip {"chip-on" if v else "chip-off"}">{"✓" if v else "✗"}</span>',unsafe_allow_html=True)
            rc[6].markdown(f'`{rv["row_limit"]}`')

        st.markdown("---")
        st.markdown("**🗄️ Table → Role Access Map**")
        matrix = []
        for table in ALL_TABLES:
            row = {"Table": table}
            for rk,rv in ROLES.items():
                row[rv["label"]] = "✅" if table in rv["allowed_tables"] else "🔒"
            matrix.append(row)
        st.dataframe(pd.DataFrame(matrix).set_index("Table"), use_container_width=True)

        st.markdown("---")
        st.markdown("**👤 All Users**")
        for u in list_users():
            urole = ROLES.get(u["role"],{})
            uc1,uc2,uc3,uc4 = st.columns([2,2,2,1])
            with uc1: st.markdown(f'**{u["full_name"]}** `@{u["username"]}`')
            with uc2:
                st.markdown(
                    f'<span class="role-badge" style="color:{urole.get("color","#888")};'
                    f'border-color:{urole.get("color","#888")};background:{urole.get("badge_bg","#111")}">'
                    f'{urole.get("icon","")} {urole.get("label",u["role"])}</span>',
                    unsafe_allow_html=True,
                )
            with uc3: st.caption(f'Joined: {u["created_at"][:10]}')
            with uc4:
                active = bool(u["active"])
                if st.button("🟢 Active" if active else "🔴 Inactive",key=f"tog_{u['user_id']}"):
                    toggle_user(u["user_id"], not active); st.rerun()
            st.divider()
