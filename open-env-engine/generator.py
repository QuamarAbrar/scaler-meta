"""
generator.py - Autonomous Site Generation Engine

Runs all 4 phases of the OpenEnv pipeline autonomously using LLM calls.
Yields SSE-compatible progress events for real-time frontend updates.
"""

import json
import asyncio
from typing import AsyncGenerator, Dict, Any, Optional

from env import OpenWebEnv, PHASE_PROMPTS, PHASE_META


# ---- Dynamic Prompt Templates -----------------------------------------------

def build_phase1_prompt(brand: str, purpose: str) -> str:
    return f"""
You are an Elite Senior Creative Technologist. Analyze this brand and create a complete design foundation.

BRAND: {brand}
PURPOSE: {purpose}

Generate a UNIQUE design system tailored to this specific brand. Consider:
- What colors evoke this brand's identity? (Pick a sophisticated, modern palette — NOT generic red/blue/green)
- What typography pairing suits this industry? (Use premium Google Fonts like Instrument Serif, Syne, Space Grotesk, Outfit, etc.)
- What are 3 compelling value propositions for this brand?

MANDATORY OUTPUT — valid JSON only, no markdown:
{{
  "value_propositions": ["Prop 1", "Prop 2", "Prop 3"],
  "wireframe_constraints": {{
    "layout": "12-column asymmetrical grid",
    "hero_position": "bottom-left third",
    "sections": ["hero", "features", "case_studies", "cta", "footer"]
  }},
  "palette": {{
    "background": "#hex",
    "surface": "#hex", 
    "accent": "#hex",
    "text": "#hex",
    "muted": "#hex"
  }},
  "typography": {{
    "heading": "Font Family, fallback",
    "body": "Font Family, fallback",
    "mono": "JetBrains Mono, monospace"
  }},
  "brand_voice": "One sentence describing the brand's tone (e.g. 'Authoritative yet approachable, technical precision with human warmth')"
}}
"""


def build_phase2_prompt(brand: str, purpose: str, phase1_data: Dict) -> str:
    palette = phase1_data.get("palette", {})
    typography = phase1_data.get("typography", {})
    value_props = phase1_data.get("value_propositions", [])
    voice = phase1_data.get("brand_voice", "Professional and sophisticated")

    return f"""
You are an Elite Senior Creative Technologist building a cinematic landing page.

BRAND: {brand}
PURPOSE: {purpose}
VALUE PROPOSITIONS: {json.dumps(value_props)}
BRAND VOICE: {voice}
PALETTE: {json.dumps(palette)}
TYPOGRAPHY: {json.dumps(typography)}

Generate a COMPLETE, production-ready index.html for this brand. Requirements:
1. Include Google Fonts link tags for the typography specified above
2. Include link to styles.css and script tags for GSAP CDN + animations.js
3. SVG noise overlay using feTurbulence (opacity 0.05)
4. Floating Island navbar (pill-shaped, fixed, glassmorphic)
5. Hero section with content in bottom-left third — use poetic, brand-specific headline and subtitle
6. 3 Feature cards section with interactive UI patterns (overlapping card stack, live data feed, grid scheduler)
7. Case studies / archive section with real Unsplash images (use brand-relevant keywords in URLs like ?{brand.lower().replace(' ', '-')})
8. CTA section with radial glow effect
9. Footer with copyright
10. Use real, professional copywriting — NO placeholder text like "Lorem ipsum"
11. All content must be unique to "{brand}" — do NOT use generic text

Use Unsplash images with relevant queries, e.g.: https://images.unsplash.com/photo-[id]?w=1920&q=80
Pick real Unsplash photo IDs that match the brand's industry.

MANDATORY OUTPUT — valid JSON only:
{{
  "layout_code": "<!DOCTYPE html>\\n<html>... COMPLETE HTML ...</html>"
}}
"""


def build_phase3_prompt(brand: str, purpose: str, phase1_data: Dict, html_code: str) -> str:
    palette = phase1_data.get("palette", {})
    typography = phase1_data.get("typography", {})

    return f"""
You are an Elite Senior Creative Technologist building a CSS design system.

BRAND: {brand}
PURPOSE: {purpose}
PALETTE: {json.dumps(palette)}
TYPOGRAPHY: {json.dumps(typography)}

Generate COMPLETE, production-ready CSS (styles.css) for the HTML structure. Requirements:
1. CSS custom properties using the palette above
2. Reset + base styles (box-sizing, smooth scroll, antialiasing)
3. Custom cursor styles (dot + ring)
4. Floating Island navbar with glassmorphism (backdrop-filter: blur(24px))
5. Hero section — full viewport height, content positioned bottom-left
6. Feature cards with hover transforms and glassmorphic backgrounds
7. Shuffler card (overlapping items), Typewriter feed (monospace, live indicator), Scheduler grid
8. Archive/case studies with image hover zoom
9. CTA section with radial-gradient glow
10. Magnetic button styles (scale(1.03) on hover)
11. feTurbulence noise overlay at 0.05 opacity
12. Reveal card clip-path animation targets
13. Responsive breakpoints for mobile (max-width: 768px)
14. Scrollbar styling
15. cursor: none on body (custom cursor replaces default)

MANDATORY OUTPUT — valid JSON only:
{{
  "styles": "/* Complete CSS */",
  "palette": {json.dumps(palette)},
  "typography": {json.dumps(typography)}
}}
"""


