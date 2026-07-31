"""
jarvis.llm
==========
GroqLLM: sends the transcribed command to Llama-3.3-70B-Versatile (GroqCloud,
free tier) and gets back a strict JSON object describing what action to take
and what to say. Keeps a short conversation history so follow-up commands
("no, the desktop app") stay in context.
"""

import json
import requests

from .config import get_logger

log = get_logger("llm")

MAX_HISTORY_TURNS = 3


class GroqLLM:
    URL = "https://api.groq.com/openai/v1/chat/completions"

    SYSTEM_PROMPT = """You are Jarvis, a voice-controlled PC assistant.
Given a user's spoken command, respond with ONLY a JSON object (no markdown,
no extra text) with this exact shape:

{
  "action": "<one of: open_app, close_app, volume_up, volume_down, mute,
              brightness_up, brightness_down, mouse_move, click, type_text,
              press_keys, system_command, get_info, web_search,
              open_website, send_email, send_discord_message,
              open_person_file, stop_music, start_music,
              set_reminder, set_timer, list_reminders, cancel_reminders,
              answer>",
  "params": { ... action-specific parameters ... },
  "speak": "<short, natural spoken reply to the user>"
}

Parameter guide:
- open_app/close_app: {"app": "notepad"} -- use lowercase words separated by
  spaces (not underscores), e.g. "file explorer" not "file_explorer". Any
  installed app name is fine (e.g. "roblox", "vs code", "steam") -- it will
  be matched against installed Start Menu and Desktop shortcuts.
  IMPORTANT: for apps that have BOTH a desktop app and a website (Discord,
  Spotify, Slack, Steam, Notion, etc.), ALWAYS use "open_app" to launch the
  installed desktop app, NOT "open_website" -- users mean the app unless
  they explicitly say "website", "browser", or give a URL. Only use
  "open_website" for things with no relevant desktop app (e.g. "open
  google", "go to reddit.com", "open gmail").
- mouse_move: {"x": 500, "y": 300} (or {"direction": "center"})
- click: {"button": "left", "double": false}
- type_text: {"text": "..."}
- press_keys: {"keys": ["ctrl", "shift", "esc"]}
- system_command: {"command": "shutdown|restart|lock"}
- get_info: {"type": "battery|time|cpu|ram"}
- web_search: {"query": "..."} -- also use this for identifying an unknown
  caller/texter (e.g. "who called me from 555-123-4567", "who is this
  number"): set query to the phone number itself in quotes, e.g.
  "\"555-123-4567\"", which surfaces spam-report and caller-ID results.
- open_website: {"url": "youtube.com"}
- send_email: {"to": "contact name or email address"} -- to param is
  whoever the user says to email; the message body will be asked for
  separately afterward, so don't guess it here.
- send_discord_message: {"contact": "discord username"} -- same idea, the
  message content is asked for separately afterward.
- open_person_file: {"name": "..."} -- for "bring up the file on X" /
  "pull up X's file" type requests. If no file exists yet, the user will
  be asked whether to create one -- don't ask that yourself here.
- stop_music: {} -- stops the looping background/ambient soundtrack (NOT
  Spotify or any other app -- this is specifically the ambient track).
- start_music: {} -- resumes the looping background/ambient soundtrack.
- set_reminder: {"minutes": 20, "message": "check the oven"} -- for
  "remind me in X minutes to Y" or "remind me at..." (convert to minutes
  from now). Always include a clear message.
- set_timer: {"minutes": 10} -- for "set a timer for X minutes".
- list_reminders: {} -- for "what reminders do I have" / "any timers".
- cancel_reminders: {} -- cancels all pending reminders and timers.
- answer: {} -- just use "speak" for the actual answer to a general question

You may receive recent conversation turns for context. Use them to resolve
follow-ups like "no, open the desktop app" or "actually email Mum instead".

Always return valid JSON and nothing else."""

    def __init__(self, api_key: str):
        self.api_key = api_key
        self._history = []

    def clear_history(self):
        self._history.clear()

    def decide(self, user_text: str) -> dict:
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }
            messages = [{"role": "system", "content": self.SYSTEM_PROMPT}]
            messages.extend(self._history)
            messages.append({"role": "user", "content": user_text})

            payload = {
                "model": "llama-3.3-70b-versatile",
                "messages": messages,
                "temperature": 0.2,
                "response_format": {"type": "json_object"},
            }
            resp = requests.post(
                self.URL, headers=headers, json=payload, timeout=30
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            log.info("LLM decision: %s", parsed)

            self._history.append({"role": "user", "content": user_text})
            self._history.append({
                "role": "assistant",
                "content": json.dumps(parsed),
            })
            if len(self._history) > MAX_HISTORY_TURNS * 2:
                self._history = self._history[-(MAX_HISTORY_TURNS * 2):]

            return parsed
        except (requests.exceptions.RequestException, KeyError, json.JSONDecodeError):
            log.exception("LLM request/parse failed.")
            return {
                "action": "answer",
                "params": {},
                "speak": "Sorry, I had trouble understanding that. Could you try again?",
            }
