"""Record two local graph runs. --share explicitly publishes mock traces."""

import json
import os
import sys
import time
import uuid
from pathlib import Path

from langchain_core.tracers.run_collector import RunCollectorCallbackHandler

from agent import graph
from demo import GOOD

share = "--share" in sys.argv
if share:
    from langchain_core.tracers import LangChainTracer
    from langsmith import Client

    if not os.getenv("LANGSMITH_API_KEY"):
        sys.exit("Set LANGSMITH_API_KEY first.")
    client = Client(
        api_url=os.getenv("LANGSMITH_ENDPOINT", "https://aws.api.smith.langchain.com")
    )
    print("Checking LangSmith access at", client.api_url)
    client.request_with_retries("GET", "/sessions", params={"limit": 1})
    tracer = LangChainTracer(project_name="repair-demo", client=client)


def summary(run):
    return {
        "name": run.name,
        "start": str(run.start_time),
        "end": str(run.end_time),
        "error": run.error.splitlines()[0] if run.error else None,
        "children": [summary(child) for child in run.child_runs],
    }


links = {}
for fail in (False, True):
    label = "failure" if fail else "success"
    collector = RunCollectorCallbackHandler()
    rid = uuid.uuid4()
    config = {
        "run_name": "Repair " + label,
        "run_id": rid,
        "callbacks": [collector] + ([tracer] if share else []),
    }
    try:
        output = graph.invoke(
            {
                "id": 1,
                "key": "1",
                "reply": GOOD,
                "original": [1, "09-11"],
                "occupied": [],
                "fail": fail,
            },
            config,
        )
        assert not fail and output["action"] == "book"
    except TimeoutError:
        if not fail:
            raise
        output = None
    record = summary(collector.traced_runs[0])
    record["output"] = output
    Path(label + ".json").write_text(json.dumps(record, ensure_ascii=False, indent=2))
    if share:
        tracer.wait_for_futures()
        client.flush()
        for attempt in range(6):
            try:
                uploaded = client.read_run(rid)
                break
            except Exception as exc:
                if "403" in str(exc) or "401" in str(exc) or attempt == 5:
                    raise
                time.sleep(2)
        if bool(uploaded.error) != fail:
            raise RuntimeError("Unexpected hosted trace status")
        links[label] = client.share_run(rid)
        print(label, links[label])
        Path("trace-links.json").write_text(json.dumps(links, indent=2))