def build_phase4_prompt(brand: str, purpose: str, phase1_data: Dict) -> str:
    return f"""
You are an Elite Senior Creative Technologist building a GSAP animation layer.

BRAND: {brand}

Generate COMPLETE, production-ready JavaScript (animations.js) using GSAP 3 + ScrollTrigger. Requirements:
1. Wrap everything in gsap.context() for cleanup
2. Custom cursor: dot follows mouse instantly, ring follows with 0.12 lerp
3. Hover state: ring expands on interactive elements
4. Mouse-following radial glow on the hero section
5. Navbar entrance animation (translateY from -100 to 0, power3.out)
6. Navbar scroll morph (add 'scrolled' class)
7. Hero content entrance timeline:
   - Eyebrow fade in
   - Title lines staggered reveal (0.08 stagger, translateY 40->0, power3.out)
   - Subtitle fade
   - CTA buttons staggered entrance
   - Scroll indicator fade
8. Section headers — scroll-triggered opacity reveal
9. Reveal cards — clip-path from inset(100% 0 0 0) to inset(0% 0 0 0), staggered
10. Magnetic buttons — mousemove displaces .btn-content, elastic.out return
11. Typewriter feed — cycle new log messages every 3 seconds with fade transitions
12. Shuffler cards — periodic spring-bounce on the top card

MANDATORY OUTPUT — valid JSON only:
{{
  "animations_interactions": "(function() {{ 'use strict'; gsap.registerPlugin(ScrollTrigger); ... COMPLETE JS ... }})();"
}}
"""


# ---- Autonomous Generation Engine -------------------------------------------

async def auto_generate(
    brand: str,
    purpose: str,
    model: str,
    api_key: Optional[str],
    env: OpenWebEnv
) -> AsyncGenerator[str, None]:
    """
    Autonomously generates a complete landing page through all 4 phases.
    Yields SSE-formatted events for real-time progress streaming.
    
    If model == 'instant', skips all LLM calls and uses deterministic fallback
    generators for zero-latency generation.
    """
    import llm_router

    use_llm = model != 'instant'

    # ---- Phase 0: Reset ----
    state, _ = env.reset(brand_name=brand, purpose=purpose)
    yield _sse_event("progress", {"phase": 0, "status": "Environment reset", "total": 4})
    await asyncio.sleep(0.1)

    phase1_data = {}

    # Helper: env._validate_sequence rejects Phase 3 keys (palette, typography, styles)
    # when present in Phase 1 payload. Strip them before env.step() but keep in phase1_data.
    def _phase1_safe(data: dict) -> dict:
        """Return payload safe for Phase 1 env.step() — only Phase-1 keys."""
        return {k: v for k, v in data.items() if k in ("value_propositions", "wireframe_constraints")}

    # ---- Phase 1: Planning ----
    yield _sse_event("progress", {"phase": 1, "status": "Analyzing brand identity & generating design system...", "total": 4})
    if use_llm:
        try:
            prompt = build_phase1_prompt(brand, purpose)
            phase1_data = llm_router.generate_phase_payload(
                phase=1, env_state=state,
                system_prompt=prompt, model=model, api_key=api_key
            )
            if "value_propositions" not in phase1_data:
                phase1_data["value_propositions"] = [
                    f"Intelligent {purpose.split()[0]} automation",
                    "Enterprise-grade security & compliance",
                    "Real-time analytics & monitoring"
                ]
            if "wireframe_constraints" not in phase1_data:
                phase1_data["wireframe_constraints"] = {"layout": "12-column", "hero_position": "bottom-left"}
            state, _ = env.step(_phase1_safe(phase1_data))
            yield _sse_event("progress", {"phase": 1, "status": "Design system generated", "total": 4, "data": phase1_data})
        except Exception as e:
            yield _sse_event("error", {"phase": 1, "error": str(e)})
            phase1_data = _generate_fallback_phase1(brand, purpose)
            state, _ = env.step(_phase1_safe(phase1_data))
            yield _sse_event("progress", {"phase": 1, "status": "Design system generated (fallback)", "total": 4, "data": phase1_data})
    else:
        phase1_data = _generate_fallback_phase1(brand, purpose)
        state, _ = env.step(_phase1_safe(phase1_data))
        yield _sse_event("progress", {"phase": 1, "status": "Design system generated (instant)", "total": 4, "data": phase1_data})

    await asyncio.sleep(0.1)

    # ---- Phase 2: Scaffolding ----
    yield _sse_event("progress", {"phase": 2, "status": "Building HTML structure...", "total": 4})
    if use_llm:
        try:
            prompt = build_phase2_prompt(brand, purpose, phase1_data)
            phase2_data = llm_router.generate_phase_payload(
                phase=2, env_state=state,
                system_prompt=prompt, model=model, api_key=api_key
            )
            if "layout_code" not in phase2_data or not phase2_data["layout_code"]:
                raise ValueError("LLM did not return layout_code")
            state, _ = env.step(phase2_data)
            yield _sse_event("progress", {"phase": 2, "status": "HTML structure complete", "total": 4})
        except Exception as e:
            yield _sse_event("error", {"phase": 2, "error": str(e)})
            html = _generate_fallback_html(brand, purpose, phase1_data)
            state, _ = env.step({"layout_code": html})
            yield _sse_event("progress", {"phase": 2, "status": "HTML structure complete (fallback)", "total": 4})
    else:
        html = _generate_fallback_html(brand, purpose, phase1_data)
        state, _ = env.step({"layout_code": html})
        yield _sse_event("progress", {"phase": 2, "status": "HTML structure complete (instant)", "total": 4})

    await asyncio.sleep(0.1)

    # ---- Phase 3: Styling ----
    yield _sse_event("progress", {"phase": 3, "status": "Crafting design system & CSS...", "total": 4})
    if use_llm:
        try:
            prompt = build_phase3_prompt(brand, purpose, phase1_data, state.get("code_buffer", {}).get("layout_code", ""))
            phase3_data = llm_router.generate_phase_payload(
                phase=3, env_state=state,
                system_prompt=prompt, model=model, api_key=api_key
            )
            if "palette" not in phase3_data or not phase3_data["palette"]:
                phase3_data["palette"] = phase1_data.get("palette", _default_palette())
            if "typography" not in phase3_data or not phase3_data["typography"]:
                phase3_data["typography"] = phase1_data.get("typography", _default_typography())
            if "styles" not in phase3_data or not phase3_data["styles"]:
                raise ValueError("LLM did not return styles")
            state, _ = env.step(phase3_data)
            yield _sse_event("progress", {"phase": 3, "status": "CSS design system applied", "total": 4})
        except Exception as e:
            yield _sse_event("error", {"phase": 3, "error": str(e)})
            css = _generate_fallback_css(phase1_data)
            state, _ = env.step({
                "styles": css,
                "palette": phase1_data.get("palette", _default_palette()),
                "typography": phase1_data.get("typography", _default_typography())
            })
            yield _sse_event("progress", {"phase": 3, "status": "CSS design system applied (fallback)", "total": 4})
    else:
        css = _generate_fallback_css(phase1_data)
        state, _ = env.step({
            "styles": css,
            "palette": phase1_data.get("palette", _default_palette()),
            "typography": phase1_data.get("typography", _default_typography())
        })
        yield _sse_event("progress", {"phase": 3, "status": "CSS design system applied (instant)", "total": 4})

    await asyncio.sleep(0.1)

    # ---- Phase 4: Animation & Polish ----
    yield _sse_event("progress", {"phase": 4, "status": "Adding GSAP animations & micro-interactions...", "total": 4})
    if use_llm:
        try:
            prompt = build_phase4_prompt(brand, purpose, phase1_data)
            phase4_data = llm_router.generate_phase_payload(
                phase=4, env_state=state,
                system_prompt=prompt, model=model, api_key=api_key
            )
            if "animations_interactions" not in phase4_data or not phase4_data["animations_interactions"]:
                raise ValueError("LLM did not return animations_interactions")
            state, _ = env.step(phase4_data)
            yield _sse_event("progress", {"phase": 4, "status": "Animations & polish complete", "total": 4})
        except Exception as e:
            yield _sse_event("error", {"phase": 4, "error": str(e)})
            js = _generate_fallback_js()
            state, _ = env.step({"animations_interactions": js})
            yield _sse_event("progress", {"phase": 4, "status": "Animations complete (fallback)", "total": 4})
    else:
        js = _generate_fallback_js()
        state, _ = env.step({"animations_interactions": js})
        yield _sse_event("progress", {"phase": 4, "status": "Animations complete (instant)", "total": 4})

    await asyncio.sleep(0.1)

    # ---- Complete ----
    yield _sse_event("complete", {"state": state, "message": f"'{brand}' landing page generated successfully."})


