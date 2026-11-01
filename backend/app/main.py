from fastapi import FastAPI

app = FastAPI(title="CultureSafeOps AI backend")


@app.get("/api/health")
def health() -> dict[str, str]:
    """Test endpoint the frontend calls to confirm the two apps can talk."""
    return {"status": "ok"}
