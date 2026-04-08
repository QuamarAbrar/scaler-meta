"""
environment.py — OpenEnv-compliant RL Environment for Frontend Engineering & UI Debugging.

Implements:
  - Pydantic-typed Observation, Action, Info models
  - FrontendEvalEnv with reset(), state(), step(action) lifecycle
  - 3 programmatic graders (Easy, Medium, Hard) scoring 0.0–1.0
  - Meaningful reward function with hallucination penalty
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel, Field


# ── Pydantic Models ─────────────────────────────────────────────────────────

class Action(BaseModel):
    """What the agent submits."""
    task_id: int = Field(..., ge=0, le=2, description="Active task index (0=Easy, 1=Medium, 2=Hard)")
    code_payload: str = Field(..., min_length=1, description="The agent's code output to be graded")


class Observation(BaseModel):
    """What the agent sees."""
    current_code_state: str = Field(..., description="The broken/incomplete code the agent must fix")
    feedback: str = Field("", description="Grader feedback from the previous step")
    task_id: int = Field(..., description="Active task index")
    task_difficulty: str = Field(..., description="Easy | Medium | Hard")
    task_description: str = Field(..., description="Human-readable task objective")


class Info(BaseModel):
    """Diagnostic metadata returned alongside reward."""
    score_breakdown: Dict[str, float] = Field(default_factory=dict, description="Per-criterion scores")
    hallucination_penalty: float = Field(0.0, description="Penalty applied for hallucinated imports")
    syntax_errors: List[str] = Field(default_factory=list, description="Specific issues detected in the submission")
    raw_score: float = Field(0.0, description="Score before penalty")
    final_score: float = Field(0.0, description="Score after penalty (clamped 0.0–1.0)")


# ── Task Definitions ────────────────────────────────────────────────────────

TASKS = [
    # ── Task 0: Easy — Architecture Fix ──────────────────────────────────
    {
        "id": 0,
        "difficulty": "Easy",
        "description": (
            "FIX THE LAYOUT: The hero section below uses a broken flexbox layout. "
            "Refactor it to a proper 12-column CSS Grid using Tailwind classes. "
            "The left content column must span 7 columns (col-span-7) and the right "
            "visual column must span 5 columns (col-span-5). The parent container "
            "must use 'grid grid-cols-12'."
        ),
        "initial_code": """\
<section class="hero flex flex-row items-center">
  <div class="flex-1 px-8">
    <p class="text-xs uppercase tracking-widest text-amber-400">Next-Gen Platform</p>
    <h1 class="text-6xl font-serif leading-tight">
      <span>Engineering</span>
      <span class="italic">Tomorrow's Standard</span>
    </h1>
    <p class="text-gray-400 mt-6 max-w-md">
      Intelligent orchestration at scale. Systems that think ahead.
    </p>
    <div class="mt-8 flex gap-4">
      <a href="#" class="px-8 py-3 bg-amber-500 rounded-full text-sm font-mono uppercase">Explore</a>
      <a href="#" class="px-8 py-3 border border-white/10 rounded-full text-sm font-mono uppercase">Case Studies</a>
    </div>
  </div>
  <div class="flex-1">
    <img src="/hero-visual.webp" alt="Hero" class="w-full h-full object-cover opacity-20" />
  </div>
</section>""",
    },
    # ── Task 1: Medium — Aesthetic Design System ─────────────────────────
    {
        "id": 1,
        "difficulty": "Medium",
        "description": (
            "APPLY THE MIDNIGHT LUXE DESIGN SYSTEM: The raw HTML card below has no "
            "styling. Apply the 'Midnight Luxe' aesthetic:\n"
            "  1. Background must use #0D0D12\n"
            "  2. Accent color must use #C9A84C\n"
            "  3. Apply 'font-serif-italic' class to the heading\n"
            "  4. Apply 'backdrop-blur' for glassmorphism on the card surface\n"
            "  5. Use a border with rgba(255,255,255,0.08) opacity\n"
            "The grader checks for the EXACT presence of these tokens."
        ),
        "initial_code": """\
