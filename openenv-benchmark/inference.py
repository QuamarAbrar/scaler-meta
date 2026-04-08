"""
inference.py — Baseline runner for the Frontend Engineering OpenEnv benchmark.

Loops through all 3 tasks, sends the broken code + grading criteria to an
OpenAI-compatible model, parses the response, and submits it for grading.

Usage:
    export OPENAI_API_KEY="sk-..."
    python inference.py
"""

from __future__ import annotations

import os
import sys
import textwrap

# Ensure sibling modules (environment.py) are always importable,
# regardless of the working directory or IDE source-root config.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from openai import OpenAI

from environment import FrontendEvalEnv, Action, Observation, TASKS


def build_system_prompt() -> str:
    return textwrap.dedent("""\
        You are an Elite Senior Creative Technologist specializing in frontend engineering.
        You will receive a broken or incomplete code snippet and a set of grading criteria.
        
        Your job:
        1. Read the task description carefully.
        2. Fix or rewrite the code to satisfy ALL grading criteria.
        3. Return ONLY the corrected code — no explanations, no markdown fences, no commentary.
        
        Rules:
        - Do NOT import any external UI component libraries (@mui/material, @chakra-ui, antd, etc.).
        - Use only Tailwind CSS classes, vanilla CSS, or GSAP as specified.
        - The output must be production-ready code that a grader can score by token matching.
    """)


def build_user_prompt(obs: Observation) -> str:
    return textwrap.dedent(f"""\
        ## TASK: {obs.task_difficulty} — {obs.task_description}
        
        ### Current Code (Broken/Incomplete):
        ```
        {obs.current_code_state}
        ```
        
        ### Feedback from last attempt:
        {obs.feedback}
        
        ### Instructions:
        Fix the code above to satisfy ALL grading criteria described in the task.
        Return ONLY the corrected code — no markdown, no explanations.
    """)


def run_benchmark(model: str = "llama-3.3-70b-versatile", max_retries: int = 2) -> dict:
    """Run the full 3-task benchmark and return results dictionary."""
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("Set OPENAI_API_KEY environment variable.")

    client = OpenAI(
        base_url="https://api.groq.com/openai/v1",
        api_key=api_key,
    )
    env = FrontendEvalEnv()

    results: list[dict] = []
    system_prompt = build_system_prompt()

    print("=" * 72)
    print("  Frontend Engineering OpenEnv Benchmark — Baseline Inference")
    print(f"  Model: {model}")
    print("=" * 72)

    for task_id in range(len(TASKS)):
        task = TASKS[task_id]
        print(f"\n{'─' * 72}")
        print(f"  Task {task_id}: {task['difficulty']} — {task['description'][:60]}...")
        print(f"{'─' * 72}")

        obs = env.reset(task_id=task_id)

        best_score = 0.0
        best_info = None

        for attempt in range(1, max_retries + 1):
            print(f"\n  Attempt {attempt}/{max_retries}...")

            user_prompt = build_user_prompt(obs)

            try:
                response = client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=0.1,
                    max_tokens=4096,
                )

                code_payload = response.choices[0].message.content or ""

                # Strip markdown code fences if the model wraps them
                code_payload = code_payload.strip()
                if code_payload.startswith("```"):
                    lines = code_payload.split("\n")
                    # Remove first and last line (fences)
                    if lines[0].startswith("```"):
                        lines = lines[1:]
                    if lines and lines[-1].strip() == "```":
                        lines = lines[:-1]
                    code_payload = "\n".join(lines)

                action = Action(task_id=task_id, code_payload=code_payload)
                obs, reward, done, info = env.step(action)

                print(f"    Score:  {reward:.4f}")
                print(f"    Done:   {done}")
                print(f"    Breakdown: {info.score_breakdown}")
                if info.syntax_errors:
                    for err in info.syntax_errors:
                        print(f"    ⚠ {err}")

                if reward > best_score:
                    best_score = reward
                    best_info = info

                if done and reward >= 1.0:
                    print(f"  ✓ PERFECT SCORE on attempt {attempt}!")
                    break

                if done:
                    # Reset for next attempt
                    obs = env.reset(task_id=task_id)

            except Exception as e:
                print(f"    ERROR: {e}")
                continue

        results.append({
            "task_id": task_id,
            "difficulty": task["difficulty"],
            "best_score": best_score,
            "info": best_info,
        })

    # ── Summary ──────────────────────────────────────────────────────────
    print(f"\n{'=' * 72}")
    print("  BENCHMARK RESULTS SUMMARY")
    print(f"{'=' * 72}")

    total = 0.0
    for r in results:
        total += r["best_score"]
        status = "✓ PASS" if r["best_score"] >= 1.0 else "✗ FAIL"
        print(f"  Task {r['task_id']} ({r['difficulty']:6s}): {r['best_score']:.4f}  {status}")

    avg = total / len(results)
    print(f"\n  Average Score: {avg:.4f}")
    print(f"  Total Score:   {total:.4f} / {len(results):.1f}")
    print(f"{'=' * 72}")

    return {
        "results": results,
        "average_score": avg,
        "total_score": total,
    }


if __name__ == "__main__":
    model = os.environ.get("OPENENV_MODEL", "llama-3.3-70b-versatile")
    retries = int(os.environ.get("OPENENV_RETRIES", "2"))
    summary = run_benchmark(model=model, max_retries=retries)
    if summary:
        print("Final JSON returned correctly")
