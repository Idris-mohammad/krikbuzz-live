import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app import simulator
from app.ask import router as ask_router
from app.auth import router as auth_router
from app.chat import router as chat_router
from app.live import router as live_router
from app.matches import router as matches_router
from app.predictions import router as predictions_router
from app.summary import router as summary_router


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(simulator.run()) if simulator.ENABLED else None
    yield
    if task:
        task.cancel()


app = FastAPI(title="Krikbuzz Live", lifespan=lifespan)
app.include_router(ask_router)
app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(matches_router)
app.include_router(live_router)
app.include_router(predictions_router)
app.include_router(summary_router)


@app.get("/api/health")
def health():
    return {"status": "ok"}


# Last, so it never hides an API route.
app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))
