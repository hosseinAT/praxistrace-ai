PRAGMA journal_mode = WAL;
CREATE TABLE IF NOT EXISTS tickets(
    id INTEGER PRIMARY KEY,
    event_id TEXT UNIQUE NOT NULL,
    code TEXT NOT NULL,
    title TEXT NOT NULL,
    team TEXT NOT NULL,
    priority TEXT CHECK(priority IN ('P1','P2','P3')) NOT NULL,
    status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','review','approved','returned','closed')),
    version INTEGER DEFAULT 1 NOT NULL,
    evidence TEXT NOT NULL DEFAULT '[]',
    created INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS events(
    ticket_id INTEGER REFERENCES tickets(id) ON DELETE CASCADE,
    version INTEGER NOT NULL,
    actor_role TEXT NOT NULL,
    action TEXT NOT NULL,
    reason TEXT,
    evidence TEXT NOT NULL,
    created INTEGER NOT NULL,
    PRIMARY KEY(ticket_id, version)
);
CREATE TABLE IF NOT EXISTS traces(
    id TEXT PRIMARY KEY,
    role TEXT NOT NULL,
    status TEXT NOT NULL,
    elapsed_ms REAL NOT NULL,
    sources TEXT NOT NULL,
    mode TEXT NOT NULL,
    created INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS feedback(
    trace_id TEXT PRIMARY KEY REFERENCES traces(id) ON DELETE CASCADE,
    rating TEXT NOT NULL CHECK(rating IN ('helpful','wrong_source','incomplete'))
);
CREATE INDEX IF NOT EXISTS by_status ON tickets(status,priority);
CREATE INDEX IF NOT EXISTS by_age ON traces(created);
PRAGMA user_version=1;
