"""Pick RAG_MIN_SCORE: print the best similarity for questions that SHOULD be answered
and for questions that must NOT be (no data in the FAQ). Run:
    docker compose run --rm app python scripts/calibrate_rag.py
"""
from app.rag.retriever import retriever

KNOWN = [
    "What is the inspection fee for an AC?",
    "Can I cancel the visit for free?",
    "What time will the technician come?",
    "Can I pay by UPI?",
    "Do you repair geysers?",
    "AC ka inspection fee kitna hai?",
    "Kya main Hindi mein baat kar sakta hoon?",
    "Technician kitne baje aayega?",
]
UNKNOWN = [
    "How much will the repair cost?",
    "How much does a new compressor cost?",
    "Do you give a discount on repairs?",
    "Repair mein kitna kharcha aayega?",
    "What is the warranty on spare parts?",
    "Can you repair my car?",
    "Mere fridge ka compressor badalne ka rate kya hai?",
    "Is the technician vaccinated?",
]

r = retriever()


def show(title, qs):
    print(f"\n== {title}")
    scores = []
    for q in qs:
        (c, s), = r.search(q, 1)
        scores.append(s)
        print(f"  {s:5.2f}  {q:55s} -> {c.topic}")
    return scores


k = show("SHOULD ANSWER", KNOWN)
u = show("MUST ABSTAIN", UNKNOWN)
print(f"\nlowest known = {min(k):.2f}   highest unknown = {max(u):.2f}")
print("Choose RAG_MIN_SCORE between those two numbers (closer to the lowest known).")
