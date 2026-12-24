PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS users (
 id INTEGER PRIMARY KEY, username TEXT UNIQUE, password_hash TEXT,
 admin INTEGER NOT NULL DEFAULT 0 CHECK(admin IN (0,1))
);
CREATE TABLE IF NOT EXISTS trains (
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, origin TEXT NOT NULL,
 destination TEXT NOT NULL, departure TEXT NOT NULL, duration INTEGER NOT NULL,
 fare INTEGER NOT NULL, capacity INTEGER NOT NULL CHECK(capacity>0)
);
CREATE TABLE IF NOT EXISTS tickets (
 id INTEGER PRIMARY KEY, pnr TEXT NOT NULL UNIQUE,
 owner INTEGER NOT NULL REFERENCES users(id),
 train INTEGER NOT NULL REFERENCES trains(id), day TEXT NOT NULL,
 seat INTEGER, status TEXT NOT NULL CHECK(status IN ('Confirmed','Waiting','Cancelled')),
 CHECK((status='Confirmed')=(seat IS NOT NULL)),
 UNIQUE(train,day,seat)
);
CREATE INDEX IF NOT EXISTS queue ON tickets(train,day,status,id);
CREATE INDEX IF NOT EXISTS history ON tickets(owner,id);
CREATE UNIQUE INDEX IF NOT EXISTS active ON tickets(owner,train,day) WHERE status!='Cancelled';
