"""Run backend regression with separate runtime files and hosted APIs disabled."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile


def main() -> int:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="researchmind-pytest-") as directory:
        runtime = Path(directory)
        env = {
            **os.environ,
            "PYTHONPATH": str(root),
            "DATABASE_URL": f"sqlite:///{(runtime / 'runtime.db').as_posix()}",
            "RESEARCHMIND_PDF_DIR": str(runtime / "pdfs"),
            "RESEARCHMIND_STAGING_DIR": str(runtime / "staging"),
            "RESEARCHMIND_EXPORT_DIR": str(runtime / "exports"),
            "LLM_QUOTA_STATE_PATH": str(runtime / "quota.json"),
            "LLM_ENABLED": "false",
            "LLM_ALLOW_PAID_USAGE": "false",
            "LLM_PROVIDER": "",
            "LLM_API_KEY": "",
            "SEMANTIC_SCHOLAR_API_KEY": "",
            # Units can use their mocked transports; unmocked HTTPX/urllib
            # calls fail against loopback instead of reaching external APIs.
            "HTTP_PROXY": "http://127.0.0.1:9",
            "HTTPS_PROXY": "http://127.0.0.1:9",
            "ALL_PROXY": "http://127.0.0.1:9",
            "NO_PROXY": "localhost,127.0.0.1",
        }
        return subprocess.run(
            [
                sys.executable, "-m", "pytest", "-c", str(root / "pytest.ini"),
                str(root / "backend" / "tests"), "-q", "--tb=line", "-r", "s", *sys.argv[1:],
            ],
            cwd=runtime,
            env=env,
            check=False,
        ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
