import sqlite3
from datetime import datetime

# اتصال بقاعدة البيانات
conn = sqlite3.connect("data.db", check_same_thread=False)
c = conn.cursor()

# =========================
# جدول الرسائل
# =========================
c.execute("""
CREATE TABLE IF NOT EXISTS messages(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    enc_type TEXT,
    original TEXT,
    encrypted TEXT UNIQUE,
    created_at TEXT,
    expire_at TEXT
)
""")

# =========================
# جدول محاولات فك التشفير
# =========================
c.execute("""
CREATE TABLE IF NOT EXISTS attempts(
    user_id INTEGER PRIMARY KEY,
    count INTEGER,
    blocked_until TEXT
)
""")

conn.commit()

# =========================
# حفظ رسالة
# =========================
def save_message(uid, enc_type, original, encrypted, expire_at):
    c.execute(
        """
        INSERT INTO messages
        (user_id, enc_type, original, encrypted, created_at, expire_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            uid,
            enc_type,
            original,
            encrypted,
            datetime.now().isoformat(),
            expire_at
        )
    )
    conn.commit()


# =========================
# جلب رسالة بالنص المشفر
# =========================
def get_message_by_encrypted(encrypted):
    return c.execute(
        "SELECT * FROM messages WHERE encrypted=?",
        (encrypted,)
    ).fetchone()


# =========================
# محاولات فك التشفير
# =========================
def clear_attempts(uid):
    c.execute("DELETE FROM attempts WHERE user_id=?", (uid,))
    conn.commit()


def get_attempts(uid):
    return c.execute(
        "SELECT count, blocked_until FROM attempts WHERE user_id=?",
        (uid,)
    ).fetchone()


def fail_attempt(uid, max_attempts=3, block_minutes=10):
    row = get_attempts(uid)
    now = datetime.now()

    if not row:
        c.execute(
            "INSERT INTO attempts(user_id, count, blocked_until) VALUES(?,?,?)",
            (uid, 1, None)
        )
    else:
        count, blocked_until = row
        count += 1

        if count >= max_attempts:
            blocked_until = (
                now.replace(microsecond=0)
                .isoformat()
            )
            blocked_until = (
                now + timedelta(minutes=block_minutes)
            ).isoformat()

            c.execute(
                "UPDATE attempts SET count=?, blocked_until=? WHERE user_id=?",
                (count, blocked_until, uid)
            )
        else:
            c.execute(
                "UPDATE attempts SET count=? WHERE user_id=?",
                (count, uid)
            )

    conn.commit()


def check_block(uid):
    row = get_attempts(uid)
    if not row:
        return False

    count, blocked_until = row
    if not blocked_until:
        return False

    return datetime.now() < datetime.fromisoformat(blocked_until)
