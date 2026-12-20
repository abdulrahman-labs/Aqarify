"""
contracts.py: طبقة بيانات العقود والتوقيع الإلكتروني في Aqarify.

دورة حياة العقد:
    مسودة -> مُرسل (الشركة وقّعت، بانتظار المشتري) -> مكتمل (المشتري وقّع)
    أو: مرفوض / ملغي / منتهي

قواعد أساسية:
  * العقد بعد الإرسال لا يُعدَّل أبداً. أي تعديل = نسخة جديدة (version + 1) والقديمة تتلغي.
  * كل توقيع بيتخزّن معاه هاش SHA-256 للعقد وقت التوقيع (سلامة المستند).
  * كل حدث بيتسجّل في contract_events (Audit Trail).

الاستخدام: استورد الملف جنب db.py (نفس الفولدر)، ونادي init_contract_tables() مرة واحدة.
"""
import hashlib
import hmac
import json
import re
import secrets
from datetime import date, datetime

import db

# ─── الحالات ───
DRAFT, SENT, COMPLETED = "مسودة", "مُرسل", "مكتمل"
REJECTED, CANCELLED, EXPIRED = "مرفوض", "ملغي", "منتهي"
CONTRACT_STATUSES = (DRAFT, SENT, COMPLETED, REJECTED, CANCELLED, EXPIRED)

DEFAULT_VALID_DAYS = 7          # صلاحية العقد المرسل
MAX_SIGNATURE_BYTES = 300_000   # حد أقصى لحجم صورة التوقيع (base64)


