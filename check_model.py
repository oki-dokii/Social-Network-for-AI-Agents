"""Optional live smoke test with an isolated ledger."""
import asyncio
import os
import time

os.environ.update(AGENT_DB=":memory:", STEP_DELAY="0")
import app


async def main():
    for brief, expected in [("Training machine learning models", "ML"),
                            ("I carry my laptop between lectures every day", "Travel"),
                            ("I want the lowest possible price", "Value")]:
        start = time.monotonic()
        run = await app.start(app.Brief(brief=brief, budget=80000, model=True))
        await app.worker
        print(brief, round(time.monotonic()-start, 2), run["events"], flush=True)
        assert run["state"] == "completed"
        print(run["result"]["report"], flush=True)
        assert [d["source"] for d in run["decisions"]] == ["Qwen"] * 3
        assert run["result"]["priority"] == expected


if __name__ == "__main__":
    asyncio.run(main())