# ---- SSE Helper -------------------------------------------------------------

def _sse_event(event_type: str, data: dict) -> str:
    return f"event: {event_type}\ndata: {json.dumps(data)}\n\n"


# ---- Fallback Generators (when LLM fails) -----------------------------------

def _default_palette():
    return {"background": "#0D0D12", "surface": "#16161E", "accent": "#C9A84C", "text": "#FAF8F5", "muted": "#8A8A9A"}

def _default_typography():
    return {"heading": "Instrument Serif, Georgia, serif", "body": "Syne, sans-serif", "mono": "JetBrains Mono, monospace"}


def _generate_fallback_phase1(brand: str, purpose: str) -> dict:
    """Smart defaults based on brand name hashing for variety."""
    import hashlib
    h = int(hashlib.md5(brand.encode()).hexdigest()[:6], 16)

    palettes = [
        {"background": "#0D0D12", "surface": "#16161E", "accent": "#C9A84C", "text": "#FAF8F5", "muted": "#8A8A9A"},
        {"background": "#0A0F1A", "surface": "#121A2B", "accent": "#4ECDC4", "text": "#F7F7F7", "muted": "#7B8CA0"},
        {"background": "#110B1F", "surface": "#1A1230", "accent": "#E056A0", "text": "#FAFAFA", "muted": "#8E7BA8"},
        {"background": "#0F1108", "surface": "#1A1D10", "accent": "#A8D060", "text": "#F5F5F0", "muted": "#8A9A7A"},
        {"background": "#12080A", "surface": "#1E1012", "accent": "#FF6B4A", "text": "#FFF5F2", "muted": "#A0888A"},
    ]
    fonts = [
        {"heading": "Instrument Serif, Georgia, serif", "body": "Syne, sans-serif"},
        {"heading": "Space Grotesk, sans-serif", "body": "DM Sans, sans-serif"},
        {"heading": "Playfair Display, Georgia, serif", "body": "Outfit, sans-serif"},
        {"heading": "Syne, sans-serif", "body": "Space Grotesk, sans-serif"},
        {"heading": "Cormorant Garamond, Georgia, serif", "body": "Nunito Sans, sans-serif"},
    ]

    pal = palettes[h % len(palettes)]
    font = fonts[h % len(fonts)]

    words = purpose.split()
    return {
        "value_propositions": [
            f"Intelligent {words[0] if words else 'data'} orchestration at scale",
            f"Enterprise-grade security built into every layer",
            f"Real-time insights that drive decisive action"
        ],
        "wireframe_constraints": {"layout": "12-column asymmetrical", "hero_position": "bottom-left"},
        "palette": pal,
        "typography": {**font, "mono": "JetBrains Mono, monospace"},
        "brand_voice": f"Authoritative and forward-thinking, blending technical precision with clarity."
    }


def _generate_fallback_html(brand: str, purpose: str, phase1: dict) -> str:
    palette = phase1.get("palette", _default_palette())
    typography = phase1.get("typography", _default_typography())
    vps = phase1.get("value_propositions", ["Innovation", "Security", "Speed"])
    heading_font = typography.get("heading", "Instrument Serif, Georgia, serif").split(",")[0].strip()
    body_font = typography.get("body", "Syne, sans-serif").split(",")[0].strip()
    fonts_url = f"https://fonts.googleapis.com/css2?family={heading_font.replace(' ', '+')}:ital@0;1&family={body_font.replace(' ', '+')}:wght@400;500;600;700&family=JetBrains+Mono:wght@300;400;500&display=swap"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{brand} — {purpose}</title>
  <meta name="description" content="{brand}: {purpose}. {vps[0]}." />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="{fonts_url}" rel="stylesheet" />
  <link rel="stylesheet" href="styles.css" />
