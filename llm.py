"""Thin wrapper around Groq. Every caller has a rule-based fallback, so the agent runs without a key."""
import json

import config

_client = None


def available() -> bool:
    return bool(config.GROQ_API_KEY)


def _get():
    global _client
    if _client is None:
        from groq import Groq
        _client = Groq(api_key=config.GROQ_API_KEY)
    return _client


def chat(prompt: str, system: str = "You are a precise technical recruiting assistant.", json_mode: bool = False,
         temperature: float = 0.2):
    """Return the model's reply (dict if json_mode), or None if no key / the call fails."""
    if not available():
        return None
    try:
        kwargs = {"response_format": {"type": "json_object"}} if json_mode else {}
        r = _get().chat.completions.create(
            model=config.GROQ_MODEL, temperature=temperature,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}], **kwargs)
        text = r.choices[0].message.content
        return json.loads(text) if json_mode else text.strip()
    except Exception as e:  # noqa: BLE001
        print(f"[llm] falling back to rules: {e}")
        return None
