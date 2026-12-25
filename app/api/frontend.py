"""Serves the built React app (frontend/dist)."""
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.core.config import BASE_DIR

DIST_DIR = BASE_DIR / "frontend" / "dist"

router = APIRouter()


@router.get("/{path:path}", include_in_schema=False)
def react_app(path: str):
    """Every page address gets the same file; React then shows the right page."""
    if path == "api" or path.startswith(("api/", "assets/")):
        raise HTTPException(status_code=404, detail="Not found")
    index = DIST_DIR / "index.html"
    if not index.is_file():
        raise HTTPException(status_code=404, detail="Frontend not built. Run `npm run build` in frontend/.")
    # no-cache: browsers must check for a newer version after each deploy
    return FileResponse(index, headers={"Cache-Control": "no-cache"})
