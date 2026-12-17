import base64
import os

import streamlit as st

import auth
import contracts
import db
import session
from utils import clean_phone, esc

st.set_page_config(
    page_title="معاملاتي | Aqarify",
    page_icon=":material/description:",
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
    .block-container { padding-top: 7rem; max-width: 1280px; }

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
    .st-key-topnav [data-testid="stPageLink-NavLink"][href*="Login"]::before      { content: "\\f2f6"; }
    .st-key-topnav [data-testid="stPageLink-NavLink"]:hover { color: var(--color-accent) !important; background: transparent !important; }
    .st-key-topnav [data-testid="stPageLink-NavLink"][href*="Tickets"] { color: var(--color-accent) !important; }
    .st-key-topnav [data-testid="stPageLink-NavLink"][href*="Tickets"]::after {
        content: ""; position: absolute; bottom: 0; right: 0; width: 100%; height: 2px; background: var(--color-accent);
    }

    /* ─── عناصر الصفحة ─── */
    .box { background: var(--color-white); border: 1px solid var(--color-border); border-radius: 20px; padding: 22px; margin-bottom: 16px; }
    .box-title { font-size: 17px; font-weight: 800; margin-bottom: 14px; }
    .box-title i { color: var(--color-accent); margin-left: 8px; }

    .kpi-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 18px; }
    .kpi { background: var(--color-white); border: 1px solid var(--color-border); border-radius: 16px; padding: 16px 18px; }
    .kpi-val { font-size: 24px; font-weight: 800; line-height: 1.1; }
    .kpi-lbl { font-size: 13px; color: var(--color-text-muted); margin-top: 2px; }

    .tk-card { background: var(--color-white); border: 1px solid var(--color-border); border-radius: 20px;
               padding: 20px 22px; margin-bottom: 14px; transition: border-color .25s ease, box-shadow .25s ease; }
    .tk-card:hover { border-color: var(--color-accent); box-shadow: 0 10px 24px rgba(20,22,28,.06); }
    .tk-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap; }
    .tk-code { font-size: 18px; font-weight: 800; unicode-bidi: isolate; }
    .tk-topic { font-size: 14px; color: var(--color-text-muted); margin-top: 2px; }
    .badge { display: inline-block; border-radius: 20px; padding: 3px 14px; font-size: 13px; font-weight: 700;
             border: 1px solid var(--color-border); background: var(--color-white); white-space: nowrap; }
    .badge.new  { background: var(--color-dark); color: var(--color-accent); border-color: var(--color-dark); }
    .badge.prog { background: #F6EBCB; border-color: #F6EBCB; }
    .badge.done { background: #E0F7EA; border-color: #E0F7EA; color: #17653B; }

    .steps { display: flex; align-items: flex-start; margin: 22px 6px 14px; }
    .step { flex: 1; text-align: center; position: relative; }
    .step .dot { width: 30px; height: 30px; margin: 0 auto 8px; border-radius: 50%; display: grid; place-items: center;
                 background: var(--color-border); color: #fff; font-size: 13px; position: relative; z-index: 1; }
    .step .lbl { font-size: 13px; font-weight: 700; color: var(--color-text-muted); }
    .step.on .dot { background: var(--color-accent); }
    .step.on .lbl { color: var(--color-dark); }
    .step.cur .dot { box-shadow: 0 0 0 5px rgba(201,162,75,.25); }
    .step:not(:last-child)::after { content: ""; position: absolute; top: 14px; right: 50%; width: 100%; height: 3px;
                                    background: var(--color-border); z-index: 0; }
    .step.on:not(:last-child)::after { background: var(--color-accent); }
    .step.on.cur:not(:last-child)::after { background: var(--color-border); }

    .tk-meta { display: flex; flex-wrap: wrap; gap: 8px 22px; font-size: 13px; color: var(--color-text-muted);
               padding-top: 12px; border-top: 1px dashed var(--color-border); }
    .tk-meta i { color: var(--color-accent); margin-inline-end: 6px; }
    .tk-notes { font-size: 14px; line-height: 1.8; margin-top: 10px; background: #FBFAF6; border-radius: 12px; padding: 10px 14px; }

    /* ─── التبويبات ─── */
    .stTabs [data-baseweb="tab-list"] { gap: 12px; border-bottom: none; margin-bottom: 14px; }
    .stTabs [data-baseweb="tab"] { height: 46px; background: var(--color-white); border: 1px solid var(--color-border); border-radius: 12px; padding: 0 22px; }
    .stTabs [data-baseweb="tab"] p { font-weight: 800; }
    .stTabs [aria-selected="true"] { background: var(--color-dark) !important; border-color: var(--color-dark); }
    .stTabs [aria-selected="true"] p { color: var(--color-accent) !important; }
    .stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] { display: none; }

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

    @media (max-width: 900px) { .kpi-grid { grid-template-columns: repeat(2, 1fr); } }
    @media (max-width: 768px) {
        .block-container { padding: 5rem 1rem 1rem !important; max-width: 100% !important; }
        .brand-logo-text { font-size: 26px !important; }
        .kpi-grid { grid-template-columns: repeat(2, 1fr) !important; gap: 8px !important; }
        .st-key-topnav, .st-key-topnav > [data-testid="stVerticalBlock"] { justify-content: center !important; gap: 12px !important; }
        [data-testid="stHorizontalBlock"] { flex-direction: column !important; gap: 10px !important; }
        .step .lbl { font-size: 12px; }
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
        st.page_link("pages/Login.py", label="حسابي" if user else "تسجيل الدخول")

st.markdown("<hr style='margin: 10px 0 25px 0; border-color: var(--color-border);'>", unsafe_allow_html=True)

if not db.DB_FILE.exists():
    st.error("قاعدة البيانات غير موجودة. شغّل: python migrate.py")
    st.stop()

db.init_tickets_table()
contracts.init_contract_tables()

# ═══════════════════════════════════════════════════════════════
# 3) دوال العرض
# ═══════════════════════════════════════════════════════════════
STATUSES = list(db.TICKET_STATUSES)   # جديدة، قيد المتابعة، مكتملة
STATUS_CLS = {"جديدة": "new", "قيد المتابعة": "prog", "مكتملة": "done"}
STATUS_HINT = {
    "جديدة": "استلمنا طلبك وسيتم تحويله لأحد المستشارين قريباً.",
    "قيد المتابعة": "أحد المستشارين يتابع طلبك حالياً وسيتواصل معك.",
    "مكتملة": "تم إنهاء طلبك. لو عندك أي استفسار جديد سجّل تذكرة أخرى.",
}
COMPANIES = {c["id"]: c["name"] for c in db.list_companies()}


def steps_html(status):
    cur = STATUSES.index(status) if status in STATUSES else 0
    out = ""
    for i, s in enumerate(STATUSES):
        cls = "step" + (" on" if i <= cur else "") + (" cur" if i == cur else "")
        icon = "fa-check" if i < cur or status == "مكتملة" and i == cur else "fa-circle"
        out += f'<div class="{cls}"><div class="dot"><i class="fa-solid {icon}"></i></div><div class="lbl">{esc(s)}</div></div>'
    return f'<div class="steps">{out}</div>'


def ticket_html(t):
    status = t["status"]
    meta = [f'<span><i class="fa-regular fa-calendar"></i>{esc(t.get("created_at") or "")}</span>']
    if t.get("property_id"):
        title = t.get("property_title") or ""
        meta.append(f'<span><i class="fa-solid fa-house"></i>#{esc(t["property_id"])} {esc(title)}</span>')
    comp = COMPANIES.get(t.get("company_id"))
    if comp:
        meta.append(f'<span><i class="fa-solid fa-building"></i>{esc(comp)}</span>')
    notes = (f'<div class="tk-notes">{esc(t["notes"])}</div>' if t.get("notes") else "")
    return (
        '<div class="tk-card"><div class="tk-head"><div>'
        f'<div class="tk-code">{esc(t["code"])}</div><div class="tk-topic">{esc(t["topic"])}</div></div>'
        f'<span class="badge {STATUS_CLS.get(status, "")}">{esc(status)}</span></div>'
        f'{steps_html(status)}'
        f'<div style="font-size:14px;margin-bottom:12px;">{esc(STATUS_HINT.get(status, ""))}</div>'
        f'<div class="tk-meta">{"".join(meta)}</div>{notes}</div>'
    )


def normalize_code(raw):
    c = (raw or "").strip().upper().replace(" ", "")
    if c.isdigit():
        c = "TK-" + c
    return c


def find_ticket(code, phone):
    """يرجّع التذكرة لو الكود والموبايل متطابقين (بمقارنة آخر 10 أرقام)، وإلا None."""
    conn = db.get_conn()
    try:
        row = conn.execute("SELECT * FROM tickets WHERE code = ?", (code,)).fetchone()
    finally:
        conn.close()
    if row and str(row["phone"])[-10:] == phone[-10:]:
        return dict(row)
    return None


# ═══════════════════════════════════════════════════════════════
# 4) الواجهة
# ═══════════════════════════════════════════════════════════════
st.markdown("<h2 style='font-weight:800; font-size:32px; margin-bottom:5px;'>معاملاتي</h2>", unsafe_allow_html=True)
st.markdown("<p style='color:var(--color-text-muted); font-size:17px; margin-bottom:22px;'>"
            "تابع طلبات المعاينة والاستشارات والعقود الإلكترونية الخاصة بك في مكان واحد.</p>", unsafe_allow_html=True)

if user:
    role = user.get("role")
    if role == "company":
        my_contracts = contracts.list_contracts(company_id=user.get("company_id"))
    elif role == "admin":
        my_contracts = contracts.list_contracts()
    else:
        my_contracts = contracts.list_contracts(buyer_user_id=user["id"])

    ct_label = f"العقود الإلكترونية ({len(my_contracts)})" if my_contracts else "العقود الإلكترونية"
    tab_tk, tab_ct = st.tabs(["تذاكر المعاينة والاستشارات", ct_label])

    with tab_tk:
        mine = db.list_tickets(user_id=user["id"])[::-1]   # الأحدث أولاً
        if not mine:
            st.markdown(
                '<div class="box"><div class="box-title"><i class="fa-solid fa-ticket"></i> لا توجد تذاكر بعد</div>'
                '<div style="font-size:15px;color:var(--color-text-muted);">لما تسجّل طلب معاينة أو استشارة وإنت مسجّل دخول، '
                'هتلاقيه هنا وتتابع حالته.</div></div>', unsafe_allow_html=True)
            st.page_link("pages/Customer Service.py", label="سجّل تذكرة من صفحة المستشار", icon=":material/support_agent:")
        else:
            counts = {s: sum(1 for t in mine if t["status"] == s) for s in STATUSES}
            kpis = [(len(mine), "إجمالي تذاكري")] + [(counts[s], s) for s in STATUSES]
            st.markdown('<div class="kpi-grid">' + "".join(
                f'<div class="kpi"><div class="kpi-val">{v}</div><div class="kpi-lbl">{esc(lb)}</div></div>' for v, lb in kpis
            ) + '</div>', unsafe_allow_html=True)

            flt = st.selectbox("تصفية حسب الحالة", ["الكل"] + STATUSES, key="my_tk_filter")
            shown = [t for t in mine if flt == "الكل" or t["status"] == flt]
            if not shown:
                st.info("لا توجد تذاكر بهذه الحالة.")
            for t in shown:
                st.markdown(ticket_html(t), unsafe_allow_html=True)

    with tab_ct:
        if not my_contracts:
            st.markdown(
                '<div class="box"><div class="box-title"><i class="fa-solid fa-file-signature"></i> لا توجد عقود إلكترونية بعد</div>'
                '<div style="font-size:15px;color:var(--color-text-muted);">بعد إتمام المعاينة وتجهيز الشركة لعقد البيع، '
                'سيظهر العقد هنا لمراجعته وتوقيعه إلكترونياً.</div></div>',
                unsafe_allow_html=True,
            )
        else:
            for c in my_contracts:
                comp_name = COMPANIES.get(c.get("company_id"), "—")
                badge_cls = "done" if c["status"] == contracts.COMPLETED else ("new" if c["status"] == contracts.SENT else "prog")
                st.markdown(
                    '<div class="tk-card"><div class="tk-head"><div>'
                    f'<div class="tk-code">{esc(c["code"])} (نسخة {c["version"]})</div>'
                    f'<div class="tk-topic">{esc(c.get("property_title") or "وحدة عقارية")} · {esc(comp_name)}</div></div>'
                    f'<span class="badge {badge_cls}">{esc(c["status"])}</span></div>'
                    f'<div class="tk-meta" style="margin-top:12px;">'
                    f'<span><i class="fa-solid fa-money-bill-wave"></i>السعر: {int(round(c["price"])):,} ج.م</span>'
                    f'<span><i class="fa-regular fa-calendar"></i>الصلاحية: {esc(c.get("expires_at") or "—")}</span>'
                    '</div></div>',
                    unsafe_allow_html=True,
                )
                btn_lbl = "مراجعة وتوقيع العقد" if (role == "user" and c["status"] == contracts.SENT) else "عرض تفاصيل العقد وتحميل PDF"
                if st.button(btn_lbl, key=f"open_ct_{c['id']}", type="primary" if c["status"] == contracts.SENT else "secondary", icon=":material/contract:"):
                    ss["selected_contract_id"] = c["id"]
                    st.switch_page("pages/Contracts.py")
else:
    st.markdown(
        '<div class="box"><div class="box-title"><i class="fa-solid fa-circle-info"></i> عندك حساب؟</div>'
        '<div style="font-size:15px;color:var(--color-text-muted);">سجّل دخولك لتشوف كل تذاكرك وعقودك في مكان واحد. '
        'ولو سجّلت تذكرتك كزائر، تقدر تتابعها بكود التذكرة ورقم موبايلك من النموذج بالأسفل.</div></div>',
        unsafe_allow_html=True)
    st.page_link("pages/Login.py", label="تسجيل الدخول", icon=":material/login:")

# ─── متابعة تذكرة بالكود والموبايل (للزوار ولتذاكر اتسجلت من غير حساب) ───
st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
with st.expander("متابعة تذكرة برقمها" if user else "متابعة تذكرة برقمها (بدون تسجيل دخول)", expanded=not user):
    with st.form("tk_lookup_form"):
        l_code = st.text_input("رقم التذكرة", placeholder="TK-4801")
        l_phone = st.text_input("رقم الموبايل المسجّل في التذكرة", placeholder="01012345678")
        look = st.form_submit_button("عرض حالة التذكرة", icon=":material/search:", type="primary", width="stretch")

    if look:
        code = normalize_code(l_code)
        phone = clean_phone(l_phone)
        lock_key = f"tk-lookup:{code}"
        wait = auth.lock_remaining(lock_key)
        if not code or not phone:
            st.error("اكتب رقم التذكرة ورقم موبايل مصري صحيح.")
        elif wait > 0:
            st.error(f"محاولات كثيرة. جرّب بعد {wait} ثانية.")
        else:
            found = find_ticket(code, phone)
            if found:
                auth.clear_failures(lock_key)
                st.markdown(ticket_html(found), unsafe_allow_html=True)
            else:
                auth.register_failure(lock_key)
                st.error("لم نجد تذكرة بهذه البيانات. تأكد من الرقم ومن رقم الموبايل المسجّل.")