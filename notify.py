"""إشعارات الإيميل بالتذاكر الجديدة (اختيارية، بتشتغل بس لو إعدادات SMTP موجودة في .env).

الإعدادات في ملف .env (مش بتتحط في الكود ولا بتترفع على Git):
    SMTP_HOST=smtp.gmail.com
    SMTP_PORT=587
    SMTP_USER=your-address@gmail.com
    SMTP_PASSWORD=app-password-here
    SMTP_FROM=your-address@gmail.com
    NOTIFY_EXTRA_EMAIL=admin@example.com        (اختياري: نسخة لإيميلات إضافية، افصل بينها بفاصلة)
"""
import os
import smtplib
import threading
from email.message import EmailMessage

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

import db
import settings


def enabled():
    return bool(os.environ.get("SMTP_HOST") and os.environ.get("SMTP_FROM"))


def _recipients(company_id):
    """إيميلات حسابات الشركة + النسخة الإضافية (من غير تكرار)."""
    emails = []
    if company_id:
        emails += [a["email"] for a in db.list_company_accounts(company_id)]
    emails += [e.strip() for e in os.environ.get("NOTIFY_EXTRA_EMAIL", "").split(",") if e.strip()]
    seen, out = set(), []
    for e in emails:
        if e.lower() not in seen:
            seen.add(e.lower())
            out.append(e)
    return out


def _load_ticket(code):
    conn = db.get_conn()
    try:
        row = conn.execute("SELECT * FROM tickets WHERE code = ?", (code,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def _build(ticket):
    prop = ""
    if ticket.get("property_id"):
        prop = f"\nالوحدة: #{ticket['property_id']} {ticket.get('property_title') or ''}".rstrip()
    body = (
        f"وصلك طلب جديد على منصة {settings.SITE_NAME}.\n\n"
        f"رقم الطلب: {ticket['code']}\n"
        f"نوع الطلب: {ticket['topic']}"
        f"{prop}\n"
        f"الاسم: {ticket['name']}\n"
        f"الهاتف: {ticket['phone']}\n"
        f"ملاحظات: {ticket.get('notes') or 'بدون ملاحظات'}\n\n"
        "ادخل على لوحة الشركة لتحديث حالة الطلب بعد التواصل مع العميل."
    )
    msg = EmailMessage()
    msg["Subject"] = f"طلب جديد {ticket['code']} - {ticket['topic']}"
    msg["From"] = os.environ["SMTP_FROM"]
    msg.set_content(body)
    return msg


def _send(msg, recipients):
    host = os.environ["SMTP_HOST"]
    port = int(os.environ.get("SMTP_PORT", "587"))
    user = os.environ.get("SMTP_USER", "")
    password = os.environ.get("SMTP_PASSWORD", "")
    if port == 465:
        server = smtplib.SMTP_SSL(host, port, timeout=15)
    else:
        server = smtplib.SMTP(host, port, timeout=15)
    try:
        if port != 465:
            server.starttls()
        if user:
            server.login(user, password)
        for rcpt in recipients:
            if "To" in msg:
                msg.replace_header("To", rcpt)
            else:
                msg["To"] = rcpt
            server.send_message(msg)
    finally:
        try:
            server.quit()
        except Exception:
            pass


def _worker(code):
    try:
        ticket = _load_ticket(code)
        if not ticket:
            return
        recipients = _recipients(ticket.get("company_id"))
        if not recipients:
            return
        _send(_build(ticket), recipients)
    except Exception as e:   # الإشعار مش لازم يكسر حجز التذكرة
        print(f"[Aqarify notify error] {type(e).__name__}: {e}")


def ticket_created(code):
    """يبعت إشعار التذكرة في خيط خلفي (من غير ما يعطّل العميل). مفيش حاجة بتحصل لو SMTP مش متظبط."""
    if not enabled():
        return
    threading.Thread(target=_worker, args=(code,), daemon=True).start()


def _load_contract(contract_id):
    conn = db.get_conn()
    try:
        row = conn.execute("SELECT * FROM contracts WHERE id = ?", (contract_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def _send_contract_email(to_emails, subject, body, pdf_bytes=None, filename="contract.pdf"):
    if not enabled() or not to_emails:
        return

    def _run():
        try:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = os.environ["SMTP_FROM"]
            msg.set_content(body)
            if pdf_bytes:
                msg.add_attachment(pdf_bytes, maintype="application", subtype="pdf", filename=filename)
            _send(msg, to_emails)
        except Exception as e:
            print(f"[Aqarify contract notify error] {type(e).__name__}: {e}")

    threading.Thread(target=_run, daemon=True).start()


def contract_sent(contract_id, pdf_bytes=None):
    c = _load_contract(contract_id)
    if not c or not c.get("buyer_user_id"):
        return
    conn = db.get_conn()
    try:
        row = conn.execute("SELECT email FROM users WHERE id = ?", (c["buyer_user_id"],)).fetchone()
    finally:
        conn.close()
    if not row:
        return
    body = (
        f"مرحباً {c['buyer_name']}،\n\n"
        f"تم إرسال عقد حجز وبيع ابتدائي إلكتروني رقم {c['code']} (النسخة {c['version']}) بانتظار توقيعك.\n"
        f"صلاحية العقد حتى: {c.get('expires_at') or '—'}\n\n"
        "ادخل على صفحة «العقود» في منصة Aqarify لمراجعة البنود والتوقيع الإلكتروني."
    )
    _send_contract_email([row["email"]], f"عقد بانتظار توقيعك {c['code']}", body, pdf_bytes, f"{c['code']}.pdf")


def contract_completed(contract_id, pdf_bytes=None):
    c = _load_contract(contract_id)
    if not c:
        return
    emails = _recipients(c.get("company_id"))
    if c.get("buyer_user_id"):
        conn = db.get_conn()
        try:
            row = conn.execute("SELECT email FROM users WHERE id = ?", (c["buyer_user_id"],)).fetchone()
            if row and row["email"] not in emails:
                emails.append(row["email"])
        finally:
            conn.close()
    body = (
        f"تهانينا! اكتمل توقيع العقد الإلكتروني رقم {c['code']} (النسخة {c['version']}) من الطرفين.\n"
        f"بصمة السلامة (SHA-256): {c.get('doc_hash') or '—'}\n\n"
        "مرفق نسخة PDF النهائية شاملة التوقيعات وشهادة الإتمام."
    )
    _send_contract_email(emails, f"اكتمال العقد الإلكتروني {c['code']}", body, pdf_bytes, f"{c['code']}_completed.pdf")