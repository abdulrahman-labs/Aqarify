import base64
import html
import io
import os

import qrcode
import streamlit as st
from PIL import Image
from streamlit_drawable_canvas import st_canvas

import auth
import contract_pdf
import contracts
import db
import notify
import session

st.set_page_config(
    page_title="العقود الإلكترونية | Aqarify",
    page_icon=":material/contract:",
    layout="wide",
    initial_sidebar_state="collapsed",
)

session.restore_login()
contracts.init_contract_tables()
ss = st.session_state

# ═══════════════════════════════════════════════════════════════
# 1) التنسيق الموحد
# ═══════════════════════════════════════════════════════════════
st.markdown("""
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
<style>
    @import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap');
    :root {
        --color-dark: #14161C; --color-white: #FFFFFF; --color-accent: #C9A24B;
        --color-bg: #FAFAF8; --color-border: #E4E2DA; --color-text-muted: #666666;
    }
    html, body, .stApp { direction: rtl; background-color: var(--color-bg); color: var(--color-dark); }
    .stApp [data-testid="stMarkdownContainer"] { direction: rtl !important; text-align: right !important; }
    .stApp *:not(i):not([data-testid="stIconMaterial"]) { font-family: 'Cairo', sans-serif !important; }
    [data-testid="stSidebar"], [data-testid="collapsedControl"], [data-testid="stSidebarCollapsedControl"] { display: none !important; }
    #MainMenu, footer { visibility: hidden; }
    .block-container { padding-top: 7rem; max-width: 1280px; }

    .brand-logo-link { display: inline-flex; align-items: center; gap: 14px; }
    .brand-logo-text { font-size: 34px; font-weight: 800; color: var(--color-dark); line-height: 1; margin: 0; }
    .brand-logo-dot { color: var(--color-accent); }
    .brand-logo-sub { font-size: 13px; color: var(--color-text-muted); margin-top: 4px; display: block; }

    .st-key-topnav, .st-key-topnav > [data-testid="stVerticalBlock"] {
        display: flex !important; flex-direction: row !important; flex-wrap: wrap;
        justify-content: flex-end; align-items: center; gap: 22px !important; padding-top: 14px;
    }
    .st-key-topnav [data-testid="stElementContainer"], .st-key-topnav [data-testid="stPageLink"] { width: auto !important; flex: 0 0 auto !important; }
    .st-key-topnav [data-testid="stPageLink-NavLink"] {
        position: relative; display: inline-flex !important; align-items: center; gap: 8px;
        background: transparent !important; padding: 8px 0 !important; color: var(--color-dark) !important; text-decoration: none !important;
    }
    .st-key-topnav [data-testid="stPageLink-NavLink"] p { font-size: 16px !important; font-weight: 700 !important; color: inherit !important; margin: 0 !important; }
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
    .st-key-topnav [data-testid="stPageLink-NavLink"]:hover { color: var(--color-accent) !important; }
    .st-key-topnav [data-testid="stPageLink-NavLink"][href*="Contracts"] { color: var(--color-accent) !important; }
    .st-key-topnav [data-testid="stPageLink-NavLink"][href*="Contracts"]::after {
        content: ""; position: absolute; bottom: 0; right: 0; width: 100%; height: 2px; background: var(--color-accent);
    }

    .box { background: var(--color-white); border: 1px solid var(--color-border); border-radius: 20px; padding: 22px; margin-bottom: 16px; }
    .ct-badge { display: inline-block; padding: 3px 14px; border-radius: 20px; font-size: 13px; font-weight: 700; background: #F6EBCB; color: #14161C; }
    .ct-badge.done { background: #14161C; color: #C9A24B; }
    .ct-badge.bad { background: #FEE2E2; color: #991B1B; }
    .hash-box { background: #F9FAFB; border: 1px dashed var(--color-border); border-radius: 12px; padding: 10px 14px; font-size: 12px; word-break: break-all; }
</style>
""", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════
# 2) الهيدر الموحد
# ═══════════════════════════════════════════════════════════════
LOGO_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "logo.png")
with open(LOGO_PATH, "rb") as _f:
    LOGO_B64 = base64.b64encode(_f.read()).decode()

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

