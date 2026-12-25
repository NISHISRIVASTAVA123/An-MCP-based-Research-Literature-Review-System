import os, sys
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import uvicorn
sys.path.insert(0, r"D:\projects\An-MCP-based-Research-Literature-Review-System\test-artifacts\live-validation\harness_hooks")
sys.path.insert(0, r"D:\projects\An-MCP-based-Research-Literature-Review-System")
import sitecustomize
from backend.app.main import app
from backend.app.services.persistence.database import init_db
init_db()
dist_dir = Path(r"D:\projects\An-MCP-based-Research-Literature-Review-System\frontend\dist")
if (dist_dir / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=str(dist_dir / "assets")), name="live-assets")
@app.get("/{full_path:path}", include_in_schema=False)
def spa_fallback(full_path: str):
    return FileResponse(str(dist_dir / "index.html"))
uvicorn.run(app, host="127.0.0.1", port=54374, log_level="info")
