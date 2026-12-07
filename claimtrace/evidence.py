import hashlib
import json
import os
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .model import rerank

DATA = Path(__file__).parent / "data"
CASES = {case["id"]: case for case in json.loads((DATA / "cases.json").read_text())}
POLICIES = json.loads((DATA / "policies.json").read_text())
VERSION = hashlib.sha256(
    (DATA / "policies.json").read_bytes() + (DATA / "cases.json").read_bytes() + b"fts-porter-v1"
).hexdigest()


@contextmanager
def connection(path: Path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with connection(path) as db:
        if db.execute("PRAGMA user_version").fetchone()[0] == 0:
            db.executescript((DATA / "001.sql").read_text())
        if db.execute("PRAGMA user_version").fetchone()[0] == 1:
            db.executescript((DATA / "002.sql").read_text())
        db.execute("DELETE FROM policy_search")
        db.execute("DELETE FROM policy")
        for row in POLICIES:
            db.execute("INSERT INTO policy VALUES (:id, :payer, :title, :text)", row)
            db.execute("INSERT INTO policy_search VALUES (:id, :title, :text)", row)


def retrieve(db: sqlite3.Connection, payer: str, query: str, limit: int = 3):
    terms = re.findall(r"[a-zA-Z0-9]+", query)[:24]
    if not terms:
        return []
    expression = " AND ".join(f'"{term}"' for term in terms)
    return [
        dict(row)
        for row in db.execute(
            """SELECT p.id, p.payer, p.title, p.text
               FROM policy_search JOIN policy AS p ON policy_search.id = p.id
               WHERE policy_search MATCH ? AND p.payer = ?
               ORDER BY bm25(policy_search, 0, 4, 1), p.id LIMIT ?""",
            (expression, payer, limit),
        )
    ]


def analyze(db: sqlite3.Connection, case: dict):
    cached = db.execute(
        "SELECT result FROM analysis WHERE case_id=? AND fingerprint=?", (case["id"], VERSION)
    ).fetchone()
    model_enabled = bool(os.getenv("CLAIMTRACE_OPENAI_MODEL") and os.getenv("OPENAI_API_KEY"))
    if cached and not model_enabled:
        return json.loads(cached["result"])
    evidence = rerank(case["reason"], retrieve(db, case["payer"], case["reason"]))
    # Return quotes from the source corpus, with the same IDs used by the audit view.
    result = {
        "case_id": case["id"],
        "outcome": "review_evidence" if evidence else "insufficient_evidence",
        "evidence": evidence,
        "corpus_version": VERSION,
    }
    db.execute(
        """INSERT INTO analysis VALUES (?, ?, ?)
           ON CONFLICT(case_id) DO UPDATE SET fingerprint=excluded.fingerprint, result=excluded.result""",
        (case["id"], VERSION, json.dumps(result)),
    )
    return result