user = session.current_user()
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
        if user and user["role"] == "company":
            st.page_link("pages/Company.py", label="لوحة الشركة")
        if ss.get("is_admin_logged_in", False):
            st.page_link("pages/Admin.py", label="لوحة الإدارة")
        if user:
            st.page_link("pages/Account.py", label="حسابي")
        else:
            st.page_link("pages/Login.py", label="تسجيل الدخول")

st.markdown("<hr style='margin: 10px 0 25px 0; border-color: var(--color-border);'>", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════
# 3) التحقق العلني بالـ QR (يعمل بدون تسجيل دخول)
# ═══════════════════════════════════════════════════════════════
qp = st.query_params
if qp.get("verify"):
    v_code = qp.get("verify", "")
    v_tok = qp.get("t", "")
    st.markdown("<h2 style='font-weight:800;'>التحقق الإلكتروني من صحة العقد</h2>", unsafe_allow_html=True)
    res = contracts.verify_contract(v_code, v_tok)
    if not res:
        st.error("تعذر التحقق: رقم العقد أو رمز التحقق غير صحيح.")
    else:
        if res["intact"]:
            st.success(f"العقد **{res['code']}** (النسخة {res['version']}) صحيح وسليم — البصمة الرقمية SHA-256 متطابقة 100%.")
        else:
            st.error(f"تحذير أمني: العقد **{res['code']}** تم تعديله أو البصمة الرقمية غير متطابقة!")
        st.markdown(
            f"<div class='box'><b>الحالة:</b> {html.escape(res['status'])}<br>"
            f"<b>تاريخ الاكتمال:</b> {html.escape(res.get('completed_at') or 'غير مكتمل بعد')}<br>"
            f"<div class='hash-box'><b>SHA-256:</b> {html.escape(res.get('doc_hash') or '—')}</div></div>",
            unsafe_allow_html=True,
        )
        for s in res["signatures"]:
            role_ar = "البائع (الشركة)" if s["signer_role"] == "seller" else "المشتري (العميل)"
            st.info(f"**{role_ar}:** {s['signer_name']} — بتاريخ {s['signed_at']}")
    st.stop()


# ═══════════════════════════════════════════════════════════════
# 4) أدوات مساعدة للواجهة والتوقيع
# ═══════════════════════════════════════════════════════════════
if not user:
    st.warning("لازم تسجّل الدخول الأول لعرض عقودك.")
    st.page_link("pages/Login.py", label="تسجيل الدخول")
    st.stop()


def _canvas_to_b64(canvas_res, cache_key):
    if canvas_res is None:
        return ss.get(cache_key, "")
    json_data = getattr(canvas_res, "json_data", None)
    if isinstance(json_data, dict) and not json_data.get("objects"):
        ss.pop(cache_key, None)
        return ""
    try:
        arr = canvas_res.image_data
    except Exception:
        arr = None
    if arr is not None and (arr[:, :, :3] < 245).any():
        img = Image.fromarray(arr.astype("uint8"), "RGBA")
        img.thumbnail((420, 140))
        buf = io.BytesIO()
        img.save(buf, format="PNG", optimize=True)
        b64 = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
        ss[cache_key] = b64
        return b64
    return ss.get(cache_key, "")


def _verify_password(email, password, scope_key):
    """يتحقق من كلمة المرور مع حد محاولات (نفس أسلوب صفحة الحساب)."""
    lock_key = f"sign-pw:{scope_key}"
    wait = auth.lock_remaining(lock_key)
    if wait > 0:
        return False, f"محاولات كثيرة. جرّب بعد {wait} ثانية."
    if not auth.authenticate(email, password):
        auth.register_failure(lock_key)
        return False, "كلمة المرور غير صحيحة."
    auth.clear_failures(lock_key)
    return True, ""


def _client_meta():
    try:
        hdrs = st.context.headers
        ip = hdrs.get("X-Forwarded-For", hdrs.get("Remote-Addr", ""))
        ua = hdrs.get("User-Agent", "")
        return str(ip), str(ua)
    except Exception:
        return "", ""


def _verify_url_for(c):
    if not c.get("verify_token"):
        return ""
    return f"?verify={c['code']}&t={c['verify_token']}"


def _full_verify_url(c):
    rel = _verify_url_for(c)
    if not rel:
        return ""
    base = os.environ.get("APP_BASE_URL")
    if not base:
        try:
            base = st.secrets.get("APP_BASE_URL")
        except Exception:
            base = None
    base = (base or "http://localhost:8501").rstrip("/")
    return f"{base}/Contracts{rel}"


def _mark_property_reserved(prop_id):
    if not prop_id:
        return
    conn = db.get_conn()
    try:
        with conn:
            conn.execute("UPDATE properties SET status = 'محجوزة' WHERE id = ?", (prop_id,))
            db._bump_version(conn)
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════════
# 5) جلب العقود حسب الدور (شركة / مشتري / أدمن)
# ═══════════════════════════════════════════════════════════════
st.markdown("<h2 style='font-weight:800; margin-bottom:4px;'>العقود والتوقيع الإلكتروني</h2>", unsafe_allow_html=True)

role = user["role"]
if role == "company":
    all_contracts = contracts.list_contracts(company_id=user["company_id"])
elif role == "admin":
    all_contracts = contracts.list_contracts()
else:
    all_contracts = contracts.list_contracts(buyer_user_id=user["id"])

if not all_contracts:
    st.info("لا توجد عقود مسجلة حالياً.")
    st.stop()

sel_id = ss.pop("selected_contract_id", None)
ids = [c["id"] for c in all_contracts]
by_id = {c["id"]: c for c in all_contracts}
default_idx = ids.index(sel_id) if sel_id in ids else 0

cid = st.selectbox(
    "اختر العقد",
    ids,
    index=default_idx,
    format_func=lambda i: f"{by_id[i]['code']} (v{by_id[i]['version']}) · {by_id[i]['buyer_name']} · {by_id[i]['status']}",
)
c = by_id[cid]
company = db.get_company(c["company_id"])
company_name = company["name"] if company else "—"
sigs = contracts.get_signatures(cid)
events = contracts.get_events(cid)

# شريط الحالة
b_cls = "done" if c["status"] == contracts.COMPLETED else ("bad" if c["status"] in (contracts.REJECTED, contracts.EXPIRED, contracts.CANCELLED) else "")
st.markdown(
    f"<div class='box'>"
    f"<span class='ct-badge {b_cls}'>{html.escape(c['status'])}</span> "
    f"<b>{html.escape(c['code'])}</b> (نسخة {c['version']}) — الوحدة: <b>{html.escape(c.get('property_title') or '—')}</b><br>"
    f"<small style='color:var(--color-text-muted)'>تاريخ الإنشاء: {c['created_at']} | الصلاحية حتى: {c.get('expires_at') or '—'}</small>"
    f"</div>",
    unsafe_allow_html=True,
)
if c["status"] == contracts.REJECTED and c.get("reject_reason"):
    st.warning(f"سبب الرفض من المشتري: {c['reject_reason']}")

# عرض نص العقد
with st.expander("عرض نص العقد الكامل", expanded=True):
    st.markdown(c["body_html"], unsafe_allow_html=True)

# تحميل PDF (يُولَّد فقط عند الضغط لتسريع الصفحة)
st.download_button(
    "تحميل العقد PDF (شامل شهادة الإتمام وQR)",
    data=lambda _c=dict(c), _cn=company_name, _sg=list(sigs), _vu=_full_verify_url(c): contract_pdf.generate_contract_pdf(_c, _cn, _sg, _vu),
    file_name=f"{c['code']}_v{c['version']}.pdf",
    mime="application/pdf",
    icon=":material/picture_as_pdf:",
)

# التحقق السريع بالـ QR والرابط
v_rel = _verify_url_for(c)
if v_rel:
    with st.expander("التحقق الإلكتروني السريع (QR Code ورابط التحقق)", expanded=(c["status"] == contracts.COMPLETED)):
        col_q1, col_q2 = st.columns([1, 3])
        with col_q1:
            qr_img = qrcode.make(_full_verify_url(c))
            qbuf = io.BytesIO()
            qr_img.save(qbuf, format="PNG")
            st.image(qbuf.getvalue(), width=150, caption="امسح للتحقق من العقد")
        with col_q2:
            st.markdown(
                f"<div class='hash-box'><b>البصمة الرقمية (SHA-256):</b><br>{html.escape(c.get('doc_hash') or '—')}</div>",
                unsafe_allow_html=True,
            )
            st.markdown(f"[فتح صفحة التحقق الإلكتروني]({v_rel})")

# ─── إجراءات الشركة ───
if role == "company":
    if c["status"] == contracts.DRAFT:
        st.markdown("### 1) تعديل الشروط المالية (قبل الإرسال)")
        with st.form(f"edit_draft_{cid}"):
            col1, col2, col3 = st.columns(3)
            new_price = col1.number_input("السعر (ج.م)", min_value=1000.0, value=float(c["price"]), step=50000.0)
            new_down = col2.number_input("المقدم (ج.م)", min_value=0.0, value=float(c["down_payment"]), step=10000.0)
            new_years = col3.number_input("سنوات التقسيط", min_value=1, max_value=20, value=int(c["years"]))
            if st.form_submit_button("تحديث المسودة", icon=":material/save:"):
                prop = db.get_property(c["property_id"]) if c.get("property_id") else None
                new_html = contract_pdf.build_contract_html(
                    company_name, prop, c["buyer_name"], c["buyer_phone"], new_price, new_down, int(new_years)
                )
                contracts.update_draft(
                    cid, user["company_id"], user["id"],
                    price=new_price, down_payment=new_down, years=int(new_years), body_html=new_html
                )
                st.success("تم تحديث المسودة.")
                st.rerun()

        st.markdown("### 2) توقيع البائع (الشركة) وإرسال العقد للعميل")
        consent_s = st.checkbox("أقر بصفتي ممثل الشركة بمراجعة كافة بنود العقد واعتمادها.", key=f"s_cons_{cid}")
        pw_s = st.text_input("تأكيد كلمة المرور", type="password", key=f"s_pw_{cid}")
        canvas_s = st_canvas(
            fill_color="rgba(0,0,0,0)", stroke_width=2, stroke_color="#14161C",
            background_color="#FFFFFF", height=140, width=420, drawing_mode="freedraw",
            return_image_data=True, key=f"s_sig_{cid}"
        )
        sig_s_cached = _canvas_to_b64(canvas_s, f"sig_cache_s_{cid}")
        if st.button("توقيع وإرسال للمشتري", type="primary", icon=":material/send:", key=f"s_send_{cid}"):
            pw_ok, pw_msg = _verify_password(user["email"], pw_s, f"seller:{user['id']}") if consent_s else (False, "")
            if not consent_s:
                st.error("يجب الموافقة على الإقرار أولاً.")
            elif not pw_ok:
                st.error(pw_msg)
            else:
                ip, ua = _client_meta()
                ok, msg = contracts.send_contract(cid, user["company_id"], user, sig_s_cached, ip=ip, user_agent=ua)
                if ok:
                    ss.pop(f"sig_cache_s_{cid}", None)
                    updated_c = contracts.get_contract(cid, company_id=user["company_id"])
                    updated_sigs = contracts.get_signatures(cid)
                    pdf_sent = contract_pdf.generate_contract_pdf(updated_c, company_name, updated_sigs, _full_verify_url(updated_c))
                    notify.contract_sent(cid, pdf_sent)
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

    elif c["status"] in (contracts.SENT, contracts.REJECTED, contracts.EXPIRED):
        col_r1, col_r2 = st.columns(2)
        with col_r1:
            if st.button("إنشاء نسخة جديدة معدّلة (إلغاء الحالية)", icon=":material/content_copy:", key=f"rev_{cid}"):
                res_rev = contracts.revise_contract(cid, user["company_id"], user["id"])
                if res_rev:
                    ss["selected_contract_id"] = res_rev[0]
                    st.success(f"تم إنشاء النسخة الجديدة {res_rev[1]}.")
                    st.rerun()
        with col_r2:
            if st.button("إلغاء العقد نهائياً", icon=":material/cancel:", key=f"can_{cid}"):
                contracts.cancel_contract(cid, user["company_id"], user["id"])
                st.rerun()

# ─── إجراءات المشتري (العميل) ───
if role == "user" and c["status"] == contracts.SENT:
    st.markdown("### توقيع المشتري الإلكتروني")
    _plan_b = contract_pdf.build_installment_plan(
        c["price"], c["down_payment"], c["years"],
        start=contract_pdf._parse_start_date(c)
    )
    _rows_b = _plan_b["rows"]
    _shown_b = _rows_b[:12] + ([_rows_b[-1]] if len(_rows_b) > 12 else [])
    with st.expander(f"عرض ملحق السداد ({len(_rows_b)} قسط شهري)", expanded=True):
        st.caption(f"المقدم: {c['down_payment']:,.0f} ج.م | القسط الشهري: {_plan_b['pmt']:,.0f} ج.م")
        st.dataframe(
            [
                {
                    "رقم القسط": r["k"],
                    "تاريخ الاستحقاق": r["due"].isoformat(),
                    "قيمة القسط (ج.م)": f"{r['pmt']:,.0f}",
                }
                for r in _shown_b
            ],
            hide_index=True,
            use_container_width=True,
        )
        if len(_rows_b) > 12:
            st.caption("معروض أول 12 قسطاً والقسط الأخير؛ الجدول الكامل متاح في نسخة الـ PDF.")
    consent_b = st.checkbox("أقر بأنني قرأت العقد كاملاً وملحق السداد، وأوافق على التوقيع إلكترونياً.", key=f"b_cons_{cid}")
    pw_b = st.text_input("تأكيد كلمة المرور الخاصة بحسابك", type="password", key=f"b_pw_{cid}")
    canvas_b = st_canvas(
        fill_color="rgba(0,0,0,0)", stroke_width=2, stroke_color="#14161C",
        background_color="#FFFFFF", height=140, width=420, drawing_mode="freedraw",
        return_image_data=True, key=f"b_sig_{cid}"
    )
    sig_b_cached = _canvas_to_b64(canvas_b, f"sig_cache_b_{cid}")
    col_b1, col_b2 = st.columns(2)
    with col_b1:
        if st.button("اعتماد وتوقيع العقد نهائياً", type="primary", icon=":material/draw:", key=f"b_sign_{cid}"):
            pw_ok, pw_msg = _verify_password(user["email"], pw_b, f"buyer:{user['id']}") if consent_b else (False, "")
            if not consent_b:
                st.error("يجب تأكيد قراءة العقد والموافقة عليه.")
            elif not pw_ok:
                st.error(pw_msg)
            else:
                ip, ua = _client_meta()
                ok, msg = contracts.sign_as_buyer(cid, user, sig_b_cached, ip=ip, user_agent=ua)
                if ok:
                    ss.pop(f"sig_cache_b_{cid}", None)
                    _mark_property_reserved(c.get("property_id"))
                    updated_c = contracts.get_contract(cid, buyer_user_id=user["id"])
                    updated_sigs = contracts.get_signatures(cid)
                    pdf_done = contract_pdf.generate_contract_pdf(updated_c, company_name, updated_sigs, _full_verify_url(updated_c))
                    notify.contract_completed(cid, pdf_done)
                    st.success(msg + " تم حجز الوحدة باسمك وإصدار شهادة الإتمام.")
                    st.rerun()
                else:
                    st.error(msg)
    with col_b2:
        rej_reason = st.text_input("سبب الرفض (في حالة رفض العقد)", key=f"b_rej_txt_{cid}")
        if st.button("رفض العقد", icon=":material/thumb_down:", key=f"b_rej_btn_{cid}"):
            ok, msg = contracts.reject_contract(cid, user, rej_reason)
            if ok:
                st.warning(msg)
                st.rerun()
            else:
                st.error(msg)

# ─── التوقيعات وسجل التدقيق ───
with st.expander("التوقيعات المسجلة وسجل التدقيق (Audit Trail)"):
    if sigs:
        for s in sigs:
            r_ar = "البائع" if s["signer_role"] == "seller" else "المشتري"
            st.write(f"- **{r_ar}:** {s['signer_name']} | بتاريخ: `{s['signed_at']}` | IP: `{s['ip'] or '—'}`")
    else:
        st.caption("لا توجد توقيعات مسجلة بعد.")
    st.markdown("**سجل الأحداث:**")
    for ev in events:
        st.caption(f"• {ev['created_at']} — **{ev['action']}** ({ev['details']})")