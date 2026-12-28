"""Only run negative controls against this project's local demonstration API."""

import json
import sys
import time

import httpx


def exercise(case: str) -> None:
    port = 8310 if "--compose" in sys.argv else 8300
    with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=12) as client:
        res = client.post("/lab/" + case)
        res.raise_for_status()
        result = res.json()
        if case == "bad":
            for _ in range(180):
                run = client.get("/state").json()["run"]
                if run["id"] != result["id"]:
                    raise SystemExit("Another task replaced the probe")
                if run["state"] != "running":
                    result = dict(
                        blocked=any(
                            x["agent"] == "Mirage"
                            and x["reason"] == "Source text mismatch"
                            and x["before"] - x["after"] == 10
                            for x in run["rejections"]
                        ),
                        recovered=run["state"] == "completed",
                        events=run["history"],
                    )
                    break
                time.sleep(0.5)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        if not result.get("blocked") or not result.get("recovered", True):
            raise SystemExit(1)
