import json
import os
import sys
import uuid
from datetime import date, timedelta
from pathlib import Path

from agent import SLOTS, graph

NAMES = [
    "Asha",
    "Dev",
    "Isha",
    "Kabir",
    "Riya",
    "Aman",
    "Neha",
    "Om",
    "Tara",
    "Zoya",
    "Iqbal",
    "Nila",
    "Vijay",
    "Pia",
]
TECH = ["Arun", "Leela", "Sam"]
GOOD = "Washer leaking, near Park, 09-11"
CALLS = [
    ("1", GOOD, "What is the inspection fee?"),
    ("1", "फ्रिज ठंडा नहीं है, मंदिर के पास, 09-11"),
    ("1", "Fan making noise, near Bank, 09-11"),
    ("2", ""),
    ("1", "Washer leaking, near Gate B, 11-13"),
    ("3", "AC not cooling, near Lake, 16-18"),
    ("7", ""),
    ("", ""),
    ("1", "Burning smell from fridge"),
    ("1", "Fridge broken, near Library, 16-18"),
]
CASES = [
    ("7", ""),
    ("", ""),
    ("1", "Actually, I will not be home"),
    ("1", "Come sometime after lunch, maybe"),
    ("3", GOOD),
    ("1", "Burning smell from appliance"),
    ("1", GOOD, "How much will the repair cost?"),
    ("1", "Do not call me again"),
]


def run(i, call, occupied, **opts):
    state = dict(
        id=i,
        key=call[0],
        reply=call[1],
        question=call[2] if len(call) > 2 else "",
        occupied=occupied,
        original=opts.pop("original", [(i - 1) % 3 + 1, SLOTS[(i - 1) // 3]]),
        **opts,
    )
    doc = graph.invoke(state, config={"run_name": f"Repair visit {i}"})
    doc["human"] = doc["action"] not in ("book", "cancel")
    if not doc["human"]:
        doc["chat"].append(doc["reason"])
    del doc["occupied"]
    return doc


def batch():
    # Reserve all original windows until a decision releases them.
    holds = {i: [(i - 1) % 3 + 1, SLOTS[(i - 1) // 3]] for i in range(1, 11)}
    docs = []
    freed = []
    for i, c in enumerate(CALLS, 1):
        original = holds.pop(i)
        d = run(i, c, list(holds.values()))
        docs.append(d)
        if d["human"]:
            holds[i] = original
        elif d.get("assignment") != original:
            freed.append(original)
        if "assignment" in d:
            holds[i] = d["assignment"]
    # Standby customers already opted in for these windows.
    waiting = {11: "11-13", 12: "11-13", 13: "14-16", 14: "09-11"}
    for i, slot in waiting.items():
        free = next(
            (a for a in freed if a[1] == slot and a not in holds.values()), None
        )
        if free:
            holds[i] = free
            docs.append(
                {
                    "id": i,
                    "action": "standby",
                    "assignment": free,
                    "human": False,
                    "reason": "First preconfirmed standby matching released window.",
                }
            )
        else:
            docs.append(
                {
                    "id": i,
                    "action": "wait",
                    "human": False,
                    "reason": "No released window matches.",
                }
            )
    return {
        "run": uuid.uuid4().hex,
        "day": str(date.today() + timedelta(days=1)),
        "docs": docs,
        "waiting": waiting,
        "schedule": sorted(
            [*d["assignment"], d["id"]] for d in docs if "assignment" in d
        ),
    }


def save(data):
    import psycopg
    from pymongo import MongoClient

    r = data["run"]
    with MongoClient(os.environ["MONGO_URI"], serverSelectionTimeoutMS=4000) as client:
        collection = client.repair_demo.calls
        collection.create_index([("run", 1), ("id", 1)], unique=True)
        with psycopg.connect(os.environ["DATABASE_URL"]) as db:
            db.execute(Path("schema.sql").read_text())
            for i, n in enumerate(TECH, 1):
                db.execute("INSERT INTO technicians VALUES (%s,%s,%s)", (r, i, n))
            for d in data["docs"]:
                i = d["id"]
                db.execute(
                    "INSERT INTO customers VALUES (%s,%s,%s,%s)",
                    (r, i, NAMES[i - 1], d.get("suppressed", False)),
                )
                db.execute(
                    "INSERT INTO visits VALUES (%s,%s,%s,%s,%s,%s)",
                    (r, i, data["day"], *d.get("original", [None, None]), d["action"]),
                )
                if i <= 10:
                    db.execute(
                        "INSERT INTO responses VALUES (%s,%s,%s,%s,%s)",
                        (r, i, d["key"] or "no_answer", d["reply"], d["reason"]),
                    )
                else:
                    db.execute(
                        "INSERT INTO waiting VALUES (%s,%s,%s)",
                        (r, i, data["waiting"][i]),
                    )
            for tech, slot, i in data["schedule"]:
                db.execute(
                    "INSERT INTO schedule VALUES (%s,%s,%s,%s,%s)",
                    (r, i, data["day"], tech, slot),
                )
            try:
                with db.transaction():
                    db.execute(
                        "INSERT INTO schedule SELECT run,7,day,tech,slot FROM schedule WHERE run=%s LIMIT 1",
                        (r,),
                    )
            except psycopg.errors.UniqueViolation:
                print("Duplicate technician slot rejected")
            else:
                raise AssertionError("Duplicate accepted")
            print(db.execute(Path("schedule.sql").read_text(), (r,)).fetchall())
        collection.insert_many([dict(d, run=r) for d in data["docs"]])
        print(collection.find_one({"run": r, "id": 1}, {"_id": 0}))
        print(
            "Human queue:",
            [d["id"] for d in collection.find({"run": r, "human": True})],
        )


if __name__ == "__main__":
    if "--interactive" in sys.argv:
        print(
            json.dumps(
                run(4, ("", ""), [], interactive=True), ensure_ascii=False, indent=2
            )
        )
    elif "--failure" in sys.argv:
        run(1, CALLS[0], [], fail=True)
    else:
        data = batch()
        data["cases"] = [run(4, c, [[i, "09-11"] for i in (1, 2, 3)]) for c in CASES]
        for d in data["docs"] + data["cases"]:
            print(d["id"], d["action"], d["reason"])
        print(data["schedule"])
        Path("results.json").write_text(json.dumps(data, ensure_ascii=False, indent=2))
        if "--db" in sys.argv:
            save(data)