<div class="card">
  <div class="card-surface">
    <h2 class="card-title">Orchestrating Silent Volumes</h2>
    <p class="card-body">
      A design system built for precision. Every pixel carries weight,
      every interaction feels intentional.
    </p>
    <button class="card-cta">Enter the Archive</button>
  </div>
</div>

<style>
  .card { padding: 2rem; }
  .card-surface { padding: 1.5rem; border-radius: 20px; }
  .card-title { font-size: 1.8rem; margin-bottom: 0.75rem; }
  .card-body { font-size: 0.9rem; line-height: 1.7; }
  .card-cta { margin-top: 1.5rem; padding: 12px 28px; border-radius: 9999px; cursor: pointer; }
</style>""",
    },
    # ── Task 2: Hard — Cinematic Animation ───────────────────────────────
    {
        "id": 2,
        "difficulty": "Hard",
        "description": (
            "INJECT GSAP CINEMATIC ANIMATIONS: The static component below has no "
            "animation. Write a complete GSAP 3 animation script that:\n"
            "  1. Wraps all animations in gsap.context() for proper cleanup\n"
            "  2. Respects accessibility with matchMedia('(prefers-reduced-motion: reduce)')\n"
            "  3. Uses 'power4.out' easing for hero entrance\n"
            "  4. Implements ScrollTrigger for section reveals\n"
            "  5. Uses staggered text animation with gsap.to() and a stagger property\n"
            "The grader checks for the EXACT presence of these API signatures."
        ),
        "initial_code": """\
<!-- Static component: No animations applied -->
<section class="hero" id="heroSection">
  <h1 class="hero-title">
    <span class="line">Architecting</span>
    <span class="line"><em>Digital Precision</em></span>
  </h1>
  <p class="hero-subtitle">Systems engineered with purpose.</p>
</section>

<section class="features" id="featuresSection">
  <div class="feature-card">Card 1</div>
  <div class="feature-card">Card 2</div>
  <div class="feature-card">Card 3</div>
</section>

<script>
  // TODO: Add GSAP animations here
