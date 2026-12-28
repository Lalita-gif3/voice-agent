"""The two database demos required by the assignment.
    docker compose run --rm app python scripts/demo_queries.py
"""
import json

from app.config import ROOT
from app.db import mongo, pg


def table(rows):
    if not rows:
        print("  (no rows)")
        return
    cols = list(rows[0])
    widths = [max(len(str(c)), *(len(str(r[c])) for r in rows)) for c in cols]
    print("  " + " | ".join(str(c).ljust(w) for c, w in zip(cols, widths)))
    print("  " + "-+-".join("-" * w for w in widths))
    for r in rows:
        print("  " + " | ".join(str(r[c]).ljust(w) for c, w in zip(cols, widths)))


print("=== PostgreSQL: tomorrow's schedule by technician (db/queries.sql, query 1) ===")
sql = (ROOT / "db" / "queries.sql").read_text(encoding="utf-8").split(";")[0]
with pg.connect() as c:
    table(c.execute(sql).fetchall())

print("\n=== MongoDB: one saved transcript document ===")
doc = mongo.db().call_transcripts.find_one({}, {"_id": 0})
print(json.dumps(doc, indent=2, default=str, ensure_ascii=False)[:1800] if doc else "  (none yet: run simulate.py first)")

print("\n=== MongoDB query: cases sent to a human  {requires_human: true} ===")
for d in mongo.find_human_cases():
    print(f"  visit {d['visit_id']} | urgent={d['urgent']} | resolved={d['resolved']} | {d['reason']}")
