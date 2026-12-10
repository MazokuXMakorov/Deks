"""Request and streaming adapters for Ollama and chat-completions APIs."""

import json
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit


PROVIDERS = {
    "ollama": ("Local Ollama", "http://127.0.0.1:11434/api/chat"),
    "openrouter": ("OpenRouter", "https://openrouter.ai/api/v1/chat/completions"),
    "lorebary": ("LoreBary proxy", ""),
    "custom": ("Custom OpenAI-compatible endpoint", ""),
}


def endpoint(provider, address):
    address = (address.strip() or PROVIDERS[provider][1]).strip()
    url = urlsplit(address)
    local = url.hostname in {"localhost", "127.0.0.1", "::1"}
    if not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ValueError("Enter an endpoint URL without a login, query string, or fragment.")
    if provider == "openrouter" and url.hostname != "openrouter.ai":
        raise ValueError("Select Custom endpoint to use a gateway other than openrouter.ai.")
    if url.scheme != "https" and not (url.scheme == "http" and local):
        raise ValueError("Use HTTPS for providers or HTTP for a loopback server.")
    path = url.path.rstrip("/")
    if provider == "ollama" and path in {"", "/api"}:
        path = "/api/chat"
    elif provider in {"openrouter", "custom"} and path in {"", "/v1", "/api/v1"}:
        path = (path or "/v1") + "/chat/completions"
    return urlunsplit((url.scheme, url.netloc, path, "", ""))


def request_body(provider, model, messages, context, limit):
    data = {"model": model, "messages": messages, "stream": True}
    if provider == "ollama":
        data.update(think=False, options={"num_ctx": context})
        if limit:
            data["options"]["num_predict"] = limit
    elif limit:
        data["max_tokens"] = limit
    return data


@dataclass
class Event:
    text: str = ""
    done: bool = False
    error: str = ""
    metrics: dict | None = None


def parse_event(provider, line):
    """Accept Ollama NDJSON, OpenAI SSE data lines, and single JSON replies."""
    line = line.strip()
    if not line or line.startswith((b":", b"event:", b"id:", b"retry:")):
        return Event()
    if line.startswith(b"data:"):
        line = line[5:].lstrip()
    if line == b"[DONE]":
        return Event(done=True)
    try:
        event = json.loads(line)
        if not isinstance(event, dict):
            raise ValueError("Expected a JSON object")
        if error := event.get("error"):
            text = error.get("message", "") if isinstance(error, dict) else str(error)
            return Event(error=text or "The provider reported an error.")
        if provider == "ollama":
            text = event.get("message", {}).get("content") or ""
            if not isinstance(text, str):
                raise ValueError("Expected response text")
            return Event(text, event.get("done") is True, metrics=event)
        choices = event.get("choices") or []
        if not choices:
            return Event()
        choice = choices[0]
        message = choice.get("delta") or choice.get("message") or {}
        text = message.get("content") or ""
        if not isinstance(text, str):
            raise ValueError("Expected response text")
        done = bool(choice.get("finish_reason")) or "message" in choice
        return Event(text, done, metrics={"done_reason": choice.get("finish_reason")})
    except (ValueError, AttributeError, IndexError, TypeError):
        return Event(error="The provider returned an unreadable response.")
