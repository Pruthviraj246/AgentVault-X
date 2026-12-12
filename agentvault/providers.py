import asyncio
import json
from time import monotonic
from typing import Literal

import httpx
from pydantic import BaseModel, Field, ValidationError

from .config import Fault

URL = {
    "groq": "https://api.groq.com/openai/v1",
    "openrouter": "https://openrouter.ai/api/v1",
}


class Function(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    arguments: str = Field(max_length=4096)


class Call(BaseModel):
    id: str = Field(min_length=1, max_length=256)
    type: Literal["function"]
    function: Function


class Message(BaseModel):
    role: Literal["assistant"] = "assistant"
    content: str | None = Field(None, max_length=32768)
    tool_calls: list[Call] | None = Field(None, max_length=16)


class Provider:
    def __init__(self, name, settings, client):
        self.name, self.settings, self.client = name, settings, client
        self.capabilities = {}

    @property
    def key(self):
        return getattr(self.settings, self.name + "_api_key").get_secret_value()

    async def request(self, method, path, deadline, body=None, on_retry=None):
        if not self.key:
            raise Fault("PROVIDER_NOT_CONFIGURED", 503)
        for attempt in range(2):
            delay = 0.1
            remain = deadline - monotonic()
            if remain <= 0:
                raise Fault("DEADLINE", 503)
            try:
                res = await self.client.request(
                    method,
                    URL[self.name] + path,
                    headers={"Authorization": "Bearer " + self.key},
                    json=body,
                    timeout=min(remain, self.settings.provider_timeout_seconds),
                )
            except httpx.TimeoutException:
                code = "PROVIDER_TIMEOUT"
            except httpx.TransportError:
                code = "PROVIDER_CONNECTION"
            else:
                if res.is_success:
                    try:
                        return res.json()
                    except ValueError:
                        raise Fault("INVALID_PROVIDER_RESPONSE", 502) from None
                code = {
                    401: "PROVIDER_AUTH",
                    403: "PROVIDER_AUTH",
                    429: "RATE_LIMIT",
                    404: "MODEL_UNAVAILABLE",
                    400: "INVALID_MODEL_OR_OPTIONS",
                    422: "INVALID_MODEL_OR_OPTIONS",
                }.get(res.status_code, "PROVIDER_UPSTREAM")
                if res.status_code < 500 and res.status_code != 429:
                    raise Fault(code, 502)
            if not attempt:
                delay = 0.1
                if "res" in locals():
                    try:
                        delay = max(0.1, float(res.headers.get("Retry-After", ".1")))
                    except ValueError:
                        pass
                if delay > min(2, deadline - monotonic()):
                    break
                await asyncio.sleep(delay)
                if on_retry:
                    on_retry(code)
        raise Fault(code, 503)

    async def catalog(self):
        data = await self.request(
            "GET", "/models", monotonic() + self.settings.provider_timeout_seconds
        )
        try:
            models = [
                {
                    "id": v["id"],
                    "tools": (
                        "supported"
                        if "tools" in v["supported_parameters"]
                        else "unsupported"
                    )
                    if isinstance(v.get("supported_parameters"), list)
                    else "unknown",
                }
                for v in data["data"]
                if isinstance(v.get("id"), str)
                and self.settings.clean(v["id"]) == v["id"]
            ]
            self.capabilities = {m["id"]: m["tools"] for m in models}
            return models
        except (TypeError, KeyError, AttributeError):
            raise Fault("INVALID_PROVIDER_RESPONSE", 502) from None

    async def complete(self, agent, messages, tools, deadline, on_retry=None):
        if not self.key:
            raise Fault("PROVIDER_NOT_CONFIGURED", 503)
        if not agent["model"]:
            raise Fault("MODEL_NOT_CONFIGURED", 503)
        body = {
            "model": agent["model"],
            "messages": messages,
            "temperature": agent["temperature"],
            "max_completion_tokens" if self.name == "groq" else "max_tokens": agent[
                "output_limit"
            ],
        }
        if tools and self.capabilities.get(agent["model"]) == "unsupported":
            raise Fault("MODEL_TOOLS_UNSUPPORTED")
        if tools:
            body["tools"] = tools
        data = await self.request("POST", "/chat/completions", deadline, body, on_retry)
        try:
            choice = data["choices"][0]
            msg = Message.model_validate(choice["message"])
            usage = validated_usage(data.get("usage"))
            return (
                msg,
                usage,
                self.settings.clean(str(choice.get("finish_reason") or ""))[:80],
            )
        except (KeyError, IndexError, TypeError, ValidationError):
            raise Fault("INVALID_PROVIDER_RESPONSE", 502) from None


def proposal(name, args, index=0):
    return Call(
        id=f"fixture-{index}",
        type="function",
        function=Function(name=name, arguments=json.dumps(args)),
    )


def validated_usage(raw):
    keys = ("prompt_tokens", "completion_tokens", "total_tokens")
    raw = raw if isinstance(raw, dict) else {}
    usage = {
        k: v if type(v := raw.get(k)) is int and 0 <= v <= 2**53 else None for k in keys
    }
    p, c, t = usage.values()
    if t is not None and (
        t < max(p or 0, c or 0) or (p is not None and c is not None and t != p + c)
    ):
        usage["total_tokens"] = None
    return usage
