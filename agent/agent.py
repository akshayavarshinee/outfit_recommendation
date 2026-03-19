# import os
# from pathlib import Path

# from google.adk.agents import Agent
# from google.adk.runners import Runner
# from google.adk.sessions import InMemorySessionService
# from google.genai import types


# from agent.tools.weather import get_weather
# from agent.tools.outfit import suggest_outfit
# from agent.tools.wardrobe import get_user_wardrobe #, analyze_wardrobe_image
# from agent.tools.search import search_clothing_images
# from google.adk.tools import google_search

# # Load the system prompt from the text file at import time
# _PROMPT_PATH = Path(__file__).parent / "prompts" / "system_prompt.txt"
# SYSTEM_PROMPT = _PROMPT_PATH.read_text(encoding="utf-8")

# TOOLS = [get_weather, suggest_outfit, get_user_wardrobe, search_clothing_images]
# # Text-based agent — uses standard Gemini 2.5 Flash
# text_agent = Agent(
#     name="style_agent_text",
#     model="gemini-2.5-flash",   # standard model, NOT Live API
#     instruction=SYSTEM_PROMPT,
#     tools=[get_weather, suggest_outfit, get_user_wardrobe, search_clothing_images]
# )

# # Audio-based agent — uses native audio preview model
# audio_agent = Agent(
#     name="style_agent_audio",
#     model="gemini-2.5-flash-native-audio-preview-12-2025",
#     instruction=SYSTEM_PROMPT,
#     tools=[get_weather, suggest_outfit, get_user_wardrobe, google_search]
# )

# text_run_config = RunConfig(
#     response_modalities=[types.Modality.TEXT],
#     streaming_mode=StreamingMode.BIDI,
#     context_window_compression=types.ContextWindowCompressionConfig(
#         trigger_tokens=100000,
#         sliding_window=types.SlidingWindow(target_tokens=80000)
#     )
# )

# # Run config for BIDI audio streaming with context window compression
# audio_run_config = RunConfig(
#     response_modalities=[types.Modality.AUDIO],
#     streaming_mode=StreamingMode.BIDI,
#     context_window_compression=types.ContextWindowCompressionConfig(
#         trigger_tokens=100000,
#         sliding_window=types.SlidingWindow(target_tokens=80000)
#     )
# )