# ═══════════════════════════════════════════════════════════════
# الجداول
# ═══════════════════════════════════════════════════════════════
def init_contract_tables():
    conn = db.get_conn()
    try:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS contracts (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                code           TEXT NOT NULL UNIQUE,
                version        INTEGER NOT NULL DEFAULT 1,
                parent_id      INTEGER REFERENCES contracts(id),
                ticket_id      INTEGER REFERENCES tickets(id) ON DELETE SET NULL,
                property_id    INTEGER,
                property_title TEXT,
                company_id     INTEGER NOT NULL REFERENCES companies(id),
                buyer_user_id  INTEGER REFERENCES users(id) ON DELETE SET NULL,
                buyer_name     TEXT NOT NULL,
                buyer_phone    TEXT NOT NULL DEFAULT '',
                price          REAL NOT NULL,
                down_payment   REAL NOT NULL,
                years          INTEGER NOT NULL,
                start_date     TEXT NOT NULL DEFAULT '',
                body_html      TEXT NOT NULL,
                doc_hash       TEXT,
                verify_token   TEXT,
                status         TEXT NOT NULL DEFAULT 'مسودة'
                               CHECK (status IN ('مسودة','مُرسل','مكتمل','مرفوض','ملغي','منتهي')),
                reject_reason  TEXT NOT NULL DEFAULT '',
                created_at     TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                sent_at        TEXT,
                expires_at     TEXT,
                completed_at   TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_ct_company ON contracts(company_id);
            CREATE INDEX IF NOT EXISTS idx_ct_buyer   ON contracts(buyer_user_id);
            CREATE INDEX IF NOT EXISTS idx_ct_status  ON contracts(status);

            CREATE TABLE IF NOT EXISTS contract_signatures (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                contract_id     INTEGER NOT NULL REFERENCES contracts(id) ON DELETE CASCADE,
                signer_user_id  INTEGER REFERENCES users(id) ON DELETE SET NULL,
                signer_role     TEXT NOT NULL CHECK (signer_role IN ('seller','buyer')),
                signer_name     TEXT NOT NULL,
                doc_hash        TEXT NOT NULL,
                signature_image TEXT NOT NULL DEFAULT '',
                ip              TEXT NOT NULL DEFAULT '',
                user_agent      TEXT NOT NULL DEFAULT '',
                signed_at       TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                UNIQUE (contract_id, signer_role)
            );

            CREATE TABLE IF NOT EXISTS contract_events (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                contract_id INTEGER NOT NULL REFERENCES contracts(id) ON DELETE CASCADE,
                actor_id    INTEGER,
                action      TEXT NOT NULL,
                details     TEXT NOT NULL DEFAULT '',
                created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );
            CREATE INDEX IF NOT EXISTS idx_ev_contract ON contract_events(contract_id);
        """)
        cols = {r[1] for r in conn.execute("PRAGMA table_info(contracts)")}
        if "start_date" not in cols:
            conn.execute("ALTER TABLE contracts ADD COLUMN start_date TEXT NOT NULL DEFAULT ''")
        conn.commit()
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════════
# أدوات داخلية
# ═══════════════════════════════════════════════════════════════
def _next_code(conn):
    top = 1000
    for (c,) in conn.execute("SELECT code FROM contracts"):
        m = re.search(r"(\d+)$", c or "")
        if m:
            top = max(top, int(m.group(1)))
    return f"CT-{top + 1}"


def _log(conn, contract_id, actor_id, action, details=""):
    conn.execute("INSERT INTO contract_events (contract_id, actor_id, action, details) VALUES (?,?,?,?)",
                 (contract_id, actor_id, action, details))


def compute_hash(c):
    """SHA-256 لمحتوى العقد وشروطه الجوهرية. أي تغيير بعد الإرسال = هاش مختلف."""
    data = {
        "code": c["code"], "version": c["version"], "company_id": c["company_id"],
        "property_id": c["property_id"], "buyer_user_id": c["buyer_user_id"],
        "price": float(c["price"]), "down_payment": float(c["down_payment"]),
        "years": int(c["years"]), "body": c["body_html"],
    }
    if c.get("start_date"):
        data["start_date"] = str(c["start_date"])
    payload = json.dumps(data, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _check_signature_image(img):
    img = (img or "").strip()
    if not img.startswith("data:image/png;base64,"):
        return None
    if len(img) > MAX_SIGNATURE_BYTES:
        return None
    return img


def _expire_stale(conn):
    """يحوّل العقود المرسلة اللي عدّت صلاحيتها إلى «منتهي»."""
    rows = conn.execute("SELECT id FROM contracts WHERE status = ? "
                        "AND datetime(expires_at) <= datetime('now', 'localtime')", (SENT,)).fetchall()
    for (cid,) in rows:
        conn.execute("UPDATE contracts SET status = ? WHERE id = ?", (EXPIRED, cid))
        _log(conn, cid, None, "expired", "انتهت صلاحية العقد دون توقيع المشتري")


def _row(conn, cid):
    r = conn.execute("SELECT * FROM contracts WHERE id = ?", (cid,)).fetchone()
    return dict(r) if r else None


def _property_conflict(conn, property_id, exclude_contract_id=None):
    """يرجّع رسالة منع لو الوحدة محجوزة/مباعة أو عليها عقد نشط آخر، وإلا None."""
    if not property_id:
        return None
    p = conn.execute("SELECT status FROM properties WHERE id = ?", (property_id,)).fetchone()
    if p and p["status"] in ("محجوزة", "مباعة"):
        return f"هذه الوحدة {p['status']} بالفعل ولا يمكن إنشاء أو توقيع عقد جديد عليها."
    ex = int(exclude_contract_id or 0)
    other = conn.execute(
        "SELECT code, status FROM contracts WHERE property_id = ? "
        "AND status IN (?,?,?) AND id != ? LIMIT 1",
        (property_id, DRAFT, SENT, COMPLETED, ex),
    ).fetchone()
    if other:
        return f"يوجد عقد نشط ({other['code']} — {other['status']}) على هذه الوحدة بالفعل."
    return None


# ═══════════════════════════════════════════════════════════════
# إنشاء وتعديل المسودة (الشركة)
# ═══════════════════════════════════════════════════════════════
def create_draft(company_id, actor_id, buyer_name, price, down_payment, years, body_html,
                 buyer_user_id=None, buyer_phone="", property_id=None, property_title=None,
                 ticket_id=None, version=1, parent_id=None, start_date=None):
    """يرجّع (id, code). الشرط: السعر > 0 والمقدم بين 0 والسعر والوحدة متاحة."""
    if price <= 0 or not (0 <= down_payment <= price) or years < 1:
        raise ValueError("بيانات مالية غير صحيحة.")
    start_str = str(start_date or date.today().isoformat())[:10]
    conn = db.get_conn()
    try:
        with conn:
            conn.execute("BEGIN IMMEDIATE")   # يمنع تكرار الكود
            _expire_stale(conn)
            conflict = _property_conflict(conn, property_id, exclude_contract_id=parent_id)
            if conflict:
                raise ValueError(conflict)
            code = _next_code(conn)
            cur = conn.execute(
                "INSERT INTO contracts (code, version, parent_id, ticket_id, property_id, property_title, "
                "company_id, buyer_user_id, buyer_name, buyer_phone, price, down_payment, years, start_date, body_html) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (code, version, parent_id, ticket_id, property_id, property_title, company_id,
                 buyer_user_id, buyer_name.strip(), buyer_phone, price, down_payment, years, start_str, body_html))
            _log(conn, cur.lastrowid, actor_id, "created", f"نسخة {version}")
        return cur.lastrowid, code
    finally:
        conn.close()


def update_draft(cid, company_id, actor_id, **fields):
    """يعدّل المسودة فقط (قبل الإرسال). يرجّع True لو اتعدلت."""
    allowed = {"buyer_name", "buyer_phone", "buyer_user_id", "price", "down_payment", "years", "body_html"}
    fields = {k: v for k, v in fields.items() if k in allowed}
    if not fields:
        return False
    conn = db.get_conn()
    try:
        with conn:
            cur_row = conn.execute(
                "SELECT price, down_payment, years FROM contracts WHERE id = ? AND company_id = ? AND status = ?",
                (cid, company_id, DRAFT),
            ).fetchone()
            if not cur_row:
                return False
            new_price = fields.get("price", cur_row["price"])
            new_down = fields.get("down_payment", cur_row["down_payment"])
            new_years = fields.get("years", cur_row["years"])
            if new_price <= 0 or not (0 <= new_down <= new_price) or new_years < 1:
                raise ValueError("بيانات مالية غير صحيحة (يجب أن يكون السعر > 0 والمقدم بين 0 والسعر).")
            sets = ", ".join(f"{k} = ?" for k in fields)   # الأعمدة من قائمة ثابتة، مش من مدخل المستخدم
            cur = conn.execute(f"UPDATE contracts SET {sets} WHERE id = ? AND company_id = ? AND status = ?",
                               (*fields.values(), cid, company_id, DRAFT))
            if cur.rowcount:
                _log(conn, cid, actor_id, "edited", "، ".join(fields))
        return cur.rowcount > 0
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════════
# الإرسال (الشركة توقّع أولاً ثم العقد يتجمّد)
# ═══════════════════════════════════════════════════════════════
def send_contract(cid, company_id, seller_user, signature_image, ip="", user_agent="",
                  valid_days=DEFAULT_VALID_DAYS):
    """يرجّع (نجح؟, رسالة). بعد النجاح العقد مجمّد، والشركة موقّعة كبائع."""
    img = _check_signature_image(signature_image)
    if not img:
        return False, "التوقيع مطلوب (صورة PNG بحجم مناسب)."
    conn = db.get_conn()
    try:
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            c = _row(conn, cid)
            if not c or c["company_id"] != company_id:
                return False, "العقد غير موجود."
            if c["status"] != DRAFT:
                return False, "العقد اتبعت قبل كده ولا يمكن تعديله."
            if not c["buyer_user_id"]:
                return False, "اختر حساب المشتري قبل الإرسال (لازم يكون مسجّل دخول ليوقّع)."
            _expire_stale(conn)
            conflict = _property_conflict(conn, c["property_id"], exclude_contract_id=cid)
            if conflict:
                return False, conflict
            h = compute_hash(c)
            token = secrets.token_urlsafe(16)
            conn.execute(
                "UPDATE contracts SET status = ?, doc_hash = ?, verify_token = ?, sent_at = datetime('now','localtime'), "
                "expires_at = datetime('now','localtime', ?) WHERE id = ?",
                (SENT, h, token, f"+{int(valid_days)} days", cid))
            conn.execute(
                "INSERT INTO contract_signatures (contract_id, signer_user_id, signer_role, signer_name, "
                "doc_hash, signature_image, ip, user_agent) VALUES (?,?,?,?,?,?,?,?)",
                (cid, seller_user["id"], "seller", seller_user["name"], h, img, ip, user_agent[:300]))
            _log(conn, cid, seller_user["id"], "sent", f"وقّعت الشركة. الهاش: {h[:16]}…")
        return True, "تم توقيع العقد وإرساله للمشتري."
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════════
# توقيع المشتري / رفض / إلغاء / نسخة جديدة
# ═══════════════════════════════════════════════════════════════
def sign_as_buyer(cid, buyer_user, signature_image, ip="", user_agent=""):
    """يرجّع (نجح؟, رسالة). بيتحقق من الهاش قبل التوقيع (كشف التلاعب)."""
    img = _check_signature_image(signature_image)
    if not img:
        return False, "التوقيع مطلوب (صورة PNG بحجم مناسب)."
    conn = db.get_conn()
    try:
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            _expire_stale(conn)
            c = _row(conn, cid)
            if not c or c["buyer_user_id"] != buyer_user["id"]:
                return False, "العقد غير موجود."
            if c["status"] == EXPIRED:
                return False, "انتهت صلاحية هذا العقد. اطلب من الشركة إرسال نسخة جديدة."
            if c["status"] != SENT:
                return False, "هذا العقد غير متاح للتوقيع."
            if not hmac.compare_digest(compute_hash(c), c["doc_hash"] or ""):
                _log(conn, cid, buyer_user["id"], "tamper_detected", "الهاش غير مطابق عند التوقيع")
                return False, "تم اكتشاف تغيير في محتوى العقد بعد إرساله. لا يمكن التوقيع."
            conflict = _property_conflict(conn, c["property_id"], exclude_contract_id=cid)
            if conflict:
                return False, conflict
            conn.execute(
                "INSERT INTO contract_signatures (contract_id, signer_user_id, signer_role, signer_name, "
                "doc_hash, signature_image, ip, user_agent) VALUES (?,?,?,?,?,?,?,?)",
                (cid, buyer_user["id"], "buyer", buyer_user["name"], c["doc_hash"], img, ip, user_agent[:300]))
            conn.execute("UPDATE contracts SET status = ?, completed_at = datetime('now','localtime') WHERE id = ?",
                         (COMPLETED, cid))
            if c.get("property_id"):
                conn.execute("UPDATE properties SET status = 'محجوزة' WHERE id = ?", (c["property_id"],))
                db._bump_version(conn)
            _log(conn, cid, buyer_user["id"], "signed_buyer", "اكتمل العقد وتم حجز الوحدة")
        return True, "تم توقيع العقد بنجاح."
    finally:
        conn.close()


def reject_contract(cid, buyer_user, reason):
    reason = " ".join((reason or "").split())[:500]
    if not reason:
        return False, "اكتب سبب الرفض."
    conn = db.get_conn()
    try:
        with conn:
            cur = conn.execute("UPDATE contracts SET status = ?, reject_reason = ? "
                               "WHERE id = ? AND buyer_user_id = ? AND status = ?",
                               (REJECTED, reason, cid, buyer_user["id"], SENT))
            if not cur.rowcount:
                return False, "لا يمكن رفض هذا العقد."
            _log(conn, cid, buyer_user["id"], "rejected", reason)
        return True, "تم رفض العقد وإبلاغ الشركة."
    finally:
        conn.close()


def cancel_contract(cid, company_id, actor_id):
    conn = db.get_conn()
    try:
        with conn:
            cur = conn.execute("UPDATE contracts SET status = ? WHERE id = ? AND company_id = ? AND status IN (?,?)",
                               (CANCELLED, cid, company_id, DRAFT, SENT))
            if cur.rowcount:
                _log(conn, cid, actor_id, "cancelled")
        return cur.rowcount > 0
    finally:
        conn.close()


def revise_contract(cid, company_id, actor_id, **changes):
    """ينشئ نسخة جديدة (مسودة) من عقد مرفوض/مرسل/منتهي، ويلغي القديم. يرجّع (id, code) أو None."""
    conn = db.get_conn()
    try:
        c = _row(conn, cid)
    finally:
        conn.close()
    if not c or c["company_id"] != company_id or c["status"] not in (SENT, REJECTED, EXPIRED):
        return None
    new_id, code = create_draft(
        company_id, actor_id, changes.get("buyer_name", c["buyer_name"]),
        changes.get("price", c["price"]), changes.get("down_payment", c["down_payment"]),
        changes.get("years", c["years"]), changes.get("body_html", c["body_html"]),
        buyer_user_id=c["buyer_user_id"], buyer_phone=c["buyer_phone"], property_id=c["property_id"],
        property_title=c["property_title"], ticket_id=c["ticket_id"], version=c["version"] + 1, parent_id=cid, start_date=c.get("start_date") or None)
    conn = db.get_conn()
    try:
        with conn:
            conn.execute("UPDATE contracts SET status = ? WHERE id = ? AND status IN (?,?,?)",
                         (CANCELLED, cid, SENT, REJECTED, EXPIRED))
            _log(conn, cid, actor_id, "superseded", f"استُبدل بالنسخة {code}")
    finally:
        conn.close()
    return new_id, code


# ═══════════════════════════════════════════════════════════════
# القراءة
# ═══════════════════════════════════════════════════════════════
def list_contracts(company_id=None, buyer_user_id=None):
    """الأحدث أولاً. الشركة تشوف عقودها، والمشتري يشوف المرسلة له (بدون المسودات)."""
    conn = db.get_conn()
    try:
        with conn:
            _expire_stale(conn)
        where, params = [], []
        if company_id is not None:
            where.append("company_id = ?"); params.append(company_id)
        if buyer_user_id is not None:
            where.append("buyer_user_id = ? AND status != ?"); params += [buyer_user_id, DRAFT]
        sql = "SELECT * FROM contracts" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY id DESC"
        return [dict(r) for r in conn.execute(sql, params)]
    finally:
        conn.close()


def get_contract(cid, company_id=None, buyer_user_id=None):
    """يرجّع العقد لو المستخدم له صلاحية عليه (الشركة المالكة أو المشتري)، وإلا None."""
    conn = db.get_conn()
    try:
        with conn:
            _expire_stale(conn)
        c = _row(conn, cid)
    finally:
        conn.close()
    if not c:
        return None
    if company_id is not None and c["company_id"] == company_id:
        return c
    if buyer_user_id is not None and c["buyer_user_id"] == buyer_user_id and c["status"] != DRAFT:
        return c
    return None


def get_signatures(cid):
    conn = db.get_conn()
    try:
        return [dict(r) for r in conn.execute(
            "SELECT * FROM contract_signatures WHERE contract_id = ? ORDER BY id", (cid,))]
    finally:
        conn.close()


def get_events(cid):
    conn = db.get_conn()
    try:
        return [dict(r) for r in conn.execute(
            "SELECT * FROM contract_events WHERE contract_id = ? ORDER BY id", (cid,))]
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════════
# التحقق العلني (صفحة QR): من غير تسجيل دخول، ومن غير كشف بيانات حساسة
# ═══════════════════════════════════════════════════════════════
def verify_contract(code, token):
    """يرجّع dict بنتيجة التحقق، أو None لو الكود/التوكن غلط."""
    conn = db.get_conn()
    try:
        r = conn.execute("SELECT * FROM contracts WHERE code = ?", ((code or "").strip().upper(),)).fetchone()
        if not r or not r["verify_token"] or not hmac.compare_digest(r["verify_token"], token or ""):
            return None
        c = dict(r)
        sigs = [dict(s) for s in conn.execute(
            "SELECT signer_role, signer_name, signed_at, doc_hash FROM contract_signatures "
            "WHERE contract_id = ? ORDER BY id", (c["id"],))]
    finally:
        conn.close()
    intact = bool(c["doc_hash"]) and hmac.compare_digest(compute_hash(c), c["doc_hash"])
    return {"code": c["code"], "status": c["status"], "version": c["version"],
            "intact": intact, "doc_hash": c["doc_hash"], "completed_at": c["completed_at"],
            "signatures": sigs}