from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from app.routers import auth, pages
from app.db import init_db
import os

app = FastAPI(
    title="Premium Auth System",
    description="A sleek FastAPI auth system powered by uv",
    version="1.0.0",
)

# Initialize DB (creates tables) — safe to call on startup
init_db()

# Create static directory if it doesn't exist
os.makedirs(os.path.join("app", "static", "css"), exist_ok=True)

# Mount static files
app.mount("/static", StaticFiles(directory=os.path.join("app", "static")), name="static")

# Include routers
app.include_router(auth.router)
app.include_router(pages.router)

@app.get("/health")
async def health_check():
    return {"status": "ok"}
