"""
contract_pdf.py: قالب العقد العربي وتوليد ملف PDF شامل التوقيعات وQR وشهادة الإتمام.
"""
import base64
import calendar
import html
import io
import os
import re
import textwrap
from datetime import date

import arabic_reshaper
import qrcode
from bidi.algorithm import get_display
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image as RLImage,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# ─── تسجيل خط عربي متاح على النظام (Windows / Linux / Mac) ───
_FONT_NAME = "Helvetica"


def _ensure_arabic_font():
    global _FONT_NAME
    if _FONT_NAME != "Helvetica":
        return _FONT_NAME
    fonts_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
    local_fonts = []
    if os.path.isdir(fonts_dir):
        for fn in sorted(os.listdir(fonts_dir)):
            if fn.lower().endswith(".ttf"):
                local_fonts.append(os.path.join(fonts_dir, fn))
    candidates = local_fonts + [
        r"C:\Windows\Fonts\tahoma.ttf",
        r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont("AqarifyArabic", path))
                _FONT_NAME = "AqarifyArabic"
                return _FONT_NAME
            except Exception:
                continue
    return _FONT_NAME


def _ar(text, wrap_width=None):
    """تشكيل وعكس النص العربي للعرض الصحيح في ReportLab مع تهريب رموز XML."""
    s = str(text or "")
    if not s:
        return ""
    if wrap_width:
        lines = []
        for raw_line in s.splitlines():
            wrapped = textwrap.wrap(raw_line, width=wrap_width) or [""]
            for w in wrapped:
                lines.append(html.escape(get_display(arabic_reshaper.reshape(w))))
        return "<br/>".join(lines)
    return html.escape(get_display(arabic_reshaper.reshape(s)))


def _parse_start_date(contract):
    """يقرأ تاريخ بداية الأقساط المثبت في العقد (أو تاريخ الإنشاء كاحتياطي)."""
    for key in ("start_date", "created_at"):
        raw = str((contract or {}).get(key) or "").strip()[:10]
        if raw:
            try:
                return date.fromisoformat(raw)
            except ValueError:
                continue
    return date.today()


# ─── نفس منطق جدول الأقساط في Calculator.py ───
def _add_months(d, m):
    y = d.year + (d.month - 1 + m) // 12
    mo = (d.month - 1 + m) % 12 + 1
    return date(y, mo, min(d.day, calendar.monthrange(y, mo)[1]))


