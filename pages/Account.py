import base64
import os

import streamlit as st

import auth
import db
import session
from utils import esc

st.set_page_config(
    page_title="حسابي | Aqarify",
    page_icon=":material/manage_accounts:",
    layout="wide",
    initial_sidebar_state="collapsed",
)

session.restore_login()  # يرجّع تسجيل الدخول بعد Refresh

ss = st.session_state

# ═══════════════════════════════════════════════════════════════
# 1) التنسيق الموحد
# ═══════════════════════════════════════════════════════════════
st.markdown("""
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
<style>
    @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap');

    :root {
        --color-dark: #14161C;
        --color-white: #FFFFFF;
        --color-accent: #C9A24B;
        --color-bg: #FAFAF8;
        --color-border: #E4E2DA;
        --color-text-muted: #666666;
    }

    html, body, .stApp { direction: rtl; }
    .stApp [data-testid="stMarkdownContainer"] { direction: rtl !important; text-align: right !important; }
    .stApp { background-color: var(--color-bg); color: var(--color-dark); }
    .stApp *:not(i):not([data-testid="stIconMaterial"]) { font-family: 'Cairo', sans-serif !important; }

    [data-testid="stSidebar"], [data-testid="collapsedControl"],
    [data-testid="stSidebarCollapsedControl"] { display: none !important; }
    #MainMenu, footer { visibility: hidden; }
    .block-container { padding-top: 7rem; max-width: 1100px; }

    /* ─── الشعار ─── */
    .brand-logo-link { display: inline-flex; align-items: center; gap: 14px; }
    .brand-logo-text { font-size: 34px; font-weight: 800; color: var(--color-dark); line-height: 1; margin: 0; }
    .brand-logo-dot { color: var(--color-accent); }
    .brand-logo-sub { font-size: 13px; color: var(--color-text-muted); margin-top: 4px; display: block; }

    /* ─── شريط التنقل ─── */
    .st-key-topnav, .st-key-topnav > [data-testid="stVerticalBlock"] {
        display: flex !important; flex-direction: row !important; flex-wrap: wrap;
        justify-content: flex-end; align-items: center; gap: 22px !important; padding-top: 14px;
    }
    .st-key-topnav [data-testid="stElementContainer"],
    .st-key-topnav [data-testid="stPageLink"] { width: auto !important; flex: 0 0 auto !important; }
    .st-key-topnav [data-testid="stPageLink-NavLink"] {
        position: relative; display: inline-flex !important; align-items: center; gap: 8px;
        background: transparent !important; padding: 8px 0 !important; border-radius: 0 !important;
        color: var(--color-dark) !important; text-decoration: none !important; transition: color .2s ease;
    }
    .st-key-topnav [data-testid="stPageLink-NavLink"] p {
        font-size: 16px !important; font-weight: 700 !important; color: inherit !important; margin: 0 !important;
    }
    .st-key-topnav [data-testid="stPageLink-NavLink"]::before {
        font-family: "Font Awesome 6 Free" !important; font-weight: 900 !important; font-size: 15px; width: 18px; text-align: center; content: "\\f015";
    }
    .st-key-topnav [data-testid="stPageLink-NavLink"][href*="Properties"]::before { content: "\\f64f"; }
    .st-key-topnav [data-testid="stPageLink-NavLink"][href*="Customer"]::before   { content: "\\f508"; }
    .st-key-topnav [data-testid="stPageLink-NavLink"][href*="Calculator"]::before { content: "\\f1ec"; }
    .st-key-topnav [data-testid="stPageLink-NavLink"][href*="Tickets"]::before    { content: "\\f15c"; }
    .st-key-topnav [data-testid="stPageLink-NavLink"][href*="Contracts"]::before  { content: "\\f56c"; }
    .st-key-topnav [data-testid="stPageLink-NavLink"][href*="Admin"]::before      { content: "\\f1de"; }
    .st-key-topnav [data-testid="stPageLink-NavLink"][href*="Company"]::before    { content: "\\f1ad"; }
    .st-key-topnav [data-testid="stPageLink-NavLink"][href*="Account"]::before    { content: "\\f007"; }
    .st-key-topnav [data-testid="stPageLink-NavLink"][href*="Login"]::before      { content: "\\f2f6"; }
    .st-key-topnav [data-testid="stPageLink-NavLink"]:hover { color: var(--color-accent) !important; background: transparent !important; }
    .st-key-topnav [data-testid="stPageLink-NavLink"][href*="Account"] { color: var(--color-accent) !important; }
    .st-key-topnav [data-testid="stPageLink-NavLink"][href*="Account"]::after {
        content: ""; position: absolute; bottom: 0; right: 0; width: 100%; height: 2px; background: var(--color-accent);
    }

    /* ─── عناصر الصفحة ─── */
    .box { background: var(--color-white); border: 1px solid var(--color-border); border-radius: 20px; padding: 22px; margin-bottom: 16px; }
    .box-title { font-size: 17px; font-weight: 800; margin-bottom: 14px; }
    .box-title i { color: var(--color-accent); margin-left: 8px; }

    .profile-head { display: flex; align-items: center; gap: 16px; margin-bottom: 18px; }
    .avatar {
        width: 64px; height: 64px; border-radius: 18px; background: var(--color-dark); color: var(--color-accent);
        display: flex; align-items: center; justify-content: center; font-size: 28px; font-weight: 800; flex-shrink: 0;
    }
    .p-name { font-size: 20px; font-weight: 800; line-height: 1.3; }
    .p-role {
        display: inline-block; margin-top: 4px; border: 1px solid var(--color-border); border-radius: 20px;
        padding: 2px 12px; font-size: 12px; font-weight: 700; background: #FBFAF6;
    }
    .info-row { display: flex; align-items: flex-start; gap: 12px; padding: 10px 0; border-top: 1px dashed var(--color-border); font-size: 14px; }
    .info-row i { color: var(--color-accent); width: 18px; margin-top: 4px; }
    .info-row b { display: block; font-size: 13px; color: var(--color-text-muted); font-weight: 600; }
    .info-row span { unicode-bidi: plaintext; word-break: break-all; }

    /* ─── الأزرار الموحدة ─── */
    [data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-primary"],
    [data-testid="stBaseButton-secondaryFormSubmit"], [data-testid="stBaseButton-primaryFormSubmit"] {
        font-weight: 700; border-radius: 12px; transition: all .2s ease;
    }
    [data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-secondaryFormSubmit"] {
        background: transparent; color: var(--color-dark); border: 1px solid var(--color-dark);
    }
    [data-testid="stBaseButton-secondary"]:hover, [data-testid="stBaseButton-secondaryFormSubmit"]:hover {
        background: var(--color-dark); color: var(--color-white); border-color: var(--color-dark);
    }
    [data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {
        background: var(--color-accent); color: var(--color-dark); border: 1px solid var(--color-accent);
    }
    [data-testid="stBaseButton-primary"]:hover, [data-testid="stBaseButton-primaryFormSubmit"]:hover {
        box-shadow: 0 4px 12px rgba(201,162,75,.35); background: var(--color-accent); color: var(--color-dark);
    }
    [data-baseweb="input"] { border-radius: 12px !important; }

    @media (max-width: 768px) {
        .block-container { padding: 5rem 1rem 1rem !important; max-width: 100% !important; }
        .brand-logo-text { font-size: 26px !important; }
        .st-key-topnav, .st-key-topnav > [data-testid="stVerticalBlock"] { justify-content: center !important; gap: 12px !important; }
        [data-testid="stHorizontalBlock"] { flex-direction: column !important; gap: 10px !important; }
    }
</style>
""", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════
# 2) الهيدر الموحد
# ═══════════════════════════════════════════════════════════════
LOGO_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "logo.png")
with open(LOGO_PATH, "rb") as _f:
    LOGO_B64 = base64.b64encode(_f.read()).decode()

