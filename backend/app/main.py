from fastapi import Depends, FastAPI

from app.auth import require_admin, router as auth_router

app = FastAPI(title="Krikbuzz Live")
app.include_router(auth_router)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/matches/{match_id}/simulate")
def simulate(match_id: str, admin=Depends(require_admin)):
    return {"message": "Simulator arrives in Step 5"}