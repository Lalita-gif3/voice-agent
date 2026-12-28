"""PostgreSQL access: customers, visits, call responses and the technician schedule.

All scheduling changes happen inside ONE transaction. Double-booking is prevented by the
database itself (the `no_double_booking` exclusion constraint in db/schema.sql); the code
below simply catches ExclusionViolation and tries another technician.
"""
from typing import Optional

import psycopg
from psycopg.errors import ExclusionViolation
from psycopg.rows import dict_row

from app.config import POSTGRES_DSN, ROOT


def connect() -> psycopg.Connection:
    return psycopg.connect(POSTGRES_DSN, row_factory=dict_row)


def reseed() -> None:
    """Reload the mock data (db/seed.sql). Used by the simulator before each test case."""
    sql = (ROOT / "db" / "seed.sql").read_text(encoding="utf-8")
    with connect() as c:
        c.execute(sql)


# ---------------------------------------------------------------- reads
def get_visit_context(visit_id: int) -> dict:
    with connect() as c:
        row = c.execute(
            """SELECT v.id AS visit_id, v.customer_id, v.appliance_type, v.issue_summary,
                      v.scheduled_date::text AS scheduled_date, v.time_slot, v.status,
                      cu.name AS customer_name, cu.landmark, cu.language_pref, cu.do_not_call,
                      fs.technician_id, t.name AS technician_name
               FROM visits v
               JOIN customers cu ON cu.id = v.customer_id
               LEFT JOIN final_schedule fs ON fs.visit_id = v.id AND fs.booking_status = 'confirmed'
               LEFT JOIN technicians t ON t.id = fs.technician_id
               WHERE v.id = %s""", (visit_id,)).fetchone()
    if row is None:
        raise ValueError(f"visit {visit_id} not found")
    return row


def slot_codes(cur) -> list[str]:
    return [r["code"] for r in cur.execute("SELECT code FROM time_slots ORDER BY start_time").fetchall()]


def free_technicians(cur, date: str, slot: str, exclude_visit: Optional[int] = None) -> list[dict]:
    """Technicians with no confirmed booking overlapping `slot` on `date`."""
    return cur.execute(
        """SELECT t.id, t.name FROM technicians t
           JOIN time_slots s ON s.code = %(slot)s
           WHERE t.active AND NOT EXISTS (
               SELECT 1 FROM final_schedule fs
               WHERE fs.technician_id = t.id AND fs.booking_status = 'confirmed'
                 AND (%(ex)s::int IS NULL OR fs.visit_id <> %(ex)s::int)
                 AND fs.slot_range && tsrange(%(d)s::date + s.start_time, %(d)s::date + s.end_time))
           ORDER BY t.id""",
        {"slot": slot, "d": date, "ex": exclude_visit}).fetchall()


def nearest_free_slot(date: str, wanted: str, exclude_visit: Optional[int] = None,
                      current: Optional[str] = None) -> Optional[str]:
    """Free slot closest in time to `wanted`, other than the full one and the customer's current one
    (ties go to the earlier slot)."""
    with connect() as c, c.cursor() as cur:
        codes = slot_codes(cur)
        w = codes.index(wanted)
        for code in sorted(codes, key=lambda x: (abs(codes.index(x) - w), codes.index(x))):
            if code not in (wanted, current) and free_technicians(cur, date, code, exclude_visit):
                return code
    return None


# ---------------------------------------------------------------- simple writes
def log_call_response(visit_id: int, call_id: str, attempt_no: int, dtmf_key: Optional[str],
                      call_status: str, raw_response: Optional[str]) -> None:
    with connect() as c:
        c.execute(
            """INSERT INTO call_responses (visit_id, call_id, attempt_no, dtmf_key, call_status, raw_response)
               VALUES (%s,%s,%s,%s,%s,%s)""",
            (visit_id, call_id, attempt_no, dtmf_key, call_status, raw_response))


