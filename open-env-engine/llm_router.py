import json
import os
from typing import Dict, Any, Tuple
import litellm

# Set litellm options for structured output if necessary, though we will just prompt it to return JSON
litellm.set_verbose = False

def generate_phase_payload(
    phase: int,
    env_state: Dict[str, Any],
    system_prompt: str,
    model: str = "groq/llama-3.3-70b-versatile",
    api_key: str = None
) -> Dict[str, Any]:
    """
    Call the specified LLM using litellm to get the JSON payload for the current phase.
    
    Args:
        phase: The phase number (1-4).
        env_state: The current OpenWebEnv state dictionary.
        system_prompt: The prompt explaining what the agent should do.
        model: The litellm model string (e.g. "gpt-4o", "claude-3-5-sonnet-20240620", "gemini/gemini-1.5-pro").
        api_key: The API key for the selected model.
        
    Returns:
        A dictionary representing the parsed JSON payload.
    """
    # Context framing — enforce Midnight Luxe aesthetic permanently
    cinematic_context = (
        "You are an Elite Senior Creative Technologist and AI Design Agent operating within the OpenEnv framework. "
        "Your absolute goal is to build cinematic, high-fidelity digital instruments. "
        "AESTHETIC PROTOCOL: 'Midnight Luxe' — Base: #0D0D12 (Obsidian); Accents: #FAF8F5 (Off-White) and #C9A84C (Muted Gold). "
        "TYPOGRAPHY: Use 'Instrument Serif' or 'Syne' for avant-garde display headers. Use 'JetBrains Mono' for technical data. "
        "MATERIALITY: Apply architectural spacing, 0.05 opacity CSS noise overlays, and 24px blur glassmorphism. "
        "You strictly output valid JSON. Do not wrap it in markdown block quotes (```json). Just raw JSON."
    )

    # Build the literal prompt
    state_dump = json.dumps(env_state, indent=2)
    user_message = f"CURRENT STATE:\n{state_dump}\n\nINSTRUCTIONS:\n{system_prompt}"

    messages = [
        {"role": "system", "content": cinematic_context},
        {"role": "user", "content": user_message}
    ]

    # Setup litellm kwargs
    kwargs = {
        "model": model,
        "messages": messages,
        "temperature": 0.4,
    }
    # Only GPT models reliably support response_format
    if "gpt" in model.lower():
        kwargs["response_format"] = {"type": "json_object"}
    
    # Inject API key safely into env vars for litellm mapping, or optionally pass directly
    # LiteLLM looks for OPENAI_API_KEY, ANTHROPIC_API_KEY, GEMINI_API_KEY
    if api_key:
        # litellm routes by model prefix; just pass api_key for all providers
        kwargs["api_key"] = api_key
            
    try:
        response = litellm.completion(**kwargs)
        raw_output = response.choices[0].message.content
        
        # Strip potential markdown formatting if the model ignored our formatting instructions
        if raw_output.startswith("```"):
            lines = raw_output.split("\n")
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines[-1].startswith("```"):
                lines = lines[:-1]
            raw_output = "\n".join(lines)
            
        payload = json.loads(raw_output)
        return payload
    except Exception as e:
        raise RuntimeError(f"LLM Generation failed: {str(e)}")

def handle_iterative_prompt(
    prompt_text: str,
    env_state: Dict[str, Any],
    model: str = "groq/llama-3.3-70b-versatile",
    api_key: str = None
) -> Tuple[Dict[str, Any], str]:
    """
    Handle a natural language adjustment to the current project state.
    """
    cinematic_context = (
        "You are an Elite Senior Creative Technologist adjusting a live cinematic landing page. "
        "The user will give you a prompt to alter the state. "
        "You will update the code_buffer or design_system based on the request. "
        "You must output ONLY valid JSON reflecting the completely updated environment state. "
        "Do not wrap in markdown block quotes. Use raw JSON."
    )
    
    state_dump = json.dumps(env_state, indent=2)
    user_message = f"CURRENT STATE:\n{state_dump}\n\nUSER PROMPT:\n{prompt_text}\n\nReturn the fully updated CURRENT STATE as JSON."

    messages = [
        {"role": "system", "content": cinematic_context},
        {"role": "user", "content": user_message}
    ]

    kwargs = {
        "model": model,
        "messages": messages,
        "temperature": 0.3,
    }
    if "gpt" in model.lower():
        kwargs["response_format"] = {"type": "json_object"}
    
    if api_key:
        kwargs["api_key"] = api_key
            
    try:
        response = litellm.completion(**kwargs)
        raw_output = response.choices[0].message.content
        
        if raw_output.startswith("```"):
            lines = raw_output.split("\n")
            if lines[0].startswith("```"): lines = lines[1:]
            if lines[-1].startswith("```"): lines = lines[:-1]
            raw_output = "\n".join(lines)
            
        updated_state = json.loads(raw_output)
        return updated_state, "Iteration applied successfully."
    except Exception as e:
        raise RuntimeError(f"Prompt Iteration failed: {str(e)}")