</head>
<body>
  <svg class="noise-overlay" aria-hidden="true"><filter id="noiseFilter"><feTurbulence type="fractalNoise" baseFrequency="0.65" numOctaves="3" stitchTiles="stitch"/></filter><rect width="100%" height="100%" filter="url(#noiseFilter)"/></svg>
  <div class="cursor-dot" id="cursorDot"></div>
  <div class="cursor-ring" id="cursorRing"></div>
  <nav class="floating-island" id="navbar">
    <div class="nav-brand"><span class="nav-pulse"></span><span class="nav-logo">{brand}</span></div>
    <div class="nav-links">
      <a href="#features" class="nav-link">Capabilities</a>
      <a href="#archive" class="nav-link">Work</a>
      <a href="#contact" class="nav-link magnetic-btn" data-magnetic><span class="btn-content">Get Started</span></a>
    </div>
  </nav>
  <section class="hero" id="hero">
    <div class="hero-bg-image"><img src="https://images.unsplash.com/photo-1639322537228-f710d846310a?w=1920&q=80" alt="{brand} visual" /></div>
    <div class="hero-content">
      <p class="hero-eyebrow split-text">{purpose}</p>
      <h1 class="hero-title"><span class="split-text title-line">Engineering</span><span class="split-text title-line"><em>Tomorrow's Standard</em></span></h1>
      <p class="hero-subtitle split-text">{vps[0]}. We build systems that think ahead — every component purposeful, every interaction refined.</p>
      <div class="hero-actions">
        <a href="#features" class="cta-primary magnetic-btn" data-magnetic><span class="btn-content">Explore Platform</span></a>
        <a href="#archive" class="cta-secondary magnetic-btn" data-magnetic><span class="btn-content">View Case Studies</span></a>
      </div>
    </div>
    <div class="hero-scroll-indicator" id="scrollIndicator"><div class="scroll-line"></div><span class="scroll-text">Scroll</span></div>
  </section>
  <section class="features" id="features">
    <div class="section-header"><p class="section-eyebrow split-text">Core Capabilities</p><h2 class="section-title split-text">Three Pillars of<br/><em>Intelligent Design</em></h2></div>
    <div class="features-grid">
      <div class="feature-card card-shuffler reveal-card" id="card1">
        <div class="card-inner"><div class="shuffler-stack"><div class="shuffler-item s3"><span class="shuffler-label">System Layer C</span><span class="shuffler-metric">2.1ms</span></div><div class="shuffler-item s2"><span class="shuffler-label">Process Layer B</span><span class="shuffler-metric">0.8ms</span></div><div class="shuffler-item s1"><span class="shuffler-label">Input Layer A</span><span class="shuffler-metric">0.3ms</span></div></div>
        <div class="card-text"><h3 class="card-title">{vps[0].split()[0]} Architecture</h3><p class="card-desc">{vps[0]}</p></div></div>
      </div>
      <div class="feature-card card-typewriter reveal-card" id="card2">
        <div class="card-inner"><div class="typewriter-feed"><div class="live-indicator"><span class="live-dot"></span><span class="live-label">Live</span></div><div class="feed-lines" id="feedLines"><p class="feed-line">> Initializing core systems...</p><p class="feed-line">> Processing layer engaged — 14.2k ops/s</p><p class="feed-line">> Security protocols verified</p><p class="feed-line active">> System operational <span class="blink">█</span></p></div></div>
        <div class="card-text"><h3 class="card-title">Real-Time Monitoring</h3><p class="card-desc">{vps[1]}</p></div></div>
      </div>
      <div class="feature-card card-scheduler reveal-card" id="card3">
        <div class="card-inner"><div class="scheduler-grid"><div class="grid-row grid-header"><span>Mon</span><span>Tue</span><span>Wed</span><span>Thu</span><span>Fri</span></div><div class="grid-row"><span class="grid-cell active"></span><span class="grid-cell"></span><span class="grid-cell active"></span><span class="grid-cell"></span><span class="grid-cell active"></span></div><div class="grid-row"><span class="grid-cell"></span><span class="grid-cell active"></span><span class="grid-cell"></span><span class="grid-cell active"></span><span class="grid-cell"></span></div><div class="grid-row"><span class="grid-cell active"></span><span class="grid-cell active"></span><span class="grid-cell"></span><span class="grid-cell"></span><span class="grid-cell active"></span></div><div class="scheduler-cursor" id="schedulerCursor"><svg width="20" height="20" viewBox="0 0 24 24" fill="none"><path d="M5 3l14 9-14 9V3z" fill="{palette.get('accent', '#C9A84C')}"/></svg></div></div>
        <div class="card-text"><h3 class="card-title">Adaptive Scheduling</h3><p class="card-desc">{vps[2]}</p></div></div>
      </div>
    </div>
  </section>
  <section class="archive" id="archive">
    <div class="section-header"><p class="section-eyebrow split-text">Selected Work</p><h2 class="section-title split-text">Architected<br/><em>With Precision</em></h2></div>
    <div class="archive-grid">
      <div class="archive-item reveal-card"><div class="archive-image"><img src="https://images.unsplash.com/photo-1558494949-ef010cbdcc31?w=800&q=80" alt="Infrastructure" /></div><div class="archive-meta"><span class="archive-tag">Infrastructure</span><h3>Enterprise Scale Migration</h3><p>Seamless migration of critical systems to next-generation architecture with zero downtime.</p></div></div>
      <div class="archive-item reveal-card"><div class="archive-image"><img src="https://images.unsplash.com/photo-1451187580459-43490279c0fa?w=800&q=80" alt="Network" /></div><div class="archive-meta"><span class="archive-tag">Performance</span><h3>Global Distribution Network</h3><p>Multi-region deployment achieving sub-millisecond response times across 40+ data centers.</p></div></div>
      <div class="archive-item reveal-card"><div class="archive-image"><img src="https://images.unsplash.com/photo-1635070041078-e363dbe005cb?w=800&q=80" alt="Analytics" /></div><div class="archive-meta"><span class="archive-tag">Intelligence</span><h3>Predictive Analytics Engine</h3><p>Real-time pattern recognition processing millions of data points with actionable accuracy.</p></div></div>
    </div>
  </section>
  <section class="contact" id="contact">
    <div class="contact-content"><p class="section-eyebrow split-text">Begin</p><h2 class="contact-title split-text">Ready to Build<br/><em>What's Next?</em></h2><p class="contact-subtitle split-text">Let's architect your next breakthrough — engineered with precision, delivered with purpose.</p><a href="#" class="cta-primary cta-large magnetic-btn" data-magnetic><span class="btn-content">Start a Conversation</span></a></div>
  </section>
  <footer class="site-footer"><div class="footer-inner"><span class="footer-brand">© 2026 {brand}</span><div class="footer-links"><a href="#">Privacy</a><a href="#">Terms</a><a href="#">Status</a></div></div></footer>
  <script src="https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/gsap.min.js"></script>
  <script src="https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/ScrollTrigger.min.js"></script>
  <script src="animations.js"></script>
