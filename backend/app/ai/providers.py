"""Local model servers. Whatever goes wrong becomes an error, never a made-up answer."""
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, Iterator, List, Optional, Union

import httpx

from app.core.config import settings
from app.core.errors import ModelOutputError, UnavailableError
from app.core.network import require_local

@dataclass
class ToolCall:
    name: str
    arguments: Dict[str, Any] = field(default_factory=dict)
    id: str = ""

# A message is {"role", "content"} plus, where needed:
#   images      list of base64 strings (user)
#   tool_calls  list of ToolCall (assistant)
#   tool_name, tool_call_id  (tool)
Message = Dict[str, Any]
Part = Union[str, ToolCall]

CUT_OFF = "\n\n[The answer was cut off at the length limit.]"

class Provider(ABC):
    name: str

    @property
    def base_url(self) -> str:
        return settings.AI_BASE_URL.rstrip("/")

    def _client(self, read_timeout: float) -> httpx.Client:
        require_local(self.base_url, "AI_BASE_URL")
        # trust_env=False: a proxy setting must not route prompts out of the network
        return httpx.Client(timeout=httpx.Timeout(read_timeout, connect=5), trust_env=False)

    def _not_running(self) -> UnavailableError:
        return UnavailableError(f"The local model server is not running or not reachable ({self.name} at {self.base_url}).")

    def stream(self, messages: List[Message], *, model: Optional[str] = None,
               tools: Optional[List[dict]] = None, schema: Optional[dict] = None) -> Iterator[Part]:
        """Yield text as the model produces it, and complete tool calls."""
        model = model or settings.TEXT_MODEL
        path, body = self._request(model, messages, tools, schema)
        try:
            with self._client(settings.AI_TIMEOUT) as client:
                with client.stream("POST", self.base_url + path, json=body) as response:
                    if response.status_code != 200:
                        response.read()
                        self._raise_for(response, model)
                    finished = False
                    for part in self._parse(response.iter_lines()):
                        if part is None:
                            finished = True
                        else:
                            yield part
                    if not finished:
                        raise UnavailableError("The model server stopped in the middle of the answer.")
        except httpx.TimeoutException:
            raise UnavailableError(f"The model did not respond within {settings.AI_TIMEOUT} seconds.")
        except httpx.ConnectError:
            raise self._not_running()
        except httpx.TransportError:
            raise UnavailableError("The connection to the model server was lost in the middle of the answer.")

    def complete(self, messages: List[Message], *, model: Optional[str] = None, schema: Optional[dict] = None) -> str:
        return "".join(p for p in self.stream(messages, model=model, schema=schema) if isinstance(p, str)).strip()

    def installed_models(self) -> List[str]:
        try:
            with self._client(5) as client:
                response = client.get(self.base_url + self._models_path)
                response.raise_for_status()
                return sorted(self._model_names(response.json()))
        except (httpx.HTTPError, ValueError, KeyError):
            raise self._not_running()

    def _raise_for(self, response: httpx.Response, model: str) -> None:
        try:
            error = response.json().get("error", "")
            detail = error.get("message", "") if isinstance(error, dict) else str(error)
        except ValueError:
            detail = ""
        if "does not support tools" in detail:
            raise UnavailableError(f"The model '{model}' cannot use tools. Choose a model that supports tool calling.")
        if response.status_code == 404:
            raise UnavailableError(self._missing_model(model))
        raise UnavailableError(f"The model server refused the request (HTTP {response.status_code}). {detail[:200]}".strip())

    _models_path: str

    @abstractmethod
    def _missing_model(self, model: str) -> str: ...

    @abstractmethod
    def _model_names(self, body: dict) -> List[str]: ...

    @abstractmethod
    def _request(self, model, messages, tools, schema) -> tuple: ...

    @abstractmethod
    def _parse(self, lines: Iterator[str]) -> Iterator[Optional[Part]]:
        """Yield parts, then None once the server says the answer is complete."""

