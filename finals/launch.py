"""Native alternative to Compose. Each worker runs in its own OS process."""

import os
import subprocess
import sys
import time

from .protocol import PORT, SERVICES, endpoint, worker_module


def main() -> None:
    children = []
    try:
        for name in [*SERVICES, "coordinator"]:
            worker = name != "coordinator"
            port = endpoint(name).split(":")[-1] if worker else str(PORT)
            module = worker_module(name) if worker else "finals.api"
            proc = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    module + ":app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    port,
                    "--log-level",
                    "warning",
                ],
                env=dict(os.environ, AGENT=name),
            )
            children.append(proc)
            print(name, proc.pid, port, flush=True)
        while children[-1].poll() is None:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for proc in children:
            if proc.poll() is None:
                proc.terminate()
        for proc in children:
            proc.wait()


if __name__ == "__main__":
    main()