def set_visit_status(visit_id: int, status: str) -> None:
    with connect() as c:
        c.execute("UPDATE visits SET status = %s WHERE id = %s", (status, visit_id))


def set_do_not_call(customer_id: int, visit_id: int) -> None:
    """Permanent opt-out: checked before every future call."""
    with connect() as c:
        c.execute("UPDATE customers SET do_not_call = TRUE WHERE id = %s", (customer_id,))
        c.execute("UPDATE visits SET status = 'do_not_call' WHERE id = %s", (visit_id,))


# ---------------------------------------------------------------- scheduling (transactional)
def _cancel_booking(cur, visit_id: int) -> Optional[dict]:
    """Free the visit's confirmed slot. Returns what was freed, or None."""
    return cur.execute(
        """UPDATE final_schedule SET booking_status = 'cancelled'
           WHERE visit_id = %s AND booking_status = 'confirmed'
           RETURNING technician_id,
                     to_char(lower(slot_range),'HH24:MI') || '-' || to_char(upper(slot_range),'HH24:MI') AS slot,
                     lower(slot_range)::date::text AS date""", (visit_id,)).fetchone()


def _book_first_free(cur, visit_id: int, date: str, slot: str, source: str, reason: str,
                     exclude_visit: Optional[int] = None) -> Optional[dict]:
    """Try each free technician in turn. If two callers race for the same technician,
    the exclusion constraint rejects the loser and we simply try the next one."""
    for tech in free_technicians(cur, date, slot, exclude_visit):
        try:
            with cur.connection.transaction():          # savepoint: a failure doesn't abort the outer tx
                cur.execute(
                    """INSERT INTO final_schedule (visit_id, technician_id, slot_range, source, reason)
                       SELECT %s, %s, tsrange(%s::date + start_time, %s::date + end_time), %s, %s
                       FROM time_slots WHERE code = %s""",
                    (visit_id, tech["id"], date, date, source, reason, slot))
            return tech
        except ExclusionViolation:
            continue
    return None


def _backfill(cur, date: str, slot: str) -> Optional[dict]:
    """Give a freed slot to the highest-priority waiting customer who wants it (or any slot)."""
    waiting = cur.execute(
        """SELECT w.id, w.customer_id, w.appliance_type, w.issue_summary, w.priority_rank, cu.name
           FROM waiting_list w JOIN customers cu ON cu.id = w.customer_id
           WHERE w.status = 'waiting' AND NOT cu.do_not_call
             AND (w.preferred_slot IS NULL OR w.preferred_slot = %s)
           ORDER BY w.priority_rank""", (slot,)).fetchall()
    for w in waiting:
        try:
            with cur.connection.transaction():
                new_visit = cur.execute(
                    """INSERT INTO visits (customer_id, appliance_type, issue_summary, scheduled_date, time_slot, status)
                       VALUES (%s,%s,%s,%s,%s,'confirmed') RETURNING id""",
                    (w["customer_id"], w["appliance_type"], w["issue_summary"], date, slot)).fetchone()["id"]
                tech = _book_first_free(cur, new_visit, date, slot, "waitlist_backfill",
                                        f"Backfilled from waiting list (rank {w['priority_rank']})")
                if tech is None:
                    raise ExclusionViolation("slot taken")   # roll back the visit insert too
                cur.execute("UPDATE waiting_list SET status = 'booked' WHERE id = %s", (w["id"],))
            return {"customer": w["name"], "rank": w["priority_rank"], "visit_id": new_visit,
                    "slot": slot, "technician": tech["name"]}
        except ExclusionViolation:
            continue
    return None


def cancel_and_backfill(visit_id: int) -> dict:
    """Customer cancelled: free the slot and offer it to the waiting list, atomically."""
    with connect() as c, c.cursor() as cur:
        freed = _cancel_booking(cur, visit_id)
        cur.execute("UPDATE visits SET status = 'cancelled' WHERE id = %s", (visit_id,))
        backfill = _backfill(cur, freed["date"], freed["slot"]) if freed else None
    return {"freed_slot": freed["slot"] if freed else None, "backfill": backfill}