</body>
</html>"""


def _generate_fallback_css(phase1: dict) -> str:
    p = phase1.get("palette", _default_palette())
    t = phase1.get("typography", _default_typography())
    # Return the full CSS from the current preview/styles.css but with dynamic palette
    return f"""/* Auto-generated Design System */
:root {{
  --color-background: {p.get('background', '#0D0D12')};
  --color-surface: {p.get('surface', '#16161E')};
  --color-surface-elevated: {_lighten(p.get('surface', '#16161E'))};
  --color-accent: {p.get('accent', '#C9A84C')};
  --color-accent-glow: {p.get('accent', '#C9A84C')}26;
  --color-text: {p.get('text', '#FAF8F5')};
  --color-muted: {p.get('muted', '#8A8A9A')};
  --color-border: rgba(255,255,255,0.08);
  --color-border-hover: rgba(255,255,255,0.2);
  --font-heading: '{t.get('heading', 'Instrument Serif, Georgia, serif')}';
  --font-body: '{t.get('body', 'Syne, sans-serif')}';
  --font-mono: '{t.get('mono', 'JetBrains Mono, monospace')}';
  --radius-sm: 12px; --radius-md: 20px; --radius-lg: 28px; --radius-pill: 9999px;
  --ease-out: cubic-bezier(0.16,1,0.3,1);
  --ease-magnetic: cubic-bezier(0.23,1,0.32,1);
}}
*,*::before,*::after {{ margin:0;padding:0;box-sizing:border-box; }}
html {{ scroll-behavior:smooth;font-size:16px;-webkit-font-smoothing:antialiased; }}
body {{ background:var(--color-background);color:var(--color-text);font-family:var(--font-body);line-height:1.6;overflow-x:hidden;cursor:none; }}
a {{ color:inherit;text-decoration:none; }}
img {{ display:block;max-width:100%;height:auto; }}
em {{ font-family:var(--font-heading);font-style:italic; }}
::selection {{ background:var(--color-accent);color:var(--color-background); }}
::-webkit-scrollbar {{ width:4px; }}
::-webkit-scrollbar-track {{ background:var(--color-background); }}
::-webkit-scrollbar-thumb {{ background:rgba(255,255,255,0.1);border-radius:6px; }}
::-webkit-scrollbar-thumb:hover {{ background:var(--color-accent); }}
.noise-overlay {{ position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:9999;opacity:0.05; }}
.cursor-dot {{ position:fixed;width:6px;height:6px;background:var(--color-accent);border-radius:50%;pointer-events:none;z-index:10000;transform:translate(-50%,-50%);transition:transform 0.1s var(--ease-magnetic); }}
.cursor-ring {{ position:fixed;width:36px;height:36px;border:1px solid {p.get('accent', '#C9A84C')}66;border-radius:50%;pointer-events:none;z-index:10000;transform:translate(-50%,-50%);transition:width 0.3s var(--ease-magnetic),height 0.3s var(--ease-magnetic),border-color 0.3s; }}
.cursor-ring.hovering {{ width:56px;height:56px;border-color:var(--color-accent); }}
.floating-island {{ position:fixed;top:20px;left:50%;transform:translateX(-50%) translateY(-100px);display:flex;align-items:center;justify-content:space-between;gap:40px;padding:14px 28px;background:rgba(13,13,18,0.6);backdrop-filter:blur(24px);-webkit-backdrop-filter:blur(24px);border:1px solid var(--color-border);border-radius:var(--radius-pill);z-index:100;max-width:720px;width:calc(100% - 40px);transition:background 0.4s,border-color 0.4s; }}
.floating-island.scrolled {{ background:rgba(13,13,18,0.85);border-color:var(--color-border-hover); }}
.nav-brand {{ display:flex;align-items:center;gap:10px; }}
.nav-pulse {{ width:8px;height:8px;background:var(--color-accent);border-radius:50%;position:relative;flex-shrink:0; }}
.nav-pulse::before {{ content:'';position:absolute;inset:-4px;border-radius:50%;background:var(--color-accent);opacity:0.4;animation:pulse 2s ease-in-out infinite; }}
@keyframes pulse {{ 0%,100% {{ transform:scale(1);opacity:0.4; }} 50% {{ transform:scale(1.8);opacity:0; }} }}
.nav-logo {{ font-family:var(--font-heading);font-size:1.1rem;letter-spacing:0.15em;text-transform:uppercase;white-space:nowrap; }}
.nav-links {{ display:flex;align-items:center;gap:24px; }}
.nav-link {{ font-family:var(--font-mono);font-size:0.7rem;letter-spacing:0.1em;text-transform:uppercase;color:var(--color-muted);transition:color 0.3s; }}
.nav-link:hover {{ color:var(--color-text); }}
.nav-link.magnetic-btn {{ padding:8px 20px;border:1px solid var(--color-accent);border-radius:var(--radius-pill);color:var(--color-accent);background:{p.get('accent', '#C9A84C')}14;transition:background 0.3s var(--ease-magnetic),transform 0.3s var(--ease-magnetic); }}
.nav-link.magnetic-btn:hover {{ background:{p.get('accent', '#C9A84C')}2E;transform:scale(1.03); }}
.hero {{ position:relative;height:100dvh;display:flex;align-items:flex-end;overflow:hidden; }}
.hero-bg-image {{ position:absolute;inset:0;z-index:0; }}
.hero-bg-image img {{ width:100%;height:100%;object-fit:cover;opacity:0.15;filter:saturate(0.3); }}
.hero-bg-image::after {{ content:'';position:absolute;inset:0;background:linear-gradient(to top,var(--color-background) 0%,transparent 60%),linear-gradient(to right,var(--color-background) 0%,transparent 50%); }}
.hero-content {{ position:relative;z-index:2;padding:0 6vw 8vh;max-width:700px; }}
.hero-eyebrow {{ font-family:var(--font-mono);font-size:0.7rem;letter-spacing:0.2em;text-transform:uppercase;color:var(--color-accent);margin-bottom:20px;opacity:0; }}
.hero-title {{ font-family:var(--font-heading);font-size:clamp(3rem,7vw,6rem);line-height:1.05;margin-bottom:24px;font-weight:400; }}
.title-line {{ display:block;opacity:0;transform:translateY(40px); }}
.hero-subtitle {{ font-size:1rem;color:var(--color-muted);max-width:480px;line-height:1.7;margin-bottom:36px;opacity:0; }}
.hero-actions {{ display:flex;gap:16px;flex-wrap:wrap; }}
.cta-primary {{ display:inline-flex;align-items:center;padding:14px 32px;background:var(--color-accent);color:var(--color-background);font-family:var(--font-mono);font-size:0.72rem;font-weight:600;letter-spacing:0.12em;text-transform:uppercase;border-radius:var(--radius-pill);border:none;cursor:none;transition:transform 0.3s var(--ease-magnetic),box-shadow 0.3s; }}
.cta-primary:hover {{ transform:scale(1.03);box-shadow:0 0 30px var(--color-accent-glow); }}
.cta-secondary {{ display:inline-flex;align-items:center;padding:14px 32px;background:transparent;color:var(--color-text);font-family:var(--font-mono);font-size:0.72rem;font-weight:500;letter-spacing:0.12em;text-transform:uppercase;border-radius:var(--radius-pill);border:1px solid var(--color-border);cursor:none;transition:transform 0.3s var(--ease-magnetic),border-color 0.3s,background 0.3s; }}
.cta-secondary:hover {{ transform:scale(1.03);border-color:var(--color-border-hover);background:rgba(255,255,255,0.03); }}
.cta-large {{ padding:18px 44px;font-size:0.8rem; }}
.hero-scroll-indicator {{ position:absolute;right:6vw;bottom:8vh;display:flex;flex-direction:column;align-items:center;gap:10px;z-index:2;opacity:0; }}
.scroll-line {{ width:1px;height:48px;background:linear-gradient(to bottom,var(--color-accent),transparent);animation:scrollPulse 2s ease-in-out infinite; }}
@keyframes scrollPulse {{ 0%,100% {{ opacity:1;transform:scaleY(1); }} 50% {{ opacity:0.3;transform:scaleY(0.6); }} }}
.scroll-text {{ font-family:var(--font-mono);font-size:0.6rem;letter-spacing:0.2em;text-transform:uppercase;color:var(--color-muted); }}
.section-header {{ padding:0 6vw;margin-bottom:60px; }}
.section-eyebrow {{ font-family:var(--font-mono);font-size:0.65rem;letter-spacing:0.25em;text-transform:uppercase;color:var(--color-accent);margin-bottom:14px;opacity:0; }}
.section-title {{ font-family:var(--font-heading);font-size:clamp(2.2rem,5vw,4rem);line-height:1.1;font-weight:400;opacity:0; }}
.features {{ padding:120px 0;position:relative; }}
.features-grid {{ display:grid;grid-template-columns:repeat(3,1fr);gap:24px;padding:0 6vw; }}
@media(max-width:900px) {{ .features-grid {{ grid-template-columns:1fr; }} }}
.feature-card {{ background:var(--color-surface);border:1px solid var(--color-border);border-radius:var(--radius-lg);overflow:hidden;transition:border-color 0.4s,transform 0.4s var(--ease-magnetic);opacity:0;transform:translateY(60px); }}
.feature-card:hover {{ border-color:var(--color-border-hover);transform:translateY(-4px); }}
.card-inner {{ display:flex;flex-direction:column;height:100%; }}
.card-text {{ padding:28px; }}
.card-title {{ font-family:var(--font-heading);font-size:1.5rem;margin-bottom:10px;font-weight:400; }}
.card-desc {{ font-size:0.85rem;color:var(--color-muted);line-height:1.65; }}
.shuffler-stack {{ position:relative;height:200px;padding:28px;overflow:hidden; }}
.shuffler-item {{ position:absolute;left:28px;right:28px;padding:16px 20px;background:var(--color-surface-elevated);border:1px solid var(--color-border);border-radius:var(--radius-sm);display:flex;justify-content:space-between;align-items:center;font-family:var(--font-mono);font-size:0.7rem;transition:transform 0.6s var(--ease-out),opacity 0.6s; }}
.shuffler-label {{ color:var(--color-text);letter-spacing:0.05em; }}
.shuffler-metric {{ color:var(--color-accent); }}
.shuffler-item.s1 {{ top:28px;z-index:3; }}
.shuffler-item.s2 {{ top:58px;z-index:2;opacity:0.6;transform:scale(0.96); }}
.shuffler-item.s3 {{ top:88px;z-index:1;opacity:0.3;transform:scale(0.92); }}
.card-shuffler:hover .shuffler-item.s1 {{ transform:translateY(-10px); }}
.card-shuffler:hover .shuffler-item.s2 {{ transform:scale(0.96) translateY(8px);opacity:0.8; }}
.card-shuffler:hover .shuffler-item.s3 {{ transform:scale(0.92) translateY(16px);opacity:0.5; }}
.typewriter-feed {{ padding:28px;min-height:200px;display:flex;flex-direction:column;gap:12px; }}
.live-indicator {{ display:flex;align-items:center;gap:8px; }}
.live-dot {{ width:6px;height:6px;background:var(--color-accent);border-radius:50%;animation:pulse 1.5s ease-in-out infinite; }}
.live-label {{ font-family:var(--font-mono);font-size:0.6rem;text-transform:uppercase;letter-spacing:0.2em;color:var(--color-accent); }}
.feed-lines {{ display:flex;flex-direction:column;gap:6px; }}
.feed-line {{ font-family:var(--font-mono);font-size:0.65rem;color:var(--color-muted);line-height:1.6;opacity:0.5; }}
.feed-line.active {{ color:var(--color-text);opacity:1; }}
.blink {{ animation:blink 1s step-end infinite;color:var(--color-accent); }}
@keyframes blink {{ 0%,100% {{ opacity:1; }} 50% {{ opacity:0; }} }}
.scheduler-grid {{ padding:28px;position:relative;min-height:200px; }}
.grid-row {{ display:grid;grid-template-columns:repeat(5,1fr);gap:8px;margin-bottom:8px; }}
.grid-row.grid-header span {{ font-family:var(--font-mono);font-size:0.6rem;color:var(--color-muted);text-transform:uppercase;letter-spacing:0.1em;text-align:center;padding-bottom:8px; }}
.grid-cell {{ aspect-ratio:1;background:var(--color-surface-elevated);border:1px solid var(--color-border);border-radius:6px;transition:background 0.3s,border-color 0.3s; }}
.grid-cell.active {{ background:{p.get('accent', '#C9A84C')}1F;border-color:{p.get('accent', '#C9A84C')}4D; }}
.scheduler-cursor {{ position:absolute;top:80px;left:60px;animation:cursorMove 4s ease-in-out infinite;opacity:0.8; }}
@keyframes cursorMove {{ 0%,100% {{ transform:translate(0,0); }} 25% {{ transform:translate(60px,30px); }} 50% {{ transform:translate(120px,0); }} 75% {{ transform:translate(60px,-20px); }} }}
.archive {{ padding:120px 0; }}
.archive-grid {{ display:grid;grid-template-columns:repeat(3,1fr);gap:24px;padding:0 6vw; }}
@media(max-width:900px) {{ .archive-grid {{ grid-template-columns:1fr; }} }}
.archive-item {{ border-radius:var(--radius-lg);overflow:hidden;background:var(--color-surface);border:1px solid var(--color-border);transition:border-color 0.4s,transform 0.4s var(--ease-magnetic);opacity:0;transform:translateY(60px); }}
.archive-item:hover {{ border-color:var(--color-border-hover);transform:translateY(-4px); }}
.archive-image {{ height:220px;overflow:hidden; }}
.archive-image img {{ width:100%;height:100%;object-fit:cover;filter:saturate(0.4) brightness(0.8);transition:filter 0.5s,transform 0.5s var(--ease-out); }}
.archive-item:hover .archive-image img {{ filter:saturate(0.7) brightness(0.95);transform:scale(1.04); }}
.archive-meta {{ padding:24px; }}
.archive-tag {{ font-family:var(--font-mono);font-size:0.6rem;letter-spacing:0.2em;text-transform:uppercase;color:var(--color-accent);display:inline-block;margin-bottom:12px; }}
.archive-meta h3 {{ font-family:var(--font-heading);font-size:1.35rem;font-weight:400;margin-bottom:8px; }}
.archive-meta p {{ font-size:0.8rem;color:var(--color-muted);line-height:1.65; }}
.contact {{ padding:140px 6vw;text-align:center;position:relative; }}
.contact::before {{ content:'';position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);width:600px;height:600px;background:radial-gradient(circle,var(--color-accent-glow) 0%,transparent 70%);pointer-events:none;opacity:0.4; }}
.contact-content {{ position:relative;z-index:2; }}
.contact-title {{ font-family:var(--font-heading);font-size:clamp(2.4rem,5vw,4.5rem);line-height:1.1;font-weight:400;margin-bottom:20px;opacity:0; }}
.contact-subtitle {{ font-size:1rem;color:var(--color-muted);max-width:500px;margin:0 auto 40px;line-height:1.7;opacity:0; }}
.site-footer {{ padding:40px 6vw;border-top:1px solid var(--color-border); }}
.footer-inner {{ display:flex;justify-content:space-between;align-items:center; }}
.footer-brand {{ font-family:var(--font-mono);font-size:0.65rem;color:var(--color-muted);letter-spacing:0.1em; }}
.footer-links {{ display:flex;gap:20px; }}
.footer-links a {{ font-family:var(--font-mono);font-size:0.65rem;color:var(--color-muted);letter-spacing:0.08em;transition:color 0.3s; }}
.footer-links a:hover {{ color:var(--color-text); }}
.reveal-card {{ clip-path:inset(100% 0 0 0); }}
.magnetic-btn {{ position:relative;overflow:visible; }}
.magnetic-btn .btn-content {{ display:inline-block;transition:transform 0.3s var(--ease-magnetic);pointer-events:none; }}
.hero::before {{ content:'';position:absolute;width:500px;height:500px;background:radial-gradient(circle,{p.get('accent', '#C9A84C')}0F 0%,transparent 70%);border-radius:50%;pointer-events:none;z-index:1;transform:translate(-50%,-50%);transition:left 0.5s var(--ease-out),top 0.5s var(--ease-out);left:var(--mouse-x,50%);top:var(--mouse-y,50%); }}
@media(max-width:768px) {{ .floating-island {{ padding:10px 18px;gap:16px; }} .nav-links {{ gap:12px; }} .nav-link:not(.magnetic-btn) {{ display:none; }} .hero-content {{ padding:0 5vw 6vh; }} .section-header {{ padding:0 5vw; }} .features-grid,.archive-grid {{ padding:0 5vw; }} .contact {{ padding:100px 5vw; }} }}"""


def _generate_fallback_js() -> str:
    """Full GSAP animation layer fallback."""
    return """(function(){'use strict';gsap.registerPlugin(ScrollTrigger);var ctx=gsap.context(function(){var dot=document.getElementById('cursorDot'),ring=document.getElementById('cursorRing');if(dot&&ring){var mx=0,my=0,rx=0,ry=0;document.addEventListener('mousemove',function(e){mx=e.clientX;my=e.clientY;gsap.to(dot,{x:mx,y:my,duration:0.08,ease:'power2.out'})});gsap.ticker.add(function(){rx+=(mx-rx)*0.12;ry+=(my-ry)*0.12;ring.style.left=rx+'px';ring.style.top=ry+'px'});document.querySelectorAll('a,button,.magnetic-btn,.feature-card,.archive-item').forEach(function(el){el.addEventListener('mouseenter',function(){ring.classList.add('hovering')});el.addEventListener('mouseleave',function(){ring.classList.remove('hovering')})})}var hero=document.getElementById('hero');if(hero){hero.addEventListener('mousemove',function(e){var r=hero.getBoundingClientRect();hero.style.setProperty('--mouse-x',(e.clientX-r.left)/r.width*100+'%');hero.style.setProperty('--mouse-y',(e.clientY-r.top)/r.height*100+'%')})}var nav=document.getElementById('navbar');if(nav){gsap.to(nav,{y:0,duration:1.2,ease:'power3.out',delay:0.8});ScrollTrigger.create({start:'top -100',onUpdate:function(s){if(s.direction===1)nav.classList.add('scrolled');else if(window.scrollY<100)nav.classList.remove('scrolled')}})}var tl=gsap.timeline({delay:0.4});var ey=document.querySelector('.hero-eyebrow');if(ey)tl.to(ey,{opacity:1,duration:0.8,ease:'power3.out'});var tls=document.querySelectorAll('.title-line');if(tls.length)tl.to(tls,{opacity:1,y:0,duration:1,stagger:0.08,ease:'power3.out'},'-=0.4');var sub=document.querySelector('.hero-subtitle');if(sub)tl.to(sub,{opacity:1,duration:0.8,ease:'power3.out'},'-=0.5');var ha=document.querySelector('.hero-actions');if(ha)tl.fromTo(ha.children,{opacity:0,y:20},{opacity:1,y:0,duration:0.6,stagger:0.1,ease:'power3.out'},'-=0.3');var si=document.getElementById('scrollIndicator');if(si)tl.to(si,{opacity:1,duration:0.6,ease:'power3.out'},'-=0.2');document.querySelectorAll('.section-eyebrow,.section-title,.contact-title,.contact-subtitle').forEach(function(el){gsap.to(el,{opacity:1,duration:0.9,ease:'power3.out',scrollTrigger:{trigger:el,start:'top 85%',toggleActions:'play none none none'}})});document.querySelectorAll('.reveal-card').forEach(function(c,i){gsap.to(c,{clipPath:'inset(0% 0 0 0)',opacity:1,y:0,duration:1,ease:'power3.out',delay:i*0.08,scrollTrigger:{trigger:c,start:'top 85%',toggleActions:'play none none none'}})});document.querySelectorAll('.magnetic-btn').forEach(function(b){var c=b.querySelector('.btn-content');if(!c)return;b.addEventListener('mousemove',function(e){var r=b.getBoundingClientRect();gsap.to(c,{x:(e.clientX-r.left-r.width/2)*0.2,y:(e.clientY-r.top-r.height/2)*0.2,duration:0.3,ease:'power2.out'})});b.addEventListener('mouseleave',function(){gsap.to(c,{x:0,y:0,duration:0.7,ease:'elastic.out(1,0.3)'})})});var fl=document.getElementById('feedLines');if(fl){var msgs=['>Initializing systems...','>Processing engaged — 14.2k ops/s','>Security protocols verified','>System operational','>Synchronizing nodes...','>Optimization: 99.7% convergence','>Deploying across clusters','>Anomaly detection active','>Throughput: 2.8M req/s','>Checkpoint saved — epoch 847'];var mi=4;setInterval(function(){fl.querySelectorAll('.feed-line').forEach(function(l){l.classList.remove('active')});var nl=document.createElement('p');nl.className='feed-line active';nl.innerHTML=msgs[mi%msgs.length]+' <span class="blink">█</span>';fl.appendChild(nl);if(fl.children.length>4){var o=fl.children[0];gsap.to(o,{opacity:0,y:-10,duration:0.3,onComplete:function(){o.remove()}})}gsap.fromTo(nl,{opacity:0,y:10},{opacity:1,y:0,duration:0.4,ease:'power3.out'});mi++},3000)}var ss=document.querySelector('.shuffler-stack');if(ss){var items=ss.querySelectorAll('.shuffler-item');var si2=0;setInterval(function(){gsap.fromTo(items[si2%items.length],{y:0},{y:-15,duration:0.3,ease:'power2.out',yoyo:true,repeat:1});si2++},2500)}});window.addEventListener('beforeunload',function(){ctx.revert()})})();"""


def _lighten(hex_color: str) -> str:
    """Slightly lighten a hex color for surface-elevated."""
    try:
        hex_color = hex_color.lstrip('#')
        r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
        r = min(255, r + 12)
        g = min(255, g + 12)
        b = min(255, b + 12)
        return f"#{r:02x}{g:02x}{b:02x}"
    except Exception:
        return "#1E1E2A"
