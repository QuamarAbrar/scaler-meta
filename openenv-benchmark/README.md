# Frontend Engineering OpenEnv Benchmark

> **`Frontend-Engineering-Env-v1`** — An OpenEnv-compliant RL environment for evaluating LLM agents on high-fidelity frontend engineering tasks.

---

## Overview

This benchmark tests an LLM agent's ability to perform real-world frontend debugging and implementation across 3 difficulty tiers. Each task presents broken or incomplete code that the agent must fix to satisfy programmatic grading criteria.

| Task | Difficulty | Objective | Grading Tokens |
|------|-----------|-----------|---------------|
| 0 | **Easy** | Fix a broken hero layout to 12-column CSS Grid | `grid`, `grid-cols-12`, `col-span-7` |
| 1 | **Medium** | Apply the "Midnight Luxe" design system | `#0D0D12`, `#C9A84C`, `font-serif-italic`, `backdrop-blur` |
| 2 | **Hard** | Inject cinematic GSAP 3 animations | `gsap.context()`, `matchMedia(prefers-reduced-motion)`, `power4.out`, `ScrollTrigger`, `stagger:` |

---

## Environment Spaces

### Observation Space (what the agent sees)

```python
class Observation(BaseModel):
    current_code_state: str    # The broken/incomplete code to fix
    feedback: str              # Grader feedback from previous step
    task_id: int               # Active task index (0, 1, 2)
    task_difficulty: str       # "Easy" | "Medium" | "Hard"
    task_description: str      # Human-readable objective
```

### Action Space (what the agent outputs)

```python
class Action(BaseModel):
    task_id: int               # Must match active task_id
    code_payload: str          # The agent's corrected code submission
```

### Reward Function

```
reward = clamp(raw_score + hallucination_penalty, 0.0, 1.0)
```

- **`raw_score`**: Proportion of required tokens found in `code_payload` (0.0–1.0)
- **`hallucination_penalty`**: −0.2 if the agent imports generic UI libraries (`@mui/material`, `@chakra-ui`, `antd`, `react-bootstrap`, `@radix-ui`, `@headlessui`)
- **`done`**: `True` if `reward == 1.0` or step count reaches 5

---

## Grading Criteria

### Task 0 — Easy: Architecture Fix

| Token | Weight | Description |
|-------|--------|-------------|
| `grid` | 0.333 | Parent must use CSS Grid |
| `grid-cols-12` | 0.333 | 12-column grid system |
| `col-span-7` | 0.333 | Content column spans 7/12 |

### Task 1 — Medium: Midnight Luxe Design System

| Token | Weight | Description |
|-------|--------|-------------|
| `#0D0D12` | 0.25 | Dark background hex |
| `#C9A84C` | 0.25 | Gold accent hex |
| `font-serif-italic` | 0.25 | Typography class |
| `backdrop-blur` | 0.25 | Glassmorphism effect |

### Task 2 — Hard: Cinematic GSAP Animation

| Token | Weight | Description |
|-------|--------|-------------|
| `gsap.context()` | 0.20 | Proper cleanup wrapping |
| `matchMedia(prefers-reduced-motion)` | 0.20 | Accessibility compliance |
| `power4.out` | 0.20 | Cinematic easing curve |
| `ScrollTrigger` | 0.20 | Scroll-triggered reveals |
| `stagger:` | 0.20 | Staggered text animation |

---

## Quick Start

### Local Setup

```bash
# Clone and install
cd openenv-benchmark
pip install pydantic openai fastapi uvicorn

# Run baseline inference (requires OPENAI_API_KEY)
export OPENAI_API_KEY="sk-..."
python inference.py

# Or run the API server locally
python server.py
# → http://localhost:7860/docs
```

### Docker Build (Hugging Face Spaces)

```bash
# Build
docker build -t frontend-env-v1 .

# Run
docker run -p 7860:7860 frontend-env-v1

# Access
open http://localhost:7860/docs
```

### API Usage

```bash
# Reset to Task 0 (Easy)
curl -X POST http://localhost:7860/reset \
  -H "Content-Type: application/json" \
  -d '{"task_id": 0}'

# Submit a solution
curl -X POST http://localhost:7860/step \
  -H "Content-Type: application/json" \
  -d '{"task_id": 0, "code_payload": "<section class=\"grid grid-cols-12\"><div class=\"col-span-7\">...</div></section>"}'

# Check state
curl http://localhost:7860/state
```

---

## Programmatic Usage

```python
from environment import FrontendEvalEnv, Action

env = FrontendEvalEnv()

# Reset to Easy task
obs = env.reset(task_id=0)
print(obs.task_description)
print(obs.current_code_state)

# Submit a fix
action = Action(
    task_id=0,
    code_payload='<section class="grid grid-cols-12"><div class="col-span-7">Content</div></section>'
)
obs, reward, done, info = env.step(action)

print(f"Reward: {reward}")       # 0.0–1.0
print(f"Done: {done}")           # True if perfect or max steps
print(f"Breakdown: {info.score_breakdown}")
print(f"Errors: {info.syntax_errors}")
```

---

## File Structure

```
openenv-benchmark/
├── environment.py     # Core engine: models, graders, reward function
├── openenv.yaml       # OpenEnv CLI metadata spec
├── inference.py       # Baseline runner (OpenAI API)
├── server.py          # FastAPI wrapper for HF Spaces
├── Dockerfile         # Container for deployment
└── README.md          # This file
```

---

## Environment Configuration

| Parameter | Value |
|-----------|-------|
| Name | `Frontend-Engineering-Env-v1` |
| Tasks | 3 (Easy, Medium, Hard) |
| Max Steps | 5 per task |
| Score Range | 0.0–1.0 |
| Penalty | −0.2 for hallucinated UI imports |
| Python | ≥ 3.10 |
| Dependencies | `pydantic`, `openai`, `fastapi`, `uvicorn` |

---

## License

MIT