class OllamaProvider(Provider):
    name = "ollama"
    _models_path = "/api/tags"

    def _missing_model(self, model):
        return f"The model '{model}' is not installed. Install it once with: ollama pull {model}"

    def _model_names(self, body):
        return [m["name"] for m in body["models"]]

    def _request(self, model, messages, tools, schema):
        def convert(m):
            out = {"role": m["role"], "content": m["content"]}
            if m.get("images"):
                out["images"] = m["images"]
            if m.get("tool_calls"):
                out["tool_calls"] = [{"function": {"name": c.name, "arguments": c.arguments}} for c in m["tool_calls"]]
            if m.get("tool_name"):
                out["tool_name"] = m["tool_name"]
            return out

        body = {
            "model": model,
            "messages": [convert(m) for m in messages],
            "stream": True,
            "think": False,
            "options": {
                "temperature": settings.AI_TEMPERATURE,
                "num_predict": settings.AI_MAX_TOKENS,
                "num_ctx": settings.AI_CONTEXT_TOKENS,  # Ollama silently drops what does not fit its small default
            },
        }
        if tools:
            body["tools"] = [{"type": "function", "function": t} for t in tools]
        if schema:
            body["format"] = schema
        return "/api/chat", body

    def _parse(self, lines):
        for line in lines:
            if not line:
                continue
            data = json.loads(line)
            if data.get("error"):
                raise UnavailableError(f"The model server reported an error: {str(data['error'])[:200]}")
            message = data.get("message", {})
            if message.get("content"):
                yield message["content"]
            for call in message.get("tool_calls") or []:
                yield ToolCall(call["function"]["name"], call["function"].get("arguments") or {}, call.get("id") or "")
            if data.get("done"):
                if data.get("done_reason") == "length":
                    yield CUT_OFF
                yield None

class OpenAICompatibleProvider(Provider):
    """llama.cpp's llama-server and vLLM both offer this protocol."""
    _models_path = "/v1/models"

    def __init__(self, name: str):
        self.name = name

    def _missing_model(self, model):
        return f"The model server does not offer the model '{model}'."

    def _model_names(self, body):
        return [m["id"] for m in body["data"]]

    def _request(self, model, messages, tools, schema):
        def convert(m):
            out = {"role": m["role"], "content": m["content"]}
            if m.get("images"):
                out["content"] = [{"type": "text", "text": m["content"]}] + [
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{data}"}} for data in m["images"]]
            if m.get("tool_calls"):
                out["tool_calls"] = [{"id": c.id, "type": "function", "function": {
                    "name": c.name, "arguments": json.dumps(c.arguments)}} for c in m["tool_calls"]]
            if m.get("tool_call_id"):
                out["tool_call_id"] = m["tool_call_id"]
            return out

        body = {
            "model": model,
            "messages": [convert(m) for m in messages],
            "stream": True,
            "temperature": settings.AI_TEMPERATURE,
            "max_tokens": settings.AI_MAX_TOKENS,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        if tools:
            body["tools"] = [{"type": "function", "function": t} for t in tools]
        if schema:
            body["response_format"] = {"type": "json_schema", "json_schema": {"name": "answer", "schema": schema}}
        return "/v1/chat/completions", body

    def _parse(self, lines):
        calls: Dict[int, dict] = {}
        for line in lines:
            if not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if payload == "[DONE]":
                break
            data = json.loads(payload)
            if data.get("error"):
                raise UnavailableError(f"The model server reported an error: {str(data['error'])[:200]}")
            for choice in data.get("choices", []):
                delta = choice.get("delta") or {}
                if delta.get("content"):
                    yield delta["content"]
                for piece in delta.get("tool_calls") or []:  # arguments arrive as text fragments
                    call = calls.setdefault(piece.get("index", 0), {"id": "", "name": "", "arguments": ""})
                    function = piece.get("function") or {}
                    call["id"] = piece.get("id") or call["id"]
                    call["name"] = function.get("name") or call["name"]
                    call["arguments"] += function.get("arguments") or ""
                if choice.get("finish_reason"):
                    for _, call in sorted(calls.items()):
                        try:
                            arguments = json.loads(call["arguments"] or "{}")
                        except ValueError:
                            raise ModelOutputError("The model produced an unreadable tool call.")
                        yield ToolCall(call["name"], arguments, call["id"])
                    calls = {}
                    if choice["finish_reason"] == "length":
                        yield CUT_OFF
                    yield None

PROVIDERS = {
    "ollama": OllamaProvider(),
    "llama_cpp": OpenAICompatibleProvider("llama_cpp"),
    "vllm": OpenAICompatibleProvider("vllm"),
}

def get_provider() -> Provider:
    return PROVIDERS[settings.AI_PROVIDER]
