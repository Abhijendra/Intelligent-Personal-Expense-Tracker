import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.api import auth, categories, dashboard, frontend, transactions
from app.core.config import settings
from app.db.db import close_pool, init_db  # , seed_db
from app.services.users import register

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if settings.DEV_USER_EMAIL and settings.DEV_USER_PASSWORD:
        register(
            settings.DEV_USER_NAME or "Dev",
            settings.DEV_USER_EMAIL,
            settings.DEV_USER_PASSWORD.get_secret_value(),
        )
    # seed_db()  # after register(): the sample rows belong to the developer user
    yield
    close_pool()


app = FastAPI(title=settings.PROJECT_NAME, lifespan=lifespan)
app.add_middleware(SessionMiddleware, secret_key=settings.SECRET_KEY.get_secret_value())

# Routes are plain `def` (not async): FastAPI runs them in a threadpool,
# which suits the blocking psycopg / openpyxl / OpenAI calls.
for module in (auth, categories, dashboard, transactions):
    app.include_router(module.router, prefix="/api")

# The built React app. Its catch-all route must come last.
if (frontend.DIST_DIR / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=frontend.DIST_DIR / "assets"), name="assets")
app.include_router(frontend.router)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", port=5003, reload=True, reload_dirs=["app"])
