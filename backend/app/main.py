from fastapi import FastAPI

app = FastAPI(title="Krikbuzz Live")

@app.get("/api/health")
def health():
    return {"status": "ok"}