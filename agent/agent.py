import os
from pathlib import Path

from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from google.adk.agents.run_config import RunConfig, StreamingMode

from agent.tools.weather import get_weather
from agent.tools.outfit import suggest_outfit
from agent.tools.wardrobe import get_user_wardrobe, analyze_wardrobe_image

# Load the system prompt from the text file at import time
_PROMPT_PATH = Path(__file__).parent / "prompts" / "system_prompt.txt"
SYSTEM_PROMPT = _PROMPT_PATH.read_text(encoding="utf-8")

TOOLS = [get_weather, suggest_outfit, get_user_wardrobe, analyze_wardrobe_image]

# Text-based agent — uses standard Gemini 2.5 Flash
text_agent = Agent(
    name="style_agent_text",
    model="gemini-2.5-flash",
    instruction=SYSTEM_PROMPT,
    tools=TOOLS,
)

# Audio-based agent — uses native audio preview model
audio_agent = Agent(
    name="style_agent_audio",
    model="gemini-2.5-flash-preview-native-audio-dialog",
    instruction=SYSTEM_PROMPT,
    tools=TOOLS,
)

# Run config for BIDI audio streaming with context window compression
audio_run_config = RunConfig(
    response_modalities=["AUDIO"],
    streaming_mode=StreamingMode.BIDI,
    context_window_compression=types.ContextWindowCompressionConfig(
        trigger_tokens=100000,
        sliding_window=types.SlidingWindow(target_tokens=80000),
    ),
)
