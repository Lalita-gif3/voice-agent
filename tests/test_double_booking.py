"""The database must refuse a double booking, no matter what the application code does."""
import psycopg
import pytest

from app.db import pg


@pytest.fixture(autouse=True)
def fresh_data():
    pg.reseed()


def _insert(cur, visit_id, tech_id, start, end):
    cur.execute("""INSERT INTO final_schedule (visit_id, technician_id, slot_range)
                   VALUES (%s, %s, tsrange((CURRENT_DATE+1) + %s::time, (CURRENT_DATE+1) + %s::time))""",
                (visit_id, tech_id, start, end))


def test_overlapping_booking_is_rejected():
    with pg.connect() as c, c.cursor() as cur:
        with pytest.raises(psycopg.errors.ExclusionViolation):
            _insert(cur, 1, 1, "09:30", "10:30")        # technician 1 already has 09:00-11:00


def test_second_active_booking_for_same_visit_is_rejected():
    with pg.connect() as c, c.cursor() as cur:
        with pytest.raises(psycopg.errors.UniqueViolation):
            _insert(cur, 1, 3, "14:00", "16:00")


def test_free_slot_can_be_booked():
    with pg.connect() as c, c.cursor() as cur:
        cur.execute("""INSERT INTO visits (customer_id, appliance_type, scheduled_date, time_slot, status)
                       VALUES (11,'AC',CURRENT_DATE+1,'14:00-16:00','confirmed') RETURNING id""")
        vid = cur.fetchone()["id"]
        _insert(cur, vid, 3, "14:00", "16:00")          # technician 3 is free 14:00-16:00
        c.rollback()


def test_cancelled_booking_frees_the_slot():
    res = pg.cancel_and_backfill(1)                      # visit 1 holds 09:00-11:00 with technician 1
    assert res["freed_slot"] == "09:00-11:00"
    assert res["backfill"]["customer"] == "Sanjay Kulkarni"   # waiting-list #1 wants that slot
    with pg.connect() as c:                              # and the slot is booked again by exactly one visit
        n = c.execute("""SELECT count(*) AS n FROM final_schedule
                         WHERE technician_id = 1 AND booking_status = 'confirmed'
                           AND slot_range && tsrange((CURRENT_DATE+1) + TIME '09:00', (CURRENT_DATE+1) + TIME '11:00')
                      """).fetchone()["n"]
    assert n == 1