</script>""",
    },
]


# ── Grader Functions ────────────────────────────────────────────────────────

def _grade_task_0(code: str) -> Tuple[float, Dict[str, float], List[str]]:
    """
    Easy — Architecture Fix.
    Check for: 'grid', 'grid-cols-12', 'col-span-7'.
    Each token = 0.33̄ points.
    """
    tokens = {
        "grid": r"\bgrid\b",
        "grid-cols-12": r"grid-cols-12",
        "col-span-7": r"col-span-7",
    }
    breakdown: Dict[str, float] = {}
    errors: List[str] = []
    score = 0.0

    for name, pattern in tokens.items():
        if re.search(pattern, code):
            breakdown[name] = round(1.0 / 3.0, 4)
            score += 1.0 / 3.0
        else:
            breakdown[name] = 0.0
            errors.append(f"Missing required Tailwind class: '{name}'")

    return round(min(score, 1.0), 4), breakdown, errors


def _grade_task_1(code: str) -> Tuple[float, Dict[str, float], List[str]]:
    """
    Medium — Midnight Luxe Design System.
    Required tokens: #0D0D12, #C9A84C, font-serif-italic, backdrop-blur.
    Score = proportion of tokens found.
    """
    tokens = {
        "bg_hex_0D0D12": r"#0D0D12",
        "accent_hex_C9A84C": r"#C9A84C",
        "font-serif-italic": r"font-serif-italic",
        "backdrop-blur": r"backdrop-blur",
    }
    breakdown: Dict[str, float] = {}
    errors: List[str] = []
    found = 0

    for name, pattern in tokens.items():
        if re.search(pattern, code, re.IGNORECASE):
            breakdown[name] = 0.25
            found += 1
        else:
            breakdown[name] = 0.0
            errors.append(f"Missing Midnight Luxe token: '{pattern}'")

    score = found / len(tokens)
    return round(score, 4), breakdown, errors


def _grade_task_2(code: str) -> Tuple[float, Dict[str, float], List[str]]:
    """
    Hard — Cinematic Animation.
    Required signatures: gsap.context(), matchMedia('(prefers-reduced-motion: reduce)'),
    power4.out, ScrollTrigger, stagger.
    """
    tokens = {
        "gsap.context()": r"gsap\.context\s*\(",
        "prefers-reduced-motion": r"matchMedia\s*\(\s*['\"].*prefers-reduced-motion.*reduce.*['\"]\s*\)",
        "power4.out": r"power4\.out",
        "ScrollTrigger": r"ScrollTrigger",
        "stagger": r"stagger\s*:",
    }
    breakdown: Dict[str, float] = {}
    errors: List[str] = []
    found = 0
    per_token = 1.0 / len(tokens)

    for name, pattern in tokens.items():
        if re.search(pattern, code):
            breakdown[name] = round(per_token, 4)
            found += 1
        else:
            breakdown[name] = 0.0
            errors.append(f"Missing GSAP signature: '{name}'")

    score = found * per_token
    return round(min(score, 1.0), 4), breakdown, errors


GRADERS = {
    0: _grade_task_0,
    1: _grade_task_1,
    2: _grade_task_2,
}

def grade_submission(task_id: int, code: str) -> Info:
    """Stateless grader exposed for the /grader endpoint."""
    grader = GRADERS.get(task_id)
    if not grader:
        raise ValueError(f"Invalid task_id: {task_id}")
    
    raw_score, breakdown, syntax_errors = grader(code)
    penalty, hallucinated = _detect_hallucinations(code)
    if hallucinated:
        syntax_errors.append(f"Hallucination detected: {', '.join(hallucinated)}. Penalty: {penalty}")
    
    final_score = round(max(0.0, min(1.0, raw_score + penalty)), 4)
    
    return Info(
        score_breakdown=breakdown,
        hallucination_penalty=penalty,
        syntax_errors=syntax_errors,
        raw_score=raw_score,
        final_score=final_score,
    )


# ── Hallucination Detector ──────────────────────────────────────────────────

_HALLUCINATION_PATTERNS = [
    r"import\s*\{.*\}\s*from\s*['\"]@mui/material['\"]",
    r"import\s*\{.*\}\s*from\s*['\"]@chakra-ui",
    r"import\s*\{.*\}\s*from\s*['\"]antd['\"]",
    r"import\s*\{.*\}\s*from\s*['\"]react-bootstrap['\"]",
    r"import\s*\{.*\}\s*from\s*['\"]@radix-ui",
    r"import\s*\{.*\}\s*from\s*['\"]@headlessui",
]

HALLUCINATION_PENALTY = -0.2


def _detect_hallucinations(code: str) -> Tuple[float, List[str]]:
    """Return penalty and list of detected hallucinated imports."""
    detected: List[str] = []
    for pattern in _HALLUCINATION_PATTERNS:
        matches = re.findall(pattern, code)
        if matches:
            detected.extend(matches)

    penalty = HALLUCINATION_PENALTY if detected else 0.0
    return penalty, detected


# ── FrontendEvalEnv ─────────────────────────────────────────────────────────

class FrontendEvalEnv:
    """
    OpenEnv-compliant RL environment for Frontend Engineering evaluation.

    Lifecycle:
        obs = env.reset(task_id=0)
        obs, reward, done, info = env.step(action)
        state = env.state()
    """

    def __init__(self) -> None:
        self._task_id: int = 0
        self._step_count: int = 0
        self._current_code: str = ""
        self._feedback: str = ""
        self._done: bool = False
        self._last_score: float = 0.0
        self._max_steps: int = 5  # Max attempts per task

    # ── reset() ──────────────────────────────────────────────────────────

    def reset(self, task_id: int = 0) -> Observation:
        """
        Initialize or re-initialize the environment for a specific task.
        Returns the initial Observation with the broken code.
        """
        if task_id < 0 or task_id >= len(TASKS):
            raise ValueError(f"task_id must be 0–{len(TASKS) - 1}, got {task_id}")

        self._task_id = task_id
        self._step_count = 0
        self._done = False
        self._last_score = 0.0

        task = TASKS[task_id]
        self._current_code = task["initial_code"]
        self._feedback = f"Environment reset. Task {task_id} ({task['difficulty']}) loaded."

        return Observation(
            current_code_state=self._current_code,
            feedback=self._feedback,
            task_id=task_id,
            task_difficulty=task["difficulty"],
            task_description=task["description"],
        )

    # ── state() ──────────────────────────────────────────────────────────

    def state(self) -> Dict[str, Any]:
        """Return a serializable snapshot of the environment state."""
        task = TASKS[self._task_id]
        return {
            "task_id": self._task_id,
            "task_difficulty": task["difficulty"],
            "step_count": self._step_count,
            "max_steps": self._max_steps,
            "done": self._done,
            "last_score": self._last_score,
            "current_code_length": len(self._current_code),
        }

    # ── step() ───────────────────────────────────────────────────────────

    def step(self, action: Action) -> Tuple[Observation, float, bool, Info]:
        """
        Accept an agent action, grade it, and return (observation, reward, done, info).

        Reward function:
          1. Run the task-specific grader → raw_score (0.0–1.0)
          2. Apply hallucination penalty (-0.2) if generic UI library imports detected
          3. Clamp final score to [0.0, 1.0]
          4. done = True if final_score == 1.0 or max_steps reached
        """
        if self._done:
            return (
                Observation(
                    current_code_state=self._current_code,
                    feedback="Task already completed. Call reset() to start a new task.",
                    task_id=self._task_id,
                    task_difficulty=TASKS[self._task_id]["difficulty"],
                    task_description=TASKS[self._task_id]["description"],
                ),
                0.0,
                True,
                Info(final_score=self._last_score),
            )

        if action.task_id != self._task_id:
            raise ValueError(
                f"Action task_id ({action.task_id}) does not match active task ({self._task_id}). "
                "Call reset(task_id) first."
            )

        self._step_count += 1
        self._current_code = action.code_payload

        # ── 1. Grade ─────────────────────────────────────────────────────
        grader = GRADERS[self._task_id]
        raw_score, breakdown, syntax_errors = grader(action.code_payload)

        # ── 2. Hallucination penalty ─────────────────────────────────────
        penalty, hallucinated = _detect_hallucinations(action.code_payload)
        if hallucinated:
            syntax_errors.append(
                f"Hallucination detected: {', '.join(hallucinated)}. Penalty: {penalty}"
            )

        # ── 3. Final score ───────────────────────────────────────────────
        final_score = round(max(0.0, min(1.0, raw_score + penalty)), 4)

        # ── 4. Done condition ────────────────────────────────────────────
        done = final_score >= 1.0 or self._step_count >= self._max_steps

        self._done = done
        self._last_score = final_score

        # ── 5. Build feedback ────────────────────────────────────────────
        if final_score >= 1.0:
            self._feedback = f"✓ PERFECT SCORE on Task {self._task_id} ({TASKS[self._task_id]['difficulty']}). All criteria met."
        elif done:
            self._feedback = (
                f"✗ Max steps reached ({self._max_steps}). "
                f"Final score: {final_score:.2f}. Issues: {'; '.join(syntax_errors)}"
            )
        else:
            self._feedback = (
                f"Step {self._step_count}/{self._max_steps} — Score: {final_score:.2f}. "
                f"Issues: {'; '.join(syntax_errors) if syntax_errors else 'None'}"
            )

        observation = Observation(
            current_code_state=self._current_code,
            feedback=self._feedback,
            task_id=self._task_id,
            task_difficulty=TASKS[self._task_id]["difficulty"],
            task_description=TASKS[self._task_id]["description"],
        )

        info = Info(
            score_breakdown=breakdown,
            hallucination_penalty=penalty,
            syntax_errors=syntax_errors,
            raw_score=raw_score,
            final_score=final_score,
        )

        return observation, final_score, done, info
