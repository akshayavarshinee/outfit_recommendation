import os
import sys
from pathlib import Path

# Ensure project root is in sys.path for consistent imports
_ROOT = str(Path(__file__).resolve().parent.parent)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from google.adk.agents.run_config import RunConfig, StreamingMode

from tools.weather import get_weather
from tools.outfit import suggest_outfit
from tools.wardrobe import get_user_wardrobe 
from tools.search import search_clothing_images

# Load the system prompt from the text file at import time
_PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "system_prompt.txt"
SYSTEM_PROMPT = _PROMPT_PATH.read_text(encoding="utf-8")

TOOLS = [get_weather, suggest_outfit, get_user_wardrobe, search_clothing_images]
# Text-based agent — uses standard Gemini 2.5 Flash
text_agent = Agent(
    name="style_agent_text",
    model="gemini-2.5-flash-lite",   # standard model, NOT Live API
    instruction=SYSTEM_PROMPT,
    tools=TOOLS
)

text_run_config = RunConfig(
    response_modalities=[types.Modality.TEXT],
    streaming_mode=StreamingMode.BIDI,
    context_window_compression=types.ContextWindowCompressionConfig(
        trigger_tokens=100000,
        sliding_window=types.SlidingWindow(target_tokens=80000)
    )
)