"""
routes.py - FastAPI router for the OpenWebEnv Engine.

Exposes three endpoints:
  POST /reset  → Initialise or restart a project.
  POST /step   → Submit an agent action for the current phase.
  GET  /state  → Retrieve the current environment state (for dashboard polling).
"""

from fastapi import APIRouter, HTTPException, Header, Depends
from fastapi.responses import JSONResponse
from starlette.responses import StreamingResponse
import os
from dotenv import load_dotenv

load_dotenv()
OPENENV_SECRET = os.getenv("OPENENV_SECRET", "super-secret-default")

from env import OpenWebEnv, EnvError, PHASE_PROMPTS
from schemas import ResetRequest, StepRequest, EnvStateResponse, PromptRequest, GenerateRequest
import llm_router
import generator

router = APIRouter()

# Module-level singleton — shared across all requests in the same process.
env = OpenWebEnv()

def verify_api_key(x_api_key: str = Header(..., description="Authentication Token")):
    if x_api_key != OPENENV_SECRET:
        raise HTTPException(status_code=401, detail="Invalid API Key")
    return x_api_key



@router.post("/v1/reset", response_model=EnvStateResponse, summary="Reset the environment")
async def reset(body: ResetRequest, api_key: str = Depends(verify_api_key)) -> EnvStateResponse:
    """
    Wipe all generated files and restart the environment with new project parameters.

    Returns the initial state and the Phase 1 instruction prompt for the agent.
    """
    state, prompt = env.reset(brand_name=body.brand_name, purpose=body.purpose)
    # Store aesthetic_preset in state dynamically if needed later, but standard env takes brand_name/purpose.
    return EnvStateResponse(state=state, message=prompt)


@router.post("/v1/generate", summary="Autonomously generate a complete landing page")
async def generate(body: GenerateRequest):
    """
    Autonomously runs all 4 phases using the LLM to generate a complete site.
    Streams SSE progress events in real-time.
    """
    return StreamingResponse(
        generator.auto_generate(
            brand=body.brand_name,
            purpose=body.purpose,
            model=body.model,
            api_key=body.api_key,
            env=env
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )


@router.post("/v1/step", response_model=EnvStateResponse, summary="Submit an agent action")
async def step(body: StepRequest, api_key: str = Depends(verify_api_key)) -> EnvStateResponse:
    """
    Process the agent's action payload for the current phase. Requires x-api-key Authentication.
    """
    try:
        current_phase = env.get_state().get("current_phase", 0)
        if current_phase < 1 or current_phase > 4:
            raise EnvError("Cannot step from an inactive phase.")
            
        # Spec Validation
        if current_phase == 1:
            if not body.brand_name or not body.purpose or not body.aesthetic_preset:
                if not body.action_payload:
                    raise HTTPException(status_code=400, detail="Phase 1 must include brand_name, purpose, and aesthetic_preset.")
        else: # Phase 2-4
            if not body.code_string and not body.component_logic:
                if not body.action_payload:
                    raise HTTPException(status_code=400, detail="Phase 2-4 must include code_string or component_logic payload.")

        # If LLM execution is requested by the UI (fallback / legacy), run it:
        payload = body.action_payload
        if payload is None:
            # Reconstruct legacy payload from the new fields for the internal env state
            if current_phase == 1:
                payload = {
                    "value_propositions": ["Auto"],
                    "wireframe_constraints": {"preset": body.aesthetic_preset}
                }
            elif current_phase == 2:
                payload = {"layout_code": body.code_string or body.component_logic or "<div>Scaffold</div>"}
            elif current_phase == 3:
                payload = {
                    "styles": body.code_string or body.component_logic or "/* Midnight Luxe Styles */",
                    "palette": {
                        "background": "#0D0D12",
                        "surface": "#16161E",
                        "accent": "#C9A84C",
                        "text": "#FAF8F5",
                        "muted": "#8A8A9A"
                    },
                    "typography": {
                        "heading": "Instrument Serif, Georgia, serif",
                        "body": "Syne, sans-serif",
                        "mono": "JetBrains Mono, monospace",
                        "scale": "1.25"
                    }
                }
            elif current_phase == 4:
                payload = {"animations_interactions": body.code_string or body.component_logic or "/* GSAP Animations */"}

        state, next_prompt = env.step(payload)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return EnvStateResponse(state=state, message=next_prompt)


@router.post("/prompt", response_model=EnvStateResponse, summary="Submit natural language edit")
async def prompt_iterative(body: PromptRequest) -> EnvStateResponse:
    """
    Takes a natural language prompt from the user and patches the current site state via LLM.
    Updates the environment and rewrites the preview files.
    """
    try:
        current_state = env.get_state()
        if current_state.get("current_phase", 0) == 0:
            raise EnvError("Must initialise project before prompting.")
            
        updated_state, msg = llm_router.handle_iterative_prompt(
            prompt_text=body.prompt,
            env_state=current_state,
            model=body.model,
            api_key=body.api_key
        )
        
        # Override environment state entirely and trigger file writes
        env.state = updated_state
        env._write_preview(updated_state.get("code_buffer", {}), updated_state.get("current_phase", 0))
        
        # If successful, re-write all generated files based on state (mock phase update trick)
        # Using Phase 2,3,4 saves
        if updated_state.get("code_buffer", {}).get("layout_code"):
            env._write_preview(updated_state["code_buffer"], 2)
        if updated_state.get("code_buffer", {}).get("styles"):
            env._write_preview(updated_state["code_buffer"], 3)
        if updated_state.get("code_buffer", {}).get("animations_interactions"):
            env._write_preview(updated_state["code_buffer"], 4)
            
        phase = updated_state.get("current_phase", 4)
        next_prompt = PHASE_PROMPTS.get(phase, PHASE_PROMPTS.get(5))
        
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return EnvStateResponse(state=env.state, message=f"Prompt applied: {msg}")


@router.get("/state", response_model=EnvStateResponse, summary="Get current environment state")
async def get_state() -> EnvStateResponse:
    """
    Return the full JSON state of the environment.

    Intended for the frontend dashboard to poll and visualise live progress.
    """
    state = env.get_state()
    phase = state.get("current_phase", 0)
    message = (
        "Environment not yet initialised. Call POST /reset to begin."
        if phase == 0
        else f"Currently in Phase {phase}. Awaiting agent step() call."
        if phase <= 4
        else "Pipeline complete. All phases finalised."
    )
    return EnvStateResponse(state=state, message=message)