def build_installment_plan(price, down_payment, years, freq=12, annual_rate=0.0, start=None):
    start = start or date.today()
    price = float(price)
    down = float(down_payment)
    financed = max(0.0, price - down)
    n = max(1, int(years) * int(freq))
    r = float(annual_rate) / 100.0 / int(freq)
    pmt = (financed / n) if r == 0 else (financed * r / (1 - (1 + r) ** -n))
    rows, bal = [], financed
    for k in range(1, n + 1):
        interest = bal * r
        principal = pmt - interest
        bal = max(0.0, bal - principal)
        rows.append({
            "k": k,
            "due": _add_months(start, k * (12 // int(freq))),
            "pmt": pmt,
            "principal": principal,
            "interest": interest,
            "balance": bal,
        })
    return {"down": down, "financed": financed, "n": n, "pmt": pmt, "rows": rows}


def _money(v):
    return f"{int(round(float(v))):,}"


# ─── قالب نص العقد العربي (HTML للعرض في المنصة) ───
def build_contract_html(company_name, prop, buyer_name, buyer_phone, price, down_payment, years, start_date=None):
    start_date = start_date or date.today()
    plan = build_installment_plan(price, down_payment, years, freq=12, annual_rate=0.0, start=start_date)
    prop_title = (prop or {}).get("title") or "وحدة سكنية"
    prop_loc = (prop or {}).get("location") or "—"
    prop_area = (prop or {}).get("area") or "—"
    prop_type = (prop or {}).get("type") or "—"
    prop_finishing = (prop or {}).get("finishing") or "—"
    prop_delivery = (prop or {}).get("delivery") or "—"

    return f"""
<div dir="rtl" style="font-family:'Cairo',sans-serif; line-height:1.9; color:#14161C;">
  <h3 style="text-align:center; margin-bottom:4px;">عقد حجز وبيع ابتدائي إلكتروني لوحدة عقارية</h3>
  <p style="text-align:center; color:#666; margin-top:0;">تحرر هذا العقد إلكترونياً بتاريخ {start_date.strftime("%Y-%m-%d")} عبر منصة Aqarify</p>
  <hr/>
  <p><b>أولاً — أطراف العقد:</b></p>
  <ul>
    <li><b>الطرف الأول (البائع):</b> شركة {html.escape(str(company_name or '—'))}.</li>
    <li><b>الطرف الثاني (المشتري):</b> {html.escape(str(buyer_name or '—'))} — هاتف: {html.escape(str(buyer_phone or '—'))}.</li>
  </ul>
  <p><b>ثانياً — بيانات الوحدة محل التعاقد:</b></p>
  <p>باع الطرف الأول للطرف الثاني الوحدة: <b>{html.escape(str(prop_title))}</b>،
     النوع: {html.escape(str(prop_type))}، المساحة: {html.escape(str(prop_area))} م²،
     الموقع: {html.escape(str(prop_loc))}، التشطيب: {html.escape(str(prop_finishing))}،
     موعد الاستلام: {html.escape(str(prop_delivery))}.</p>
  <p><b>ثالثاً — الثمن ونظام السداد:</b></p>
  <ul>
    <li>إجمالي ثمن الوحدة: <b>{_money(price)} ج.م</b>.</li>
    <li>مقدم الحجز والتعاقد: <b>{_money(down_payment)} ج.م</b>.</li>
    <li>المبلغ المتبقي للتقسيط: <b>{_money(plan['financed'])} ج.م</b> يُسدّد على <b>{plan['n']}</b> قسطاً شهرياً بقيمة <b>{_money(plan['pmt'])} ج.م</b> شهرياً لمدة <b>{years}</b> سنوات.</li>
  </ul>
  <p><b>رابعاً — الالتزامات والأحكام العامة:</b></p>
  <ol>
    <li>يلتزم الطرف الأول بتسليم الوحدة بالحالة والمواصفات المتفق عليها في الموعد المحدد ما لم يطرأ تأخير قهري.</li>
    <li>يلتزم الطرف الثاني بسداد الأقساط في مواعيد استحقاقها الموضحة بملحق السداد.</li>
    <li>يخضع هذا العقد لأحكام القانون المصري، ويمثل عقد حجز وبيع ابتدائي بنموذج توقيع إلكتروني بسيط مع آلية كشف التلاعب (SHA-256) لأغراض التوثيق الرقمي على المنصة، ولا يُغني عن التوثيق أو التصديق الرسمي لدى جهات التصديق المعتمدة والشهر العقاري لنقل الملكية النهائية.</li>
  </ol>
</div>
""".strip()


def _html_to_plain_lines(body_html):
    txt = re.sub(r"<br\s*/?>", "\n", body_html or "", flags=re.I)
    txt = re.sub(r"</(p|li|h\d|div|tr)>", "\n", txt, flags=re.I)
    txt = re.sub(r"<[^>]+>", "", txt)
    txt = html.unescape(txt)
    return [line.strip() for line in txt.splitlines() if line.strip()]


def _decode_sig_image(b64_data, width=4.2 * cm, height=1.6 * cm):
    if not b64_data or "," not in b64_data:
        return None
    try:
        raw = base64.b64decode(b64_data.split(",", 1)[1])
        return RLImage(io.BytesIO(raw), width=width, height=height)
    except Exception:
        return None


def _make_qr_image(url, size=3.2 * cm):
    img = qrcode.make(url or "Aqarify")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return RLImage(buf, width=size, height=size)


# ─── توليد PDF النهائي ───
def generate_contract_pdf(contract, company_name, signatures, verify_url=""):
    """يولّد PDF كامل ويرجّعه كـ bytes."""
    font = _ensure_arabic_font()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4, rightMargin=1.8 * cm, leftMargin=1.8 * cm,
        topMargin=1.6 * cm, bottomMargin=1.6 * cm,
        title=f"Contract {contract['code']}",
    )

    s_title = ParagraphStyle("TitleAR", fontName=font, fontSize=16, leading=24, alignment=TA_CENTER, textColor=colors.HexColor("#14161C"))
    s_sub = ParagraphStyle("SubAR", fontName=font, fontSize=10, leading=16, alignment=TA_CENTER, textColor=colors.HexColor("#666666"))
    s_body = ParagraphStyle("BodyAR", fontName=font, fontSize=10.5, leading=18, alignment=TA_RIGHT, textColor=colors.HexColor("#14161C"))
    s_head = ParagraphStyle("HeadAR", fontName=font, fontSize=12, leading=18, alignment=TA_RIGHT, textColor=colors.HexColor("#C9A24B"))

    story = []
    story.append(Paragraph(_ar(f"منصة Aqarify — عقد حجز وبيع ابتدائي ({contract['code']})"), s_title))
    story.append(Paragraph(_ar(f"النسخة: {contract['version']} | الحالة: {contract['status']} | الشركة: {company_name}"), s_sub))
    story.append(Spacer(1, 14))

    # بنود العقد
    for line in _html_to_plain_lines(contract.get("body_html", "")):
        story.append(Paragraph(_ar(line, wrap_width=78), s_body))
        story.append(Spacer(1, 4))

    story.append(Spacer(1, 12))
    story.append(Paragraph(_ar("ملحق (1): ملخص جدول الأقساط (أول 12 قسطاً + الأخير)"), s_head))
    story.append(Spacer(1, 6))

    plan = build_installment_plan(contract["price"], contract["down_payment"], contract["years"], start=_parse_start_date(contract))
    rows = plan["rows"]
    sample_rows = rows[:12] + ([rows[-1]] if len(rows) > 12 else [])
    tbl_data = [[
        _ar("الرصيد المتبقي"),
        _ar("قيمة القسط (ج.م)"),
        _ar("تاريخ الاستحقاق"),
        _ar("#"),
    ]]
    for r in sample_rows:
        tbl_data.append([
            _money(r["balance"]),
            _money(r["pmt"]),
            r["due"].strftime("%Y-%m-%d"),
            str(r["k"]),
        ])
    t = Table(tbl_data, colWidths=[4.2 * cm, 4.2 * cm, 4.2 * cm, 2.0 * cm])
    t.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), font),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#14161C")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#C9A24B")),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E4E2DA")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FAFAF8")]),
    ]))
    story.append(t)

    # ─── صفحة أخيرة: شهادة الإتمام والتوقيعات + QR ───
    story.append(PageBreak())
    story.append(Paragraph(_ar("شهادة إتمام وتوثيق التوقيع الإلكتروني"), s_title))
    story.append(Paragraph(_ar(f"رقم العقد: {contract['code']} | نسخة {contract['version']}"), s_sub))
    story.append(Spacer(1, 12))

    doc_hash = contract.get("doc_hash") or "—"
    story.append(Paragraph(_ar(f"بصمة سلامة المستند (SHA-256): {doc_hash}", wrap_width=72), s_body))
    story.append(Paragraph(_ar(f"تاريخ الإرسال: {contract.get('sent_at') or '—'} | تاريخ الاكتمال: {contract.get('completed_at') or '—'}"), s_body))
    story.append(Spacer(1, 14))

    sig_rows = [[_ar("التوقيع"), _ar("الوقت والبيانات"), _ar("الاسم"), _ar("الصفة")]]
    for s in signatures:
        role_ar = "البائع (الشركة)" if s["signer_role"] == "seller" else "المشتري (العميل)"
        img = _decode_sig_image(s.get("signature_image"))
        meta = f"{s.get('signed_at', '')}\nIP: {s.get('ip') or '—'}"
        sig_rows.append([
            img if img else _ar("—"),
            _ar(meta, wrap_width=28),
            _ar(s.get("signer_name", "")),
            _ar(role_ar),
        ])
    if len(sig_rows) == 1:
        sig_rows.append([_ar("—"), _ar("—"), _ar("لا توجد توقيعات بعد"), _ar("—")])

    stbl = Table(sig_rows, colWidths=[4.8 * cm, 4.8 * cm, 3.8 * cm, 3.2 * cm])
    stbl.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), font),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#14161C")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#C9A24B")),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E4E2DA")),
    ]))
    story.append(stbl)
    story.append(Spacer(1, 18))

    if verify_url:
        story.append(Paragraph(_ar("امسح رمز QR للتحقق العلني من صحة العقد وسلامة البصمة الرقمية:"), s_body))
        story.append(Spacer(1, 8))
        story.append(_make_qr_image(verify_url))
        story.append(Spacer(1, 6))
        story.append(Paragraph(html.escape(verify_url), s_sub))

    doc.build(story)
    return buf.getvalue()