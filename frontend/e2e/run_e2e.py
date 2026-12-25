"""Cross-platform Playwright E2E runner managing isolated FastAPI lifecycle cleanly on Windows."""

import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

FRONTEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROOT_DIR = os.path.abspath(os.path.join(FRONTEND_DIR, ".."))
LOCAL_PYTHON = Path(ROOT_DIR) / "backend" / "env" / "Scripts" / "python.exe"


def wait_for_health(port: str, server: subprocess.Popen, timeout: float = 45.0) -> None:
    url = f"http://127.0.0.1:{port}/api/health"
    deadline = time.time() + timeout
    while time.time() < deadline:
        if server.poll() is not None:
            raise RuntimeError(f"Isolated backend exited with status {server.returncode}. See the E2E server log.")
        try:
            with urllib.request.urlopen(url, timeout=2.0) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.4)
    raise RuntimeError(f"Isolated backend did not become healthy at {url} within {timeout}s.")


def main() -> int:
    stubs_dir = os.path.join(FRONTEND_DIR, "e2e", "e2e_stubs")
    artifacts_dir = os.path.join(ROOT_DIR, "test-artifacts", "phase11r")
    os.makedirs(artifacts_dir, exist_ok=True)
    python = str(LOCAL_PYTHON) if LOCAL_PYTHON.is_file() else sys.executable
    with tempfile.TemporaryDirectory(prefix="researchmind-e2e-", ignore_cleanup_errors=True) as runtime:
        exit_code = run_browser_tests(Path(runtime), python, artifacts_dir, stubs_dir)
    if Path(runtime).exists():
        print(f"Isolated E2E runtime files could not be completely removed: {runtime}", file=sys.stderr)
    return exit_code


def run_browser_tests(runtime: Path, python: str, artifacts_dir: str, stubs_dir: str) -> int:
    log_path = os.path.join(artifacts_dir, "server.log")
    env = dict(os.environ)
    port = env.get("E2E_BACKEND_PORT")
    if not port:
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = str(listener.getsockname()[1])
    env["E2E_BACKEND_PORT"] = port
    env["DATABASE_URL"] = f"sqlite:///{(runtime / 'e2e.db').as_posix()}"
    env["LLM_ENABLED"] = "false"
    env["LLM_ALLOW_PAID_USAGE"] = "false"
    env["LLM_API_KEY"] = ""
    env["SEMANTIC_SCHOLAR_API_KEY"] = ""
    env["LLM_QUOTA_STATE_PATH"] = str(runtime / "quota.json")
    env["RESEARCHMIND_PDF_DIR"] = str(runtime / "pdfs")
    env["RESEARCHMIND_STAGING_DIR"] = str(runtime / "staging")
    env["RESEARCHMIND_EXPORT_DIR"] = str(runtime / "exports")
    env["RESEARCHMIND_E2E_STUB"] = "1"
    env["PYTHONHASHSEED"] = "0"
    env["RESEARCHMIND_E2E_PDF"] = str(runtime / "clinical_trial.pdf")
    env["RESEARCHMIND_E2E_STAGE_GATES"] = str(runtime)
    env["PYTHONPATH"] = f"{stubs_dir}{os.pathsep}{ROOT_DIR}{os.pathsep}{env.get('PYTHONPATH', '')}"
    subprocess.run(
        [python, os.path.join(FRONTEND_DIR, "e2e", "synthetic_pdf.py"), env["RESEARCHMIND_E2E_PDF"]],
        cwd=runtime, check=True,
    )
    log_file = open(log_path, "w", encoding="utf-8")
    summary_path = os.path.join(artifacts_dir, "e2e-summary.txt")
    server_proc = subprocess.Popen(
        [python, os.path.join(FRONTEND_DIR, "e2e", "start_isolated_backend.py")],
        cwd=runtime,
        env=env,
        stdout=log_file,
        stderr=subprocess.STDOUT,
        text=True,
    )
    started_at = time.time()
    playwright_rc = 1
    try:
        wait_for_health(port, server_proc)
        npx_cmd = "npx.cmd" if os.name == "nt" else "npx"
        res = subprocess.run(
            [npx_cmd, "playwright", "test", *sys.argv[1:]],
            cwd=FRONTEND_DIR,
            env=env,
            check=False,
        )
        playwright_rc = res.returncode
        return playwright_rc
    finally:
        server_rc = server_proc.poll()
        if server_rc is None:
            server_proc.terminate()
            try:
                server_proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                server_proc.kill()
                try:
                    server_proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    pass
        log_file.close()
        elapsed = time.time() - started_at
        args_str = " ".join(sys.argv[1:]) if sys.argv[1:] else "(all specs)"
        with open(summary_path, "w", encoding="utf-8") as sf:
            sf.write(
                f"Playwright Exit Code: {playwright_rc}\n"
                f"Forwarded Args: {args_str}\n"
                f"Isolated Backend Port: {port}\n"
                f"Duration Seconds: {elapsed:.2f}\n"
                f"Server Exit During Run: {server_rc}\n"
            )


if __name__ == "__main__":
    raise SystemExit(main())
