import sqlite3
from pathlib import Path

# 資料庫檔案放在跟這支程式同一個資料夾
DB_PATH = Path(__file__).parent / "expenses.db"

# 每筆紀錄的種類：支出或收入
KINDS = ("expense", "income")


def init_db():
    """建立資料表；舊的資料庫沒有 kind 欄位的話，自動補上"""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            date     TEXT    NOT NULL,
            category TEXT    NOT NULL,
            item     TEXT    NOT NULL,
            amount   INTEGER NOT NULL CHECK (amount > 0),
            kind     TEXT    NOT NULL DEFAULT 'expense'
                             CHECK (kind IN ('expense', 'income'))
        )
    """)

    # 資料庫遷移（migration）：舊版的表沒有 kind 欄位，就幫它加上
    columns = [row[1] for row in conn.execute("PRAGMA table_info(expenses)")]
    if "kind" not in columns:
        conn.execute("""
            ALTER TABLE expenses ADD COLUMN
            kind TEXT NOT NULL DEFAULT 'expense'
                 CHECK (kind IN ('expense', 'income'))
        """)

    conn.commit()
    conn.close()


def add_expense(date, category, item, amount, kind="expense"):
    """新增一筆紀錄（預設是支出）"""
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "INSERT INTO expenses (date, category, item, amount, kind) VALUES (?, ?, ?, ?, ?)",
        (date, category, item, amount, kind),
    )
    conn.commit()
    conn.close()


def get_expense(expense_id):
    """取出單筆紀錄，找不到回傳 None"""
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute(
        "SELECT id, date, category, item, amount, kind FROM expenses WHERE id = ?",
        (expense_id,),
    ).fetchone()
    conn.close()
    return row


def list_expenses(month=None):
    """取出紀錄（收入、支出都有），新的排前面；有給 month 就只取那個月"""
    conn = sqlite3.connect(DB_PATH)
    if month:
        rows = conn.execute(
            "SELECT id, date, category, item, amount, kind FROM expenses "
            "WHERE date LIKE ? ORDER BY date DESC, id DESC",
            (f"{month}-%",),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id, date, category, item, amount, kind FROM expenses "
            "ORDER BY date DESC, id DESC"
        ).fetchall()
    conn.close()
    return rows


def get_category_totals(month=None, kind="expense"):
    """某一種類（預設支出）各分類的總金額，金額大的排前面"""
    conn = sqlite3.connect(DB_PATH)
    if month:
        rows = conn.execute(
            "SELECT category, SUM(amount) AS total FROM expenses "
            "WHERE kind = ? AND date LIKE ? GROUP BY category ORDER BY total DESC",
            (kind, f"{month}-%"),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT category, SUM(amount) AS total FROM expenses "
            "WHERE kind = ? GROUP BY category ORDER BY total DESC",
            (kind,),
        ).fetchall()
    conn.close()
    return rows


def get_month_summary(month):
    """某個月的總收入和總支出，回傳 (收入, 支出)"""
    conn = sqlite3.connect(DB_PATH)
    income, expense = conn.execute(
        """
        SELECT
            COALESCE(SUM(CASE WHEN kind = 'income'  THEN amount END), 0),
            COALESCE(SUM(CASE WHEN kind = 'expense' THEN amount END), 0)
        FROM expenses
        WHERE date LIKE ?
        """,
        (f"{month}-%",),
    ).fetchone()
    conn.close()
    return income, expense


def update_expense(expense_id, date, category, item, amount, kind=None):
    """修改一筆紀錄；kind 沒給就維持原本的種類"""
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "UPDATE expenses SET date = ?, category = ?, item = ?, amount = ?, "
        "kind = COALESCE(?, kind) WHERE id = ?",
        (date, category, item, amount, kind, expense_id),
    )
    conn.commit()
    conn.close()


def delete_expense(expense_id):
    """刪除指定編號的紀錄，回傳是否真的有刪到"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
    conn.commit()
    deleted = cursor.rowcount > 0
    conn.close()
    return deleted