user = ss.get("user")

col_logo, col_nav = st.columns([1.1, 3])
with col_logo:
    st.markdown(f"""
    <div class="brand-logo-link">
        <img src="data:image/png;base64,{LOGO_B64}" alt="Aqarify" style="height:52px;width:auto;flex-shrink:0;">
        <div>
            <div class="brand-logo-text">Aqarify<span class="brand-logo-dot">.</span></div>
            <span class="brand-logo-sub">بيتك القادم يبدأ من هنا</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

_is_staff = ss.get("is_admin_logged_in", False) or (user or {}).get("role") in ("company", "admin")
with col_nav:
    with st.container(key="topnav"):
        st.page_link("App.py", label="الرئيسية")
        st.page_link("pages/Properties.py", label="معرض العقارات")
        if not _is_staff:
            st.page_link("pages/Customer Service.py", label="المستشار الذكي")
        st.page_link("pages/Calculator.py", label="حاسبة التمويل")
        if not _is_staff:
            st.page_link("pages/My Tickets.py", label="معاملاتي")
        if _is_staff:
            st.page_link("pages/Contracts.py", label="العقود")
        if ss.get("is_admin_logged_in", False):
            st.page_link("pages/Admin.py", label="لوحة الإدارة")
        if (user or {}).get("role") == "company":
            st.page_link("pages/Company.py", label="لوحة الشركة")
        st.page_link("pages/Account.py", label="حسابي")

st.markdown("<hr style='margin: 10px 0 25px 0; border-color: var(--color-border);'>", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════
# 3) الحماية: لازم تسجيل دخول (أي صلاحية)
# ═══════════════════════════════════════════════════════════════
if not db.DB_FILE.exists():
    st.error("قاعدة البيانات غير موجودة. شغّل: python migrate.py")
    st.stop()

user = session.require_role()   # من غير تحديد صلاحية: أي مستخدم مسجّل
ROLE_LABEL = {"admin": "أدمن", "company": "حساب شركة", "user": "عميل"}
COMPANY = db.get_company(user["company_id"]) if user.get("company_id") else None

# ═══════════════════════════════════════════════════════════════
# 4) الواجهة
# ═══════════════════════════════════════════════════════════════
st.markdown("<h2 style='font-weight:800; font-size:32px; margin-bottom:5px;'>حسابي</h2>", unsafe_allow_html=True)
st.markdown("<p style='color:var(--color-text-muted); font-size:17px; margin-bottom:22px;'>"
            "راجع بيانات حسابك، وعدّل اسمك، وغيّر كلمة المرور.</p>", unsafe_allow_html=True)

flash = ss.pop("acc_flash", None)
if flash:
    {"success": st.success, "error": st.error}[flash[0]](flash[1])

col_side, col_main = st.columns([1, 1.3], gap="large")

# ─────────────── بطاقة البيانات ───────────────
with col_side:
    initial = esc((user["name"] or "?").strip()[:1])
    company_row = (f'<div class="info-row"><i class="fa-solid fa-building"></i>'
                   f'<div><b>الشركة</b><span>{esc(COMPANY["name"])}</span></div></div>') if COMPANY else ""
    st.markdown(
        '<div class="box">'
        f'<div class="profile-head"><div class="avatar">{initial}</div>'
        f'<div><div class="p-name">{esc(user["name"])}</div>'
        f'<span class="p-role">{esc(ROLE_LABEL.get(user["role"], "مستخدم"))}</span></div></div>'
        f'<div class="info-row"><i class="fa-solid fa-envelope"></i>'
        f'<div><b>البريد الإلكتروني</b><span>{esc(user["email"])}</span></div></div>'
        f'{company_row}</div>',
        unsafe_allow_html=True,
    )
    if user["role"] in ("company", "admin"):
        st.page_link("pages/Contracts.py", label="العقود", icon=":material/contract:")
    else:
        st.page_link("pages/My Tickets.py", label="معاملاتي", icon=":material/description:")
    st.button("تسجيل الخروج", icon=":material/logout:", on_click=session.logout_user, width="stretch")

# ─────────────── النماذج ───────────────
with col_main:
    # تعديل الاسم
    with st.form("name_form"):
        st.markdown("<div class='box-title'><i class='fa-solid fa-user-pen'></i> تعديل الاسم</div>", unsafe_allow_html=True)
        new_name = st.text_input("الاسم", value=user["name"], max_chars=60)
        save_name = st.form_submit_button("حفظ الاسم", icon=":material/save:", type="primary", width="stretch")
    if save_name:
        ok, msg = auth.update_name(user["id"], new_name)
        if ok:
            ss["user"] = {**ss["user"], "name": " ".join(new_name.split())}
            ss.acc_flash = ("success", msg)
            st.rerun()
        else:
            st.error(msg)

    # تغيير كلمة المرور
    with st.form("pw_form", clear_on_submit=True):
        st.markdown("<div class='box-title'><i class='fa-solid fa-key'></i> تغيير كلمة المرور</div>", unsafe_allow_html=True)
        old_pw = st.text_input("كلمة المرور الحالية", type="password")
        new_pw1 = st.text_input(f"كلمة المرور الجديدة ({auth.MIN_PASSWORD} أحرف على الأقل)", type="password")
        new_pw2 = st.text_input("أعد كتابة كلمة المرور الجديدة", type="password")
        save_pw = st.form_submit_button("تغيير كلمة المرور", icon=":material/lock_reset:", width="stretch")
    if save_pw:
        lock_key = f"pwchange:{user['id']}"
        wait = auth.lock_remaining(lock_key)
        if wait > 0:
            st.error(f"محاولات كثيرة. جرّب بعد {wait} ثانية.")
        elif not old_pw or not new_pw1:
            st.error("اكتب كلمة المرور الحالية والجديدة.")
        elif new_pw1 != new_pw2:
            st.error("كلمتا المرور الجديدتان غير متطابقتين.")
        else:
            ok, msg = auth.change_password(user["id"], old_pw, new_pw1, keep_token=ss.get("_session_token"))
            if ok:
                auth.clear_failures(lock_key)
                ss.acc_flash = ("success", msg)
                st.rerun()
            else:
                if msg == auth.WRONG_PASSWORD_MSG:
                    auth.register_failure(lock_key)
                st.error(msg)