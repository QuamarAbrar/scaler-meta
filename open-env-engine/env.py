"""
env.py - OpenWebEnv Core Environment

Manages state, phase transitions, file I/O, and hallucination protection
for the AI-driven web design pipeline.
"""

import os
import json
import shutil
from typing import Any, Dict, Optional, Tuple

# Directory where generated web artifacts are written for live preview
PREVIEW_DIR = os.path.join(os.path.dirname(__file__), "preview")

# Phase metadata used for validation and prompt generation
PHASE_META: Dict[int, Dict[str, Any]] = {
    1: {
        "name": "Planning",
        "description": "Data Gathering & Planning",
        "required_keys": ["value_propositions", "wireframe_constraints"],
        "output_file": None,
    },
    2: {
        "name": "Scaffolding",
        "description": "HTML/React Layout Scaffolding",
        "required_keys": ["layout_code"],
        "output_file": "index.html",
    },
    3: {
        "name": "Styling",
        "description": "Design System & CSS Application",
        "required_keys": ["styles", "palette", "typography"],
        "output_file": "styles.css",
    },
    4: {
        "name": "Animation & Polish",
        "description": "GSAP Animations, Noise Overlays & Micro-interactions",
        "required_keys": ["animations_interactions"],
        "output_file": "animations.js",
    },
}

PHASE_PROMPTS: Dict[int, str] = {
    1: (
        "Begin Phase 1 — Planning. Output a JSON payload containing:\n"
        "  - 'value_propositions': A list of exactly 3 unique value props for the brand.\n"
        "  - 'wireframe_constraints': A JSON object describing layout constraints (e.g., grid, dvh splits).\n"
        "Do NOT generate any HTML, CSS, or JS. Planning only."
    ),
    2: (
        "Phase 1 confirmed. Begin Phase 2 — Scaffolding. Output a JSON payload containing:\n"
        "  - 'layout_code': The raw HTML or JSX layout (100dvh splits, 12-column grids, semantic structure).\n"
        "Do NOT apply colours, fonts, or animations yet."
    ),
    3: (
        "Phase 2 confirmed. Begin Phase 3 — Styling. Output a JSON payload containing:\n"
        "  - 'styles': The full CSS/styled-component declarations for the design system.\n"
        "  - 'palette': An object mapping colour roles (e.g. background, accent, text) to hex values.\n"
        "  - 'typography': An object with font families and scale definitions.\n"
        "Do NOT add animations or scripting yet."
    ),
    4: (
        "Phase 3 confirmed. Begin Phase 4 — Animation & Polish. Output a JSON payload containing:\n"
        "  - 'animations_interactions': JavaScript (GSAP) code implementing scroll triggers, noise overlays, "
        "and magnetic micro-interactions.\n"
        "This is the final phase. Make every detail feel like a digital instrument."
    ),
    5: "Pipeline complete. All 4 phases have been validated and written to the preview directory.",
}


class EnvError(Exception):
    """Raised when an invalid action is attempted against the environment state."""


