"""Exercise the visitor ASGI entry point in one event loop."""
import asyncio
import httpx


def test_isolation(monkeypatch):
    import visitors
    import app

    monkeypatch.setattr(visitors, "sessions", {})
    monkeypatch.setattr(visitors, "SECURE", True)
    monkeypatch.setattr(app, "delay", 0.02)

    async def exercise():
        def browser():
            return httpx.AsyncClient(transport=httpx.ASGITransport(app=visitors.demo),
                                     base_url="https://demo.test")

        async with browser() as a, browser() as b:
            assert (await a.get("/healthz")).status_code == 200 and not visitors.sessions
            first = await a.get("/api/state")
            assert first.json()["visitor"]
            for flag in ("HttpOnly", "Secure", "SameSite=strict"):
                assert flag in first.headers["set-cookie"]
            await b.get("/api/state")
            assert len(visitors.sessions) == 2
            path = "/api/agents/Analyst/availability"
            await a.post(path, json={"available": False})
            assert (await b.get("/api/state")).json()["offline"] == []
            brief = {"brief":"ML","budget":80000}
            assert (await a.post("/api/tasks", json=dict(brief,model=True))).status_code == 422
            aa, bb = await asyncio.gather(*(c.post("/api/tasks", json=brief) for c in (a,b)))
            task = "/api/tasks/" + aa.json()["id"]
            assert (await b.post(task+"/cancel")).status_code == 409
            assert (await b.get(task)).status_code == 404
            await asyncio.gather(*(s.worker for s in visitors.sessions.values()))
            assert (await a.get(task)).json()["team"]["Analysis"] == "Delta"
            assert (await b.get("/api/state")).json()["run"]["team"]["Analysis"] == "Analyst"
            assert (await a.get(task+"/receipt")).status_code == 200
            assert (await b.get(task+"/receipt")).status_code == 404
            assert [r["id"] for r in (await b.get("/api/history")).json()] == [bb.json()["id"]]
            visitors.sweep(visitors.time.monotonic()+visitors.TTL+1)
            assert not visitors.sessions
            assert (await a.get("/api/state")).json()["run"] is None
            assert (await a.get(task)).status_code == 404
            monkeypatch.setattr(visitors, "LIMIT", 1)
            assert (await b.get("/api/state")).status_code == 503

    asyncio.run(exercise())
