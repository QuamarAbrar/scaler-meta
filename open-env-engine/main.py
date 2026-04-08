"""
main.py - OpenWebEnv Engine Entry Point

Starts the FastAPI application with CORS enabled so the React dashboard
running on localhost:5173 can freely call the API.

Usage:
    python3 main.py
    # or
    uvicorn main:app --reload --port 8000
"""

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import os

from routes import router

app = FastAPI(
    title="OpenWebEnv Engine",
    description=(
        "FastAPI backend that manages an AI agent's iterative web design pipeline "
        "through strict phase transitions: Planning → Scaffolding → Styling → Animation."
    ),
    version="1.0.0",
)

# ---- CORS ----------------------------------------------------------------
# Allow the React dashboard (Vite dev server) to call the API without restrictions.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # Tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---- API Routes ----------------------------------------------------------
app.include_router(router, prefix="")

# ---- Static Preview Mount -----------------------------------------------
# Serve the AI-generated preview/ directory so the dashboard can embed it in an <iframe>.
PREVIEW_DIR = os.path.join(os.path.dirname(__file__), "preview")
os.makedirs(PREVIEW_DIR, exist_ok=True)

app.mount("/preview", StaticFiles(directory=PREVIEW_DIR, html=True), name="preview")


@app.get("/", tags=["Health"])
async def root():
    return {"status": "ok", "message": "OpenWebEnv Engine is running."}


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