def move_visit(visit_id: int, new_slot: str) -> Optional[dict]:
    """Reschedule. Returns None (and changes nothing) if `new_slot` has no free technician."""
    with connect() as c, c.cursor() as cur:
        v = cur.execute("SELECT scheduled_date::text AS d FROM visits WHERE id = %s", (visit_id,)).fetchone()
        old = _cancel_booking(cur, visit_id)
        tech = _book_first_free(cur, visit_id, v["d"], new_slot, "rescheduled",
                                f"Rescheduled by customer to {new_slot}", exclude_visit=visit_id)
        if tech is None:
            c.rollback()                                   # keep the original booking
            return None
        cur.execute("UPDATE visits SET time_slot = %s, status = 'rescheduled' WHERE id = %s", (new_slot, visit_id))
        backfill = _backfill(cur, v["d"], old["slot"]) if old else None
    return {"old_slot": old["slot"] if old else None, "new_slot": new_slot,
            "technician": tech["name"], "backfill": backfill}


def confirm_visit(visit_id: int, details: dict) -> None:
    """Customer confirmed. Save the problem and landmark they told us."""
    with connect() as c:
        c.execute("UPDATE visits SET status = 'confirmed', issue_summary = COALESCE(%s, issue_summary) WHERE id = %s",
                  (details.get("appliance_problem"), visit_id))
        if details.get("address_landmark"):
            c.execute("""UPDATE customers SET landmark = %s
                         WHERE id = (SELECT customer_id FROM visits WHERE id = %s)""",
                      (details["address_landmark"], visit_id))


def case_effects() -> list[str]:
    """Human-readable list of what changed in the DB compared with the seed (for demo output)."""
    out = []
    with connect() as c:
        for r in c.execute("""SELECT v.id, cu.name, v.status, v.time_slot FROM visits v
                              JOIN customers cu ON cu.id = v.customer_id
                              WHERE v.status <> 'booked' ORDER BY v.id""").fetchall():
            out.append(f"visit {r['id']} ({r['name']}): status={r['status']}, slot={r['time_slot']}")
        for r in c.execute("""SELECT fs.visit_id, cu.name, t.name AS tech, fs.booking_status, fs.source,
                                     to_char(lower(fs.slot_range),'HH24:MI') || '-' || to_char(upper(fs.slot_range),'HH24:MI') AS slot
                              FROM final_schedule fs JOIN visits v ON v.id = fs.visit_id
                              JOIN customers cu ON cu.id = v.customer_id
                              JOIN technicians t ON t.id = fs.technician_id
                              WHERE fs.booking_status = 'cancelled' OR fs.source <> 'original'
                              ORDER BY fs.id""").fetchall():
            out.append(f"schedule: visit {r['visit_id']} ({r['name']}) {r['slot']} {r['tech']} -> "
                       f"{r['booking_status']} [{r['source']}]")
        for r in c.execute("""SELECT cu.name FROM waiting_list w JOIN customers cu ON cu.id = w.customer_id
                              WHERE w.status = 'booked'""").fetchall():
            out.append(f"waiting list: {r['name']} moved into the schedule")
        for r in c.execute("SELECT name FROM customers WHERE do_not_call").fetchall():
            out.append(f"customers: {r['name']} flagged do_not_call = TRUE")
        for r in c.execute("""SELECT visit_id, dtmf_key, call_status, attempt_no, raw_response
                              FROM call_responses ORDER BY id""").fetchall():
            out.append(f"call_responses: visit {r['visit_id']} attempt {r['attempt_no']} key={r['dtmf_key']} "
                       f"status={r['call_status']}" + (f" text={r['raw_response']!r}" if r["raw_response"] else ""))
    return out
