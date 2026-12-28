"""Optional live smoke test with an isolated ledger."""
import asyncio
import os
import time

os.environ.update(AGENT_DB=":memory:", STEP_DELAY="0")
import app


async def main():
    raw = applied = metrics = 0
    for brief, expected in [("Training machine learning models", "ML"),
                            ("I carry my laptop between lectures every day", "Travel"),
                            ("I want the lowest possible price", "Value")]:
        start = time.monotonic()
        run = await app.start(app.Brief(brief=brief, budget=80000, model=True))
        await app.local.worker
        print(brief, round(time.monotonic()-start, 2), run["events"], flush=True)
        assert run["state"] == "completed"
        print(run["result"]["report"], flush=True)
        assert [d["source"] for d in run["decisions"]] == ["Qwen"] * 3
        metrics += run["decisions"][1]["choice"] == run["result"]["metric"]
        raw += run["intent"]["proposed"] == expected
        applied += run["result"]["priority"] == expected
        assert run["result"]["priority"] == expected
    print(f"Qwen raw {raw}/3, applied {applied}/3, raw ranking field {metrics}/3")


if __name__ == "__main__":
    asyncio.run(main())
