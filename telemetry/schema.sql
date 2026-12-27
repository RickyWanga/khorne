-- One line for each version that an installation was opened with. `new` is 1 for its first one.
CREATE TABLE IF NOT EXISTS pings (
    id TEXT NOT NULL,
    version TEXT NOT NULL,
    os TEXT NOT NULL,
    day TEXT NOT NULL,
    new INTEGER NOT NULL,
    PRIMARY KEY (id, version)
);
