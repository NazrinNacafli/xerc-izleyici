"""Xərcləri, büdcələri və göndərilmiş hesabat aylarını SQLite-da saxlayır."""

from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3


class Storage:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS expenses (
                    id INTEGER PRIMARY KEY,
                    chat_id INTEGER NOT NULL,
                    message_id INTEGER NOT NULL,
                    amount INTEGER NOT NULL CHECK (amount > 0),
                    category TEXT NOT NULL,
                    note TEXT NOT NULL,
                    day TEXT NOT NULL,
                    deleted INTEGER NOT NULL DEFAULT 0,
                    UNIQUE (chat_id, message_id)
                );
                CREATE INDEX IF NOT EXISTS expenses_chat_day
                    ON expenses (chat_id, day);
                CREATE TABLE IF NOT EXISTS sent_reports (
                    chat_id INTEGER NOT NULL,
                    month TEXT NOT NULL,
                    PRIMARY KEY (chat_id, month)
                );
                CREATE TABLE IF NOT EXISTS monthly_budgets (
                    chat_id INTEGER NOT NULL,
                    month TEXT NOT NULL,
                    amount INTEGER NOT NULL CHECK (amount > 0),
                    PRIMARY KEY (chat_id, month)
                );
            """)

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            yield db

    def add(self, chat_id, message_id, amount, category, note, day):
        with self.connect() as db:
            db.execute("""
                INSERT INTO expenses (chat_id, message_id, amount, category, note, day)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT (chat_id, message_id) DO NOTHING
            """, (chat_id, message_id, amount, category, note, day))
            return db.execute("""
                SELECT id FROM expenses WHERE chat_id = ? AND message_id = ?
            """, (chat_id, message_id)).fetchone()[0]

    def delete(self, chat_id, expense_id):
        with self.connect() as db:
            result = db.execute("""
                UPDATE expenses SET deleted = 1
                WHERE chat_id = ? AND id = ? AND deleted = 0
            """, (chat_id, expense_id))
            return result.rowcount == 1

    def totals(self, chat_id, start, end):
        with self.connect() as db:
            return db.execute("""
                SELECT category, SUM(amount), COUNT(*)
                FROM expenses
                WHERE chat_id = ? AND deleted = 0 AND day >= ? AND day < ?
                GROUP BY category
                ORDER BY SUM(amount) DESC, category
            """, (chat_id, start, end)).fetchall()

    def today(self, chat_id, day):
        with self.connect() as db:
            return db.execute("""
                SELECT id, amount, category, note
                FROM expenses WHERE chat_id = ? AND day = ? AND deleted = 0
                ORDER BY id DESC LIMIT 10
            """, (chat_id, day)).fetchall()

    def recent(self, chat_id):
        with self.connect() as db:
            return db.execute("""
                SELECT day, id, amount, category, note
                FROM expenses WHERE chat_id = ? AND deleted = 0
                ORDER BY day DESC, id DESC LIMIT 10
            """, (chat_id,)).fetchall()

    def set_budget(self, chat_id, month, amount):
        with self.connect() as db:
            db.execute("""
                INSERT INTO monthly_budgets (chat_id, month, amount)
                VALUES (?, ?, ?)
                ON CONFLICT (chat_id, month) DO UPDATE SET amount = excluded.amount
            """, (chat_id, month, amount))

    def budget(self, chat_id, month):
        with self.connect() as db:
            row = db.execute("""
                SELECT amount FROM monthly_budgets WHERE chat_id = ? AND month = ?
            """, (chat_id, month)).fetchone()
        return row[0] if row else None

    def pending_months(self, chat_id, before):
        with self.connect() as db:
            rows = db.execute("""
                SELECT DISTINCT substr(day, 1, 7) AS expense_month
                FROM expenses
                WHERE chat_id = ? AND deleted = 0 AND day < ?
                    AND NOT EXISTS (
                        SELECT 1 FROM sent_reports
                        WHERE chat_id = ? AND month = substr(expenses.day, 1, 7)
                    )
                ORDER BY expense_month
            """, (chat_id, before, chat_id)).fetchall()
        return [month for (month,) in rows]

    def mark_sent(self, chat_id, month):
        with self.connect() as db:
            db.execute("""
                INSERT INTO sent_reports (chat_id, month) VALUES (?, ?)
                ON CONFLICT (chat_id, month) DO NOTHING
            """, (chat_id, month))
