import os
import requests
import json
from dotenv import load_dotenv

# Load environment variables
load_dotenv()
API_KEY = os.getenv("OPENENV_SECRET", "super-secret-default")
BASE_URL = "http://localhost:8000/v1"

HEADERS = {
    "x-api-key": API_KEY,
    "Content-Type": "application/json"
}

def generate_auto_prompt(phase: int, previous_context: str = ""):
    """
    Generates an automated prompt combining GEMINI.md instructions and system configs.
    This will serve as the prompt sent to Stitch MCP or the local LLM.
    """
    # Read GEMINI.md rules
    try:
        with open("../GEMINI.md", "r") as f:
            rules = f.read()
    except Exception:
        rules = "Midnight Luxe aesthetics required."
        
    prompt = f"""
    [SYSTEM RULES]
    {rules}
    
    [PHASE {phase} GENERATION]
    Based on the previous configurations, please generate the required structured payload or code for Phase {phase}.
    Context: {previous_context}
    """
    return prompt

def trigger_local_agent_step(prompt_text):
    url = "http://localhost:11434/api/generate"
    
    payload = {
        # 1. Target your downloaded local model
        "model": "qwen2.5-coder:32b", 
        "prompt": prompt_text,
        "stream": False,
        
        # 2. THE MAGIC LOCKS: Native JSON format and temperature control
        "format": "json",
        "options": {
            "temperature": 0.1 
        }
    }
    
    response = requests.post(url, json=payload)
    
    if response.status_code == 200:
        raw_output = response.json().get("response")
        return json.loads(raw_output)
    else:
        raise Exception(f"Local Engine Failed: {response.status_code}")

def reset_environment(brand: str, purpose: str):
    """Hits the /v1/reset endpoint to clear the state machine."""
    print(f"[*] Resetting environment for '{brand}'...")
    res = requests.post(
        f"{BASE_URL}/reset",
        headers=HEADERS,
        json={"brand_name": brand, "purpose": purpose}
    )
    res.raise_for_status()
    print("[+] Environment Reset Complete. State:")
    print(res.json()["state"])
    return res.json()

def execute_phase1(brand: str, purpose: str, preset: str):
    """Executes Phase 1: Planning with strictly validated payload."""
    print(f"\n[*] Executing Pipeline Phase 1: Planning for '{preset}'...")
    payload = {
        "brand_name": brand,
        "purpose": purpose,
        "aesthetic_preset": preset
    }
    
    res = requests.post(
        f"{BASE_URL}/step",
        headers=HEADERS,
        json=payload
    )
    if res.status_code == 400:
        print("[-] Validation Error:", res.json())
        return None
    res.raise_for_status()
    data = res.json()
    print(f"[+] Phase 1 Complete. Message: {data['message']}")
    return data

if __name__ == "__main__":
    print("--- Starting OpenEnv Orchestrator Client ---")
    
    # Target Configs
    BRAND = "Aura Dynamics"
    PURPOSE = "Next-gen AI Data Orchestration Platform"
    PRESET = "Midnight Luxe"
    
    try:
        # 1. Reset Environment
        reset_environment(BRAND, PURPOSE)
        
        # 2. Automatically generate the meta-prompt using GEMINI.md
        meta_prompt = generate_auto_prompt(1, f"Brand: {BRAND}, Purpose: {PURPOSE}")
        # (This prompt could be sent to Stitch MCP in subsequent phases)
        
        # 3. Submit Phase 1 payload to the Engine
        execute_phase1(BRAND, PURPOSE, PRESET)

        print("\n[✔] Connection logic established. Ready for Phase 2: Scaffolding.")
        
        # 1. Define the exact, schema-locked prompt
        prompt_text = f"""
        You are an Elite Senior Creative Technologist operating within the OpenEnv framework.
        
        ENVIRONMENT STATUS: Phase 2 (SKELETON & ARCHITECTURE)
        Brand Context: {BRAND} | {PURPOSE}
        Aesthetic Preset: {PRESET}

        OBJECTIVE:
        Construct the raw React/Tailwind structural framework.
        - Implement a 12-column grid or 50/50 vertical split.
        - Create a 'Floating Island' Navbar.
        - Do NOT apply custom styling, colors, or GSAP animations yet. Use purely structural Tailwind classes (flex, grid, p-4, w-full, etc.).

        MANDATORY OUTPUT FORMAT:
        You must return ONLY a valid JSON object using exactly this schema. Do not add markdown code blocks (like ```json), and do not add conversational text:
        {{
          "phase": 2,
          "status": "COMPLETED",
          "scaffolding_code": "/* YOUR RAW REACT COMPONENT CODE HERE */",
          "next_step_requirements": ["Typography", "Colors"]
        }}
        """

        # 2. Send the locked prompt to Ollama
        print("[*] Generating Phase 2 Payload locally via Ollama...")
        local_response = trigger_local_agent_step(prompt_text)
        
        # 3. Print the result
        print("[+] Phase 2 Payload Generated Natively:")
        print(json.dumps(local_response, indent=2))
    except requests.exceptions.HTTPError as e:
        print(f"HTTP Error: {e.response.text}")
    except Exception as e:
        print(f"Error: {e}")
