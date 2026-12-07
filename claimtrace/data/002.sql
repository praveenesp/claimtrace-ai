BEGIN IMMEDIATE;
ALTER TABLE audit ADD COLUMN evidence_snapshot TEXT;
PRAGMA user_version=2;
COMMIT;
