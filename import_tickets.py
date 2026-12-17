"""ينقل تذاكر data/tickets.json القديمة لقاعدة البيانات.
آمن لو اتشغّل أكتر من مرة (بيتخطى التذاكر الموجودة).
الاستخدام: python import_tickets.py
"""
from pathlib import Path

import db

JSON_FILE = Path(__file__).resolve().parent / "data" / "tickets.json"


def main():
    if not db.DB_FILE.exists():
        print("قاعدة البيانات غير موجودة. شغّل الأول: python migrate.py")
        return
    if not JSON_FILE.exists():
        print(f"الملف مش موجود: {JSON_FILE}")
        return

    db.init_tickets_table()
    imported, skipped = db.import_tickets_from_json(JSON_FILE)
    print(f"تم نقل {imported} تذكرة، وتخطّي {skipped} (موجودة قبل كده).")

    if imported:
        done = JSON_FILE.with_name("tickets.imported.json")
        JSON_FILE.rename(done)
        print(f"اتغيّر اسم الملف القديم إلى {done.name} عشان ما يتنقلش تاني.")


if __name__ == "__main__":
    main()