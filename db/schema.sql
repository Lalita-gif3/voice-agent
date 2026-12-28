-- PostgreSQL schema: the system of record for the repair-visit agent.
-- Everything here is relational and must stay consistent, which is why it lives in Postgres.

CREATE EXTENSION IF NOT EXISTS btree_gist;   -- lets a GiST index compare plain "=" columns

DROP TABLE IF EXISTS final_schedule, call_responses, waiting_list, visits,
                     time_slots, technicians, customers CASCADE;

CREATE TABLE customers (
    id            SERIAL PRIMARY KEY,
    name          TEXT NOT NULL,
    phone         TEXT NOT NULL UNIQUE,            -- mock numbers only
    address       TEXT,
    landmark      TEXT,
    language_pref TEXT NOT NULL DEFAULT 'en' CHECK (language_pref IN ('en','hi','hinglish')),
    do_not_call   BOOLEAN NOT NULL DEFAULT FALSE   -- hard opt-out, checked before every call
);

CREATE TABLE technicians (
    id          SERIAL PRIMARY KEY,
    name        TEXT NOT NULL,
    skills      TEXT[] NOT NULL DEFAULT '{}',
    shift_start TIME NOT NULL,
    shift_end   TIME NOT NULL,
    active      BOOLEAN NOT NULL DEFAULT TRUE
);

-- The four bookable windows each day (1pm-2pm is lunch, so no slot there).
CREATE TABLE time_slots (
    code       TEXT PRIMARY KEY,                   -- e.g. '09:00-11:00'
    start_time TIME NOT NULL,
    end_time   TIME NOT NULL
);

CREATE TABLE visits (
    id             SERIAL PRIMARY KEY,
    customer_id    INT NOT NULL REFERENCES customers(id),
    appliance_type TEXT NOT NULL,
    issue_summary  TEXT,
    scheduled_date DATE NOT NULL,
    time_slot      TEXT REFERENCES time_slots(code),
    status         TEXT NOT NULL DEFAULT 'booked' CHECK (status IN (
        'booked','confirmed','cancelled','rescheduled','pending_clarification',
        'urgent_safety','awaiting_quote','do_not_call','no_answer')),
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE waiting_list (
    id             SERIAL PRIMARY KEY,
    customer_id    INT NOT NULL REFERENCES customers(id),
    appliance_type TEXT NOT NULL,
    issue_summary  TEXT,
    preferred_slot TEXT REFERENCES time_slots(code),   -- NULL = any slot
    priority_rank  INT NOT NULL UNIQUE,                -- 1 = served first
    status         TEXT NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting','booked','removed'))
);

-- Every answer from every call attempt, including silence and wrong keys.
CREATE TABLE call_responses (
    id           SERIAL PRIMARY KEY,
    visit_id     INT NOT NULL REFERENCES visits(id),
    call_id      TEXT NOT NULL,                        -- also the LangGraph thread_id
    attempt_no   INT NOT NULL DEFAULT 1,
    dtmf_key     TEXT,                                 -- '1','2','3','7',... or NULL
    call_status  TEXT NOT NULL CHECK (call_status IN (
        'answered','no_answer','invalid_key','opted_out','completed')),
    raw_response TEXT,                                 -- any spoken/typed words
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- The final technician schedule.
CREATE TABLE final_schedule (
    id             SERIAL PRIMARY KEY,
    visit_id       INT NOT NULL REFERENCES visits(id),
    technician_id  INT NOT NULL REFERENCES technicians(id),
    slot_range     TSRANGE NOT NULL,                   -- [start, end) on a real date
    booking_status TEXT NOT NULL DEFAULT 'confirmed' CHECK (booking_status IN ('confirmed','cancelled')),
    source         TEXT NOT NULL DEFAULT 'original' CHECK (source IN ('original','waitlist_backfill','rescheduled')),
    reason         TEXT,                               -- one-line reason for this decision
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- THE double-booking guard: the database refuses two confirmed rows for the
    -- same technician whose time ranges overlap. App code cannot bypass this.
    CONSTRAINT no_double_booking
        EXCLUDE USING gist (technician_id WITH =, slot_range WITH &&)
        WHERE (booking_status = 'confirmed')
);

-- A visit can hold only one active booking at a time.
CREATE UNIQUE INDEX one_active_booking_per_visit
    ON final_schedule (visit_id) WHERE booking_status = 'confirmed';

CREATE INDEX idx_call_responses_visit ON call_responses (visit_id);
CREATE INDEX idx_visits_date ON visits (scheduled_date);
