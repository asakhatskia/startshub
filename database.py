import sqlite3
import os
import time

# ================== DB INIT ==================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "bot.db")

conn = sqlite3.connect(DB_PATH, check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER UNIQUE,
    username TEXT,
    referred_by INTEGER,
    pending_referrer INTEGER,
    referrals_count INTEGER DEFAULT 0,
    stars_balance INTEGER DEFAULT 0
)
""")
conn.commit()

print("DATABASE.PY EXECUTED, DB_PATH =", DB_PATH)

# ================== USERS ==================

def get_all_user_ids():
    cursor.execute("SELECT telegram_id FROM users")
    return [row[0] for row in cursor.fetchall()]


def get_last_click_ts(user_id: int) -> int:
    cursor.execute(
        "SELECT last_click_ts FROM users WHERE telegram_id = ?",
        (user_id,)
    )
    row = cursor.fetchone()
    return row[0] if row and row[0] else 0


def update_last_click_ts(user_id: int):
    cursor.execute(
        "UPDATE users SET last_click_ts = ? WHERE telegram_id = ?",
        (int(time.time()), user_id)
    )
    conn.commit()


def add_stars(user_id: int, amount: float):
    cursor.execute(
        "UPDATE users SET stars_balance = stars_balance + ? WHERE telegram_id = ?",
        (amount, user_id)
    )
    conn.commit()

def get_user(telegram_id: int):
    cursor.execute(
        "SELECT * FROM users WHERE telegram_id = ?",
        (telegram_id,)
    )
    return cursor.fetchone()


def add_user(telegram_id: int, username: str):
    cursor.execute(
        """
        INSERT OR IGNORE INTO users (telegram_id, username)
        VALUES (?, ?)
        """,
        (telegram_id, username)
    )
    conn.commit()


# ================== REFERRALS ==================

def mark_passed_check(telegram_id: int):
    cursor.execute(
        "UPDATE users SET passed_check = 1 WHERE telegram_id = ?",
        (telegram_id,)
    )
    conn.commit()


def get_total_users() -> int:
    cursor.execute("SELECT COUNT(*) FROM users")
    return cursor.fetchone()[0]


def get_passed_users() -> int:
    cursor.execute("SELECT COUNT(*) FROM users WHERE passed_check = 1")
    return cursor.fetchone()[0]

def set_pending_referrer(user_id: int, referrer_id: int):
    cursor.execute(
        """
        UPDATE users
        SET pending_referrer = ?
        WHERE telegram_id = ?
        """,
        (referrer_id, user_id)
    )
    conn.commit()


def finalize_referral(user_id: int, stars_per_referral: int = 2):
    """
    Подтверждает реферала и начисляет звёзды
    """
    cursor.execute(
        """
        SELECT pending_referrer
        FROM users
        WHERE telegram_id = ?
        """,
        (user_id,)
    )
    row = cursor.fetchone()

    if not row or not row[0]:
        return

    referrer_id = row[0]

    # фиксируем реферала
    cursor.execute(
        """
        UPDATE users
        SET referred_by = ?, pending_referrer = NULL
        WHERE telegram_id = ?
        """,
        (referrer_id, user_id)
    )

    # увеличиваем счётчик
    cursor.execute(
        """
        UPDATE users
        SET referrals_count = referrals_count + 1
        WHERE telegram_id = ?
        """,
        (referrer_id,)
    )

    # начисляем звёзды
    cursor.execute(
        """
        UPDATE users
        SET stars_balance = stars_balance + ?
        WHERE telegram_id = ?
        """,
        (stars_per_referral, referrer_id)
    )

    conn.commit()


def get_referrals_count(telegram_id: int) -> int:
    cursor.execute(
        """
        SELECT referrals_count
        FROM users
        WHERE telegram_id = ?
        """,
        (telegram_id,)
    )
    row = cursor.fetchone()
    return row[0] if row else 0


# ================== STARS ==================

def get_stars(telegram_id: int) -> int:
    cursor.execute(
        """
        SELECT stars_balance
        FROM users
        WHERE telegram_id = ?
        """,
        (telegram_id,)
    )
    row = cursor.fetchone()
    return row[0] if row else 0


def add_stars(telegram_id: int, amount: int):
    cursor.execute(
        """
        UPDATE users
        SET stars_balance = stars_balance + ?
        WHERE telegram_id = ?
        """,
        (amount, telegram_id)
    )
    conn.commit()


def remove_stars(telegram_id: int, amount: int) -> bool:
    """
    Списывает звёзды.
    Возвращает True если успешно, False если недостаточно баланса.
    """
    cursor.execute(
        "SELECT stars_balance FROM users WHERE telegram_id = ?",
        (telegram_id,)
    )
    row = cursor.fetchone()

    if not row or row[0] < amount:
        return False

    cursor.execute(
        """
        UPDATE users
        SET stars_balance = stars_balance - ?
        WHERE telegram_id = ?
        """,
        (amount, telegram_id)
    )
    conn.commit()
    return True