class OpenWebEnv:
    """
    OpenWebEnv — A Gym-style environment that manages an AI agent's iterative
    web design process through 4 strictly ordered phases.

    Attributes:
        state (dict): The canonical state dictionary for the environment.
    """

    def __init__(self) -> None:
        self.state: Dict[str, Any] = self._blank_state()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def reset(self, brand_name: str, purpose: str) -> Tuple[Dict[str, Any], str]:
        """
        Reset the environment to a clean initial state.

        Wipes the preview/ output directory and reinitialises the state dict
        with the provided brand metadata.

        Args:
            brand_name: The name of the brand being designed for.
            purpose:    A short description of the website's business purpose.

        Returns:
            A tuple of (initial_state, agent_prompt) where agent_prompt
            instructs the agent to begin Phase 1.
        """
        self._wipe_preview()
        self.state = self._blank_state(brand_name=brand_name, purpose=purpose)
        self.state["current_phase"] = 1
        prompt = f"Project initialised for '{brand_name}' — {purpose}.\n\n{PHASE_PROMPTS[1]}"
        return self.state, prompt

    def step(self, action_payload: Dict[str, Any]) -> Tuple[Dict[str, Any], str]:
        """
        Process one agent action and transition the environment to the next phase.

        Validates the payload against the current phase requirements, writes any
        generated code to the preview directory, and returns updated state + the
        next instruction prompt for the agent.

        Args:
            action_payload: The JSON payload produced by the agent.

        Returns:
            A tuple of (updated_state, next_prompt).

        Raises:
            EnvError: If phase validation fails or an out-of-sequence action is
                      detected.
        """
        current = self.state["current_phase"]

        if current < 1 or current > 4:
            raise EnvError(
                f"Environment is not in an active phase (current_phase={current}). "
                "Call /reset first."
            )

        # ---- Hallucination Guard -------------------------------------------
        self._validate_sequence(action_payload, current)

        # ---- Payload Validation --------------------------------------------
        self._validate_payload(action_payload, current)

        # ---- State Update --------------------------------------------------
        self._apply_payload(action_payload, current)

        # ---- File I/O ------------------------------------------------------
        self._write_preview(action_payload, current)

        # ---- Phase Transition ----------------------------------------------
        self.state["current_phase"] += 1
        next_phase = self.state["current_phase"]

        next_prompt = PHASE_PROMPTS.get(next_phase, PHASE_PROMPTS[5])
        return self.state, next_prompt

    def get_state(self) -> Dict[str, Any]:
        """Return a deep copy of the current environment state as a plain dict."""
        return dict(self.state)

    # ------------------------------------------------------------------
    # Private Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _blank_state(brand_name: Optional[str] = None, purpose: Optional[str] = None) -> Dict[str, Any]:
        return {
            "current_phase": 0,
            "brand_data": {
                "brand_name": brand_name,
                "purpose": purpose,
            },
            "design_system": {
                "palette": None,
                "typography": None,
                "value_propositions": None,
                "wireframe_constraints": None,
            },
            "code_buffer": {
                "layout_code": None,
                "styles": None,
                "animations_interactions": None,
            },
        }

    def _validate_sequence(self, payload: Dict[str, Any], current_phase: int) -> None:
        """
        Detect hallucination — agent trying to execute a future-phase action
        while still in an earlier phase.
        """
        future_phase_keys: Dict[int, list] = {
            2: ["layout_code"],
            3: ["styles", "palette", "typography"],
            4: ["animations_interactions"],
        }

        for phase, keys in future_phase_keys.items():
            if phase > current_phase:
                for key in keys:
                    if key in payload:
                        current_name = PHASE_META[current_phase]["name"]
                        future_name = PHASE_META[phase]["name"]
                        raise EnvError(
                            f"Out of Sequence: Please finalize {current_name} before "
                            f"attempting {future_name}. "
                            f"(Detected key '{key}' for Phase {phase} while in Phase {current_phase}.)"
                        )

    def _validate_payload(self, payload: Dict[str, Any], phase: int) -> None:
        """Ensure all required keys for the current phase are present."""
        required = PHASE_META[phase]["required_keys"]
        missing = [k for k in required if k not in payload or payload[k] in (None, "", [], {})]
        if missing:
            phase_name = PHASE_META[phase]["name"]
            raise EnvError(
                f"Phase {phase} ({phase_name}) validation failed. "
                f"Missing required fields: {missing}."
            )

    def _apply_payload(self, payload: Dict[str, Any], phase: int) -> None:
        """Merge validated payload into the environment state."""
        if phase == 1:
            self.state["design_system"]["value_propositions"] = payload["value_propositions"]
            self.state["design_system"]["wireframe_constraints"] = payload["wireframe_constraints"]
        elif phase == 2:
            self.state["code_buffer"]["layout_code"] = payload["layout_code"]
        elif phase == 3:
            self.state["design_system"]["palette"] = payload["palette"]
            self.state["design_system"]["typography"] = payload["typography"]
            self.state["code_buffer"]["styles"] = payload["styles"]
        elif phase == 4:
            self.state["code_buffer"]["animations_interactions"] = payload["animations_interactions"]

    def _write_preview(self, payload: Dict[str, Any], phase: int) -> None:
        """Write generated code artefacts to the preview/ directory."""
        os.makedirs(PREVIEW_DIR, exist_ok=True)

        if phase == 2:
            # Write base HTML, injecting a reference to our style/script files
            html = payload["layout_code"]
            if "<link" not in html and "styles.css" not in html:
                html = html.replace(
                    "</head>",
                    '  <link rel="stylesheet" href="styles.css">\n</head>',
                    1,
                )
            if "<script" not in html and "animations.js" not in html:
                html = html.replace(
                    "</body>",
                    '  <script src="animations.js"></script>\n</body>',
                    1,
                )
            self._write_file("index.html", html)

        elif phase == 3:
            self._write_file("styles.css", payload["styles"])
            # Patch index.html to embed the palette as CSS custom properties
            palette = payload.get("palette", {})
            if palette:
                css_vars = ":root {\n" + "".join(
                    f"  --color-{k}: {v};\n" for k, v in palette.items()
                ) + "}\n\n"
                self._prepend_file("styles.css", css_vars)

        elif phase == 4:
            self._write_file("animations.js", payload["animations_interactions"])

    def _write_file(self, filename: str, content: str) -> None:
        path = os.path.join(PREVIEW_DIR, filename)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)

    def _prepend_file(self, filename: str, prefix: str) -> None:
        path = os.path.join(PREVIEW_DIR, filename)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as fh:
                existing = fh.read()
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(prefix + existing)

    @staticmethod
    def _wipe_preview() -> None:
        """Delete and recreate the preview directory."""
        if os.path.exists(PREVIEW_DIR):
            shutil.rmtree(PREVIEW_DIR)
        os.makedirs(PREVIEW_DIR, exist_ok=True)
