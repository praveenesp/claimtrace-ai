CREATE TABLE IF NOT EXISTS policy (
    id TEXT PRIMARY KEY, payer TEXT NOT NULL, title TEXT NOT NULL, text TEXT NOT NULL
);
CREATE VIRTUAL TABLE IF NOT EXISTS policy_search USING fts5(id UNINDEXED, title, text, tokenize='porter unicode61');
CREATE TABLE IF NOT EXISTS analysis (
    case_id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, result TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY, case_id TEXT NOT NULL, reviewer TEXT NOT NULL,
    disposition TEXT NOT NULL, note TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
PRAGMA user_version=1;
