"""Async LLM client using ``httpx.AsyncClient`` streaming SSE."""

from __future__ import annotations

import json
from collections.abc import AsyncGenerator
from typing import cast

import httpx
from loguru import logger

from app.chatbot.domain.value_objects import LLMClientPort
from app.core.config import settings


def _as_dict(value: object) -> dict[str, object] | None:
    if isinstance(value, dict):
        return cast(dict[str, object], value)
    return None


def _as_int(value: object, default: int = 0) -> int:
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip():
        try:
            return int(value.strip())
        except ValueError:
            return default
    return default


class LLMClient(LLMClientPort):
    """Async client for the OpenAI-compatible LLM endpoint."""

    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        api_key: str | None = None,
    ) -> None:
        self.base_url = (base_url or settings.LLM_BASE_URL).rstrip("/")
        self._model = model or settings.LLM_MODEL
        self.api_key = api_key if api_key is not None else settings.LLM_API_KEY

    @property
    def model(self) -> str:
        return self._model

    @staticmethod
    def _accumulate_tool_delta(
        tool_delta: list[dict[str, object]],
        accumulated: dict[int, dict[str, object]],
    ) -> None:
        for part in tool_delta:
            idx = _as_int(part.get("index", 0))
            if idx not in accumulated:
                accumulated[idx] = {
                    "id": str(part.get("id", f"call_{idx}")),
                    "type": "function",
                    "function": {"name": "", "arguments": ""},
                }
            call_id = part.get("id")
            if isinstance(call_id, str) and call_id:
                accumulated[idx]["id"] = call_id
            call_type = part.get("type")
            if isinstance(call_type, str) and call_type:
                accumulated[idx]["type"] = call_type
            func_delta = _as_dict(part.get("function"))
            if func_delta is None:
                continue
            func_info = _as_dict(accumulated[idx].get("function"))
            if func_info is None:
                func_info = {"name": "", "arguments": ""}
                accumulated[idx]["function"] = func_info
            name_chunk = func_delta.get("name")
            if isinstance(name_chunk, str) and name_chunk:
                func_info["name"] = str(func_info.get("name", "")) + name_chunk
            arg_chunk = func_delta.get("arguments")
            if isinstance(arg_chunk, str) and arg_chunk:
                func_info["arguments"] = (
                    str(func_info.get("arguments", "")) + arg_chunk
                )

    async def count_tokens(
        self, messages: list[dict[str, object]]
    ) -> int:
        clean_base = self.base_url.rstrip("/")
        url = (
            f"{clean_base}/messages/count_tokens"
            if clean_base.endswith("/v1")
            else f"{clean_base}/v1/messages/count_tokens"
        )
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["x-api-key"] = self.api_key
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": str(message.get("role", "user")),
                    "content": str(message.get("content") or ""),
                }
                for message in messages
                if message.get("role") in {"user", "assistant", "system"}
            ],
        }
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.post(
                    url, json=payload, headers=headers
                )
            if response.status_code == 200:
                data = _as_dict(response.json())
                if data is not None:
                    input_tokens = data.get("input_tokens")
                    if isinstance(input_tokens, int):
                        return input_tokens
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning(
                f"Failed to count tokens via LLM API: {exc}. Using fallback estimation."
            )
        total_chars = sum(
            len(str(message.get("content") or "")) for message in messages
        )
        return max(1, total_chars // 4)

    def _parse_chunk_events(
        self,
        chunk: dict[str, object],
        accumulated_tools: dict[int, dict[str, object]],
    ) -> list[dict[str, object]]:
        events: list[dict[str, object]] = []
        usage = chunk.get("usage")
        timings = chunk.get("timings")
        if usage is not None or timings is not None:
            events.append(
                {
                    "type": "usage",
                    "data": {
                        "usage": usage or {},
                        "timings": timings or {},
                    },
                }
            )
        choices = chunk.get("choices")
        if isinstance(choices, list) and choices:
            first = _as_dict(choices[0])
            if first is not None:
                delta = _as_dict(first.get("delta"))
                if delta is not None:
                    reasoning = delta.get("reasoning_content")
                    if isinstance(reasoning, str) and reasoning:
                        events.append({"type": "reasoning", "data": reasoning})
                    else:
                        content = delta.get("content")
                        if isinstance(content, str) and content:
                            events.append({"type": "content", "data": content})
                        else:
                            tool_calls_delta = delta.get("tool_calls")
                            if isinstance(tool_calls_delta, list):
                                parts = [
                                    parsed
                                    for item in tool_calls_delta
                                    if (parsed := _as_dict(item)) is not None
                                ]
                                self._accumulate_tool_delta(
                                    parts, accumulated_tools
                                )
        return events

    async def _stream_response(
        self,
        response: httpx.Response,
        accumulated_tools: dict[int, dict[str, object]],
    ) -> AsyncGenerator[dict[str, object], None]:
        async for line in response.aiter_lines():
            stripped = line.strip()
            if not stripped or not stripped.startswith("data: "):
                continue
            data_str = stripped[6:].strip()
            if data_str == "[DONE]":
                return
            try:
                chunk = _as_dict(json.loads(data_str))
            except json.JSONDecodeError:
                continue
            if chunk is None:
                continue
            for event in self._parse_chunk_events(chunk, accumulated_tools):
                yield event

    async def stream_chat(
        self,
        messages: list[dict[str, object]],
        tools: list[dict[str, object]] | None = None,
        max_tokens: int = 20000,
        temperature: float = 0.3,
    ) -> AsyncGenerator[dict[str, object], None]:
        url = f"{self.base_url}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        payload: dict[str, object] = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        accumulated_tools: dict[int, dict[str, object]] = {}
        timeout = httpx.Timeout(60.0, connect=10.0)
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                async with client.stream(
                    "POST", url, headers=headers, json=payload
                ) as response:
                    if response.status_code != 200:
                        body = (await response.aread()).decode(errors="replace")
                        logger.error(
                            f"LLM API returned HTTP {response.status_code}: {body}"
                        )
                        yield {
                            "type": "error",
                            "data": f"Lỗi máy chủ LLM (HTTP {response.status_code})",
                        }
                        return
                    async for event in self._stream_response(
                        response, accumulated_tools
                    ):
                        yield event
            if accumulated_tools:
                yield {
                    "type": "tool_calls_complete",
                    "data": list(accumulated_tools.values()),
                }
            yield {"type": "done", "data": ""}
        except httpx.HTTPError as exc:
            logger.error(f"Failed to communicate with LLM server: {exc}")
            yield {
                "type": "error",
                "data": f"Không thể kết nối đến máy chủ AI: {str(exc)}",
            }


__all__ = ["LLMClient"]
