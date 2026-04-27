"""
login_page.py — Renders the NL2SQL login screen.
Called from main.py when no active session is found.
"""
import streamlit as st
from auth import authenticate, ROLES, initialize_users


def render_login():
    """Show the login UI. Returns True if the user just logged in."""

    # Ensure demo users exist
    initialize_users()

    # ── Full-page login styling ───────────────────────────────────────────────
    st.markdown("""
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Syne:wght@400;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap');

      html, body, [class*="css"] { font-family: 'Syne', sans-serif !important; }
      .stApp { background: #050913 !important; }
      #MainMenu, footer, header { visibility: hidden; }

      /* Centered login card */
      .login-wrap {
        min-height: 100vh;
        display: flex; align-items: center; justify-content: center;
      }
      .login-card {
        background: #0d1220;
        border: 1px solid #1e293b;
        border-radius: 20px;
        padding: 48px 44px 40px;
        max-width: 420px; width: 100%;
        box-shadow: 0 0 60px rgba(99,102,241,.15);
        margin: 40px auto;
      }
      .login-logo {
        font-size: 2.4rem; font-weight: 800;
        background: linear-gradient(135deg,#6366f1 0%,#a78bfa 50%,#38bdf8 100%);
        -webkit-background-clip: text; -webkit-text-fill-color: transparent;
        text-align: center; margin-bottom: 4px; line-height: 1;
      }
      .login-tagline {
        text-align: center; color: #475569; font-size: .85rem;
        margin-bottom: 36px; letter-spacing: .04em;
      }
      .role-grid {
        display: grid; grid-template-columns: 1fr 1fr;
        gap: 8px; margin: 20px 0 28px;
      }
      .role-pill {
        border-radius: 10px; padding: 10px 12px;
        border: 1px solid #1e293b; cursor: default;
        transition: border-color .2s;
      }
      .role-pill:hover { border-color: #6366f1; }
      .rp-icon  { font-size: 1.2rem; }
      .rp-label { font-size: .72rem; font-weight: 600;
                  color: #94a3b8; line-height: 1.3; margin-top: 4px; }
      .demo-hint {
        background: #0f172a; border: 1px solid #1e293b; border-radius: 10px;
        padding: 12px 14px; margin-top: 16px;
        font-family: 'JetBrains Mono', monospace; font-size: .75rem; color: #64748b;
      }
      .demo-hint strong { color: #94a3b8; }
      /* Override Streamlit input dark style */
      .stTextInput input {
        background: #0f172a !important; color: #e2e8f0 !important;
        border: 1px solid #334155 !important; border-radius: 8px !important;
        font-family: 'Syne', sans-serif !important;
      }
      .stButton > button {
        width: 100%; background: linear-gradient(135deg,#4f46e5,#7c3aed) !important;
        color: white !important; border: none !important; border-radius: 10px !important;
        font-weight: 700 !important; font-size: 1rem !important;
        padding: 10px !important; margin-top: 8px !important;
        transition: opacity .2s !important;
      }
      .stButton > button:hover { opacity: .85 !important; }
    </style>
    """, unsafe_allow_html=True)

    # ── Role Preview Grid ─────────────────────────────────────────────────────
    st.markdown('<div class="login-logo">🧠 NL2SQL</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="login-tagline">AI-Powered Data Query Assistant · Role-Based Access</div>',
        unsafe_allow_html=True,
    )

    # Show available teams
    role_pills_html = '<div class="role-grid">'
    for rk, rv in ROLES.items():
        role_pills_html += (
            f'<div class="role-pill" style="background:linear-gradient(135deg,{rv["badge_bg"]}88,#0d1220);">'
            f'<div class="rp-icon">{rv["icon"]}</div>'
            f'<div class="rp-label" style="color:{rv["color"]}">{rv["label"]}</div>'
            f'</div>'
        )
    role_pills_html += "</div>"
    st.markdown(role_pills_html, unsafe_allow_html=True)

    st.markdown("---")

    # ── Login Form ────────────────────────────────────────────────────────────
    username = st.text_input("Username", placeholder="Enter your username")
    password = st.text_input("Password", type="password", placeholder="Enter your password")

    if st.button("Sign In →"):
        if not username or not password:
            st.error("Please enter both username and password.")
            return False

        user = authenticate(username.strip().lower(), password)
        if user:
            st.session_state["auth_user"]     = user
            st.session_state["auth_role"]     = user["role"]
            st.session_state["auth_username"] = user["username"]
            st.session_state["auth_name"]     = user["full_name"]
            st.rerun()
            return True
        else:
            st.error("❌ Invalid credentials. Please try again.")
            return False

    # ── Demo Credentials Hint ─────────────────────────────────────────────────
    st.markdown("""
    <div class="demo-hint">
      <strong>Demo Credentials</strong><br><br>
      admin / admin123 &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;→ Data Analytics (Admin)<br>
      riya.sharma / digital123 &nbsp;→ Digital Marketing<br>
      ceo / leadership123 &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;→ Leadership<br>
      rahul.revops / revops123 &nbsp;→ RevOps<br>
      priya.growth / growth123 &nbsp;→ Growth Marketing
    </div>
    """, unsafe_allow_html=True)

    return False
