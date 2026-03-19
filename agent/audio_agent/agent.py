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
from google.adk.tools import google_search

# Load the system prompt from the text file at import time
_PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "system_prompt.txt"
SYSTEM_PROMPT = _PROMPT_PATH.read_text(encoding="utf-8")
# In audio mode, we pre-inject context (weather/wardrobe) to avoid tool calling issues
# TOOLS = []

# Audio-based agent — uses native audio preview model
audio_agent = Agent(
    name="style_agent_audio",
    model="gemini-2.5-flash-native-audio-preview-12-2025",
    instruction=SYSTEM_PROMPT
    # tools=TOOLS
)

