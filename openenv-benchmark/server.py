"""
server.py — FastAPI wrapper for the FrontendEvalEnv.

Exposes the OpenEnv lifecycle (reset, step, state) via HTTP endpoints
for deployment on Hugging Face Spaces (port 7860).
"""

from __future__ import annotations

import os
import sys
from typing import Any, Dict

# Ensure sibling modules (environment.py) are always importable.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from environment import FrontendEvalEnv, Action, Observation, Info, grade_submission, TASKS
from inference import run_benchmark


app = FastAPI(
    title="Frontend Engineering OpenEnv Benchmark",
    version="1.0.0",
    description="RL benchmark for evaluating LLM agents on frontend engineering tasks.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

env = FrontendEvalEnv()


# ── Request / Response Models ───────────────────────────────────────────────

class ResetRequest(BaseModel):
    task_id: int = Field(0, ge=0, le=2, description="Task to initialize (0=Easy, 1=Medium, 2=Hard)")


class StepRequest(BaseModel):
    task_id: int = Field(..., ge=0, le=2, description="Must match active task")
    code_payload: str = Field(..., min_length=1, description="Agent's code submission")


class StepResponse(BaseModel):
    observation: Observation
    reward: float
    done: bool
    info: Info


class GraderRequest(BaseModel):
    task_id: int = Field(..., ge=0, le=2, description="Active task index")
    code_payload: str = Field(..., min_length=1, description="Code to be graded")


# ── Endpoints ───────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "healthy", "environment": "Frontend-Engineering-Env-v1"}


@app.post("/reset", response_model=Observation)
async def reset(body: ResetRequest):
    """Reset the environment for a specific task."""
    try:
        obs = env.reset(task_id=body.task_id)
        return obs
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/state")
async def state():
    """Return current environment state snapshot."""
    return env.state()


@app.post("/step", response_model=StepResponse)
async def step(body: StepRequest):
    """Submit an action and receive graded feedback."""
    try:
        action = Action(task_id=body.task_id, code_payload=body.code_payload)
        obs, reward, done, info = env.step(action)
        return StepResponse(observation=obs, reward=reward, done=done, info=info)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/tasks")
async def tasks():
    """Return list of tasks and the action schema."""
    return {
        "tasks": TASKS,
        "action_schema": Action.model_json_schema()
    }


@app.post("/grader", response_model=Info)
async def grader(body: GraderRequest):
    """Return grader score directly for a given payload without updating state."""
    try:
        # grade_submission is stateless
        return grade_submission(body.task_id, body.code_payload)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/baseline")
async def baseline():
    """Trigger inference script and return baseline score for all 3 tasks."""
    try:
        return run_benchmark()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=7860)
