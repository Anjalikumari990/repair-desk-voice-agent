import json
import os
import sys
from pathlib import Path

import psycopg
from pymongo import MongoClient

d = json.loads(Path("results.json").read_text())
r = d["run"]
mode = sys.argv[1]
if mode == "cases":
    for i, c in enumerate(d["cases"], 1):
        print(f"{i}  {c['action']:14} {c['reason']}")
elif mode == "roster":
    from demo import NAMES

    for c in d["docs"]:
        print(f"{NAMES[c['id'] - 1]:9} {c['action']:10} {c['reason']}")
elif mode == "schedule":
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        print("Technician    Window    Customer")
        for t, s, c in db.execute(Path("schedule.sql").read_text(), (r,)):
            print(f"{t:14}{s:10}{c}")
else:
    calls = MongoClient(os.environ["MONGO_URI"]).repair_demo.calls
    if mode == "queue":
        for c in calls.find({"run": r, "human": True}):
            print(c["id"], c["reason"])
    else:
        print(
            json.dumps(
                calls.find_one(
                    {"run": r, "id": 2},
                    {"_id": 0, "run": 0, "chat": 0, "question": 0, "original": 0},
                ),
                ensure_ascii=False,
                indent=2,
            )
        )
