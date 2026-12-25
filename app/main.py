import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.api import auth, pages, profile, transactions
from app.api.deps import LoginRequired
from app.core.config import settings, BASE_DIR
from app.core.web import redirect
from app.db.db import init_db  # , seed_db
from app.services.users import register

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    # seed_db()
    if settings.DEV_USER_EMAIL and settings.DEV_USER_PASSWORD:
        register(
            settings.DEV_USER_NAME or "Dev",
            settings.DEV_USER_EMAIL,
            settings.DEV_USER_PASSWORD.get_secret_value(),
        )
    yield


app = FastAPI(title=settings.PROJECT_NAME, lifespan=lifespan)
app.add_middleware(SessionMiddleware, secret_key=settings.SECRET_KEY.get_secret_value())
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")


@app.exception_handler(LoginRequired)
def login_required_handler(request: Request, exc: LoginRequired):
    if request.url.path.startswith("/api/"):
        return JSONResponse({"detail": "Please sign in."}, status_code=401)
    return redirect(request, "login")


# Routes are plain `def` (not async): FastAPI runs them in a threadpool,
# which suits the blocking sqlite3 / openpyxl / OpenAI calls.
for module in (pages, auth, profile, transactions):
    app.include_router(module.router)

# JSON API used by the React frontend
for module in (auth, profile, transactions):
    app.include_router(module.api_router, prefix="/api")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", port=5003, reload=True)
