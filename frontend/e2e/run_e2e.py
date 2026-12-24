"""Cross-platform Playwright E2E runner managing isolated FastAPI lifecycle cleanly on Windows."""

import os
import subprocess
import sys
import time
import urllib.request

FRONTEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROOT_DIR = os.path.abspath(os.path.join(FRONTEND_DIR, ".."))
PYTHON_EXE = os.path.join(ROOT_DIR, "backend", "env", "Scripts", "python.exe")
BACKEND_PORT = os.environ.get("E2E_BACKEND_PORT", "8125")
HEALTH_URL = f"http://127.0.0.1:{BACKEND_PORT}/api/health"


def wait_for_health(timeout: float = 45.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(HEALTH_URL, timeout=2.0) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.4)
    raise RuntimeError(f"Isolated backend did not become healthy at {HEALTH_URL} within {timeout}s.")


def main() -> int:
    from pathlib import Path

    stubs_dir = os.path.join(FRONTEND_DIR, "e2e", "e2e_stubs")
    artifacts_dir = os.path.join(ROOT_DIR, "test-artifacts", "phase11r")
    os.makedirs(artifacts_dir, exist_ok=True)
    db_path = Path(os.path.join(artifacts_dir, "e2e.db")).resolve()
    for ext in ("", "-shm", "-wal", "-journal"):
        cand = Path(str(db_path) + ext)
        if cand.exists():
            cand.unlink()

    log_path = os.path.join(artifacts_dir, "server.log")
    env = dict(os.environ)
    env["E2E_BACKEND_PORT"] = BACKEND_PORT
    env["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
    env["LLM_ENABLED"] = "false"
    env["RESEARCHMIND_E2E_STUB"] = "1"
    env["PYTHONPATH"] = f"{stubs_dir}{os.pathsep}{ROOT_DIR}{os.pathsep}{env.get('PYTHONPATH', '')}"
    log_file = open(log_path, "w", encoding="utf-8")
    server_proc = subprocess.Popen(
        [PYTHON_EXE, os.path.join(FRONTEND_DIR, "e2e", "start_isolated_backend.py")],
        cwd=FRONTEND_DIR,
        env=env,
        stdout=log_file,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        wait_for_health()
        npx_cmd = "npx.cmd" if os.name == "nt" else "npx"
        res = subprocess.run(
            [npx_cmd, "playwright", "test", *sys.argv[1:]],
            cwd=FRONTEND_DIR,
            env=env,
            check=False,
        )
        return res.returncode
    finally:
        server_proc.terminate()
        try:
            server_proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server_proc.kill()
            server_proc.wait(timeout=5)
        log_file.close()


if __name__ == "__main__":
    raise SystemExit(main())
