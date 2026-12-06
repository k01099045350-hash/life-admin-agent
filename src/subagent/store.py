"""SQLite 저장소. 데이터 변경은 승인된 행동(apply_*)으로만 일어난다."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .models import Subscription

_COLUMNS = [
    "id", "service_name", "category", "amount", "currency", "amount_krw", "billing_cycle",
    "next_billing_date", "is_free_trial", "trial_end_date", "payment_method", "source_type",
    "source_excerpt", "usage_level", "status",
]


class Store:
    def __init__(self, path: str = ":memory:"):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS subscriptions (
                id TEXT PRIMARY KEY, service_name TEXT NOT NULL, category TEXT, amount REAL,
                currency TEXT, amount_krw INTEGER, billing_cycle TEXT, next_billing_date TEXT,
                is_free_trial INTEGER, trial_end_date TEXT, payment_method TEXT, source_type TEXT,
                source_excerpt TEXT, usage_level TEXT, status TEXT)"""
        )
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS history (ts TEXT DEFAULT CURRENT_TIMESTAMP, action TEXT, detail TEXT)"
        )
        self.conn.commit()

    # ---- 조회 ----
    def list(self, include_cancelled: bool = False) -> list[Subscription]:
        q = "SELECT * FROM subscriptions"
        if not include_cancelled:
            q += " WHERE status != 'cancelled'"
        rows = self.conn.execute(q + " ORDER BY id").fetchall()
        return [self._row_to_sub(r) for r in rows]

    def get(self, sub_id: str) -> Subscription | None:
        r = self.conn.execute("SELECT * FROM subscriptions WHERE id=?", (sub_id,)).fetchone()
        return self._row_to_sub(r) if r else None

    def is_empty(self) -> bool:
        return self.conn.execute("SELECT COUNT(*) FROM subscriptions").fetchone()[0] == 0

    # ---- 승인 후 반영 ----
    def apply_add(self, sub: Subscription) -> Subscription:
        if sub.id is None:
            sub.id = self._next_id()
        values = [self._to_db(sub, c) for c in _COLUMNS]
        self.conn.execute(
            f"INSERT INTO subscriptions ({','.join(_COLUMNS)}) VALUES ({','.join('?' * len(_COLUMNS))})",
            values,
        )
        self._log("add", sub.to_dict())
        self.conn.commit()
        return sub

    def apply_update(self, sub_id: str, changes: dict) -> Subscription:
        allowed = {k: v for k, v in changes.items() if k in _COLUMNS and k != "id"}
        if not allowed or self.get(sub_id) is None:
            raise ValueError(f"수정할 수 없음: {sub_id}")
        sets = ", ".join(f"{k}=?" for k in allowed)
        vals = [int(v) if isinstance(v, bool) else v for v in allowed.values()]
        self.conn.execute(f"UPDATE subscriptions SET {sets} WHERE id=?", [*vals, sub_id])
        self._log("update", {"id": sub_id, **allowed})
        self.conn.commit()
        return self.get(sub_id)

    def apply_cancel(self, sub_id: str) -> Subscription:
        return self.apply_update(sub_id, {"status": "cancelled"})

    def history(self) -> list[dict]:
        return [dict(r) for r in self.conn.execute("SELECT * FROM history ORDER BY rowid")]

    # ---- 내부 ----
    def _next_id(self) -> str:
        n = self.conn.execute("SELECT COUNT(*) FROM subscriptions").fetchone()[0] + 1
        while self.get(f"sub_{n:03d}"):
            n += 1
        return f"sub_{n:03d}"

    def _log(self, action: str, detail: dict) -> None:
        self.conn.execute(
            "INSERT INTO history (action, detail) VALUES (?, ?)",
            (action, json.dumps(detail, ensure_ascii=False)),
        )

    @staticmethod
    def _to_db(sub: Subscription, col: str):
        v = getattr(sub, col)
        return int(v) if isinstance(v, bool) else v

    @staticmethod
    def _row_to_sub(r: sqlite3.Row) -> Subscription:
        d = dict(r)
        d["is_free_trial"] = bool(d["is_free_trial"])
        return Subscription(**d)
