import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

import httpx


class LocalStorage:
    def __init__(self, root: Path):
        self.root = root
        (root / "documents").mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS review_cases (
                    id TEXT PRIMARY KEY, owner TEXT NOT NULL, row_version INTEGER NOT NULL,
                    payload TEXT NOT NULL
                )
            """)

    def connect(self):
        return sqlite3.connect(self.root / "onboarding.sqlite3", timeout=10)

    def create(self, case):
        with closing(self.connect()) as db, db:
            db.execute("INSERT INTO review_cases VALUES (?, ?, ?, ?)",
                       (case["id"], case["owner"], case["row_version"], json.dumps(case)))

    def get(self, case_id):
        with closing(self.connect()) as db:
            row = db.execute("SELECT payload FROM review_cases WHERE id = ?", (case_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def list(self, owner):
        with closing(self.connect()) as db:
            rows = db.execute("SELECT payload FROM review_cases WHERE owner = ? LIMIT 100", (owner,)).fetchall()
        return [json.loads(row[0]) for row in rows]

    def save(self, case):
        previous = case["row_version"]
        updated = {**case, "row_version": previous + 1}
        with closing(self.connect()) as db, db:
            result = db.execute(
                "UPDATE review_cases SET payload = ?, row_version = ? WHERE id = ? AND row_version = ?",
                (json.dumps(updated), previous + 1, case["id"], previous),
            )
        return updated if result.rowcount else None

    def put_file(self, name, data):
        (self.root / "documents" / name).write_bytes(data)

    def get_file(self, name):
        return (self.root / "documents" / name).read_bytes()


class SupabaseStorage:
    def __init__(self, url, key):
        if httpx.URL(url).scheme != "https":
            raise ValueError("SUPABASE_URL must use HTTPS.")
        headers = {"apikey": key}
        if not key.startswith("sb_secret_"):
            headers["Authorization"] = f"Bearer {key}"
        self.client = httpx.Client(
            base_url=url.rstrip("/"), timeout=12,
            headers=headers,
        )

    def rest(self, method, **kwargs):
        response = self.client.request(method, "/rest/v1/review_cases", **kwargs)
        response.raise_for_status()
        return response.json() if response.content else None

    def create(self, case):
        self.rest("POST", json={
            "id": case["id"], "owner": case["owner"],
            "row_version": case["row_version"], "payload": case,
        })

    def get(self, case_id):
        rows = self.rest("GET", params={"id": f"eq.{case_id}", "select": "payload"})
        return rows[0]["payload"] if rows else None

    def list(self, owner):
        rows = self.rest("GET", params={"owner": f"eq.{owner}", "select": "payload", "limit": 100})
        return [row["payload"] for row in rows]

    def save(self, case):
        previous = case["row_version"]
        updated = {**case, "row_version": previous + 1}
        rows = self.rest(
            "PATCH", params={"id": f"eq.{case['id']}", "row_version": f"eq.{previous}"},
            headers={"Prefer": "return=representation"}, json={
                "row_version": previous + 1, "payload": updated,
            },
        )
        return updated if rows else None

    def put_file(self, name, data):
        response = self.client.post(f"/storage/v1/object/review-documents/{name}",
                                    headers={"Content-Type": "application/pdf"}, content=data)
        response.raise_for_status()

    def get_file(self, name):
        response = self.client.get(f"/storage/v1/object/authenticated/review-documents/{name}")
        response.raise_for_status()
        return response.content


def configured_storage():
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if url and key:
        return SupabaseStorage(url, key)
    if url or key:
        raise RuntimeError("Configure SUPABASE_URL and a server-side Supabase key.")
    return LocalStorage(Path(os.getenv("REVIEW_DATA_DIR", ".data")))
