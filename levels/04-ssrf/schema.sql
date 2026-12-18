-- Tables owned by level 4.
--
-- The core's four tables stay core-owned: this level adds rows to them through
-- the friendly keys in `db.apply_seed` and declares everything else here, beside
-- the routes that read it. Deleting the level's directory deletes the tables it
-- would have created, which is what CONTRACT.md §7 asks for.

-- The notification endpoint each customer has configured. Support cannot debug
-- a customer's webhook without knowing where it points, and the customer is the
-- one who told the estate, so the estate holds it.
CREATE TABLE IF NOT EXISTS notification_endpoints (
    customer_id INTEGER PRIMARY KEY REFERENCES customers (id),
    endpoint    TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

-- What the tester has checked, for whom, and what came back.
--
-- Written as operational history: it exists so that the next agent does not
-- repeat the last agent's work. `checked_by` is the account that ran the check,
-- which is the column the screen does not read.
CREATE TABLE IF NOT EXISTS integration_checks (
    id          INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers (id),
    endpoint    TEXT NOT NULL,
    outcome     TEXT NOT NULL,
    detail      TEXT NOT NULL,
    checked_by  INTEGER REFERENCES users (id),
    checked_at  TEXT NOT NULL
);
