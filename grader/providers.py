# -*- coding: utf-8 -*-
"""Model-agnostic model client layer.

A grader only ever talks to the ``ModelClient`` protocol::

    resp = client.chat(messages=[{"role": "user", "content": [text_part, image_part, ...]}],
                       json_mode=True)

``content`` parts are dicts: {"type": "text", "text": str} or
{"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}}.

Providers shipped:
  - OpenAICompatClient : any OpenAI-compatible chat endpoint
                         (OpenAI, Moonshot, DeepSeek, Qwen/DashScope, vLLM, Ollama, ...)
  - AnthropicClient    : Anthropic Messages API
  - MockClient         : offline plumbing test, no network
"""
from __future__ import annotations

import base64
import io
import json
import os
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol, Sequence


@dataclass
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0

    def __add__(self, other: "Usage") -> "Usage":
        return Usage(self.prompt_tokens + other.prompt_tokens,
                     self.completion_tokens + other.completion_tokens)


@dataclass
class ChatResponse:
    text: str
    usage: Usage = field(default_factory=Usage)
    raw: Any = None


class ModelClient(Protocol):
    def chat(self, messages: list[dict], json_mode: bool = False,
             max_tokens: int | None = None, **params: Any) -> ChatResponse: ...


def text_part(text: str) -> dict:
    return {"type": "text", "text": text}


def image_part(path: str | Path, max_side: int = 1600, quality: int = 85) -> dict:
    """Read an image file, downscale so the long edge <= max_side, base64-encode."""
    from PIL import Image
    im = Image.open(path)
    if im.mode != "RGB":
        im = im.convert("RGB")
    if max(im.size) > max_side:
        r = max_side / max(im.size)
        im = im.resize((max(1, round(im.width * r)), max(1, round(im.height * r))))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality)
    b64 = base64.b64encode(buf.getvalue()).decode()
    return {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}


class OpenAICompatClient:
    """Any OpenAI-compatible ``/chat/completions`` endpoint."""

    def __init__(self, base_url: str, api_key: str, model: str,
                 timeout: int = 300, default_params: dict | None = None):
        try:
            from openai import OpenAI
        except ImportError as e:
            raise RuntimeError("pip install openai") from e
        self.model = model
        self.timeout = timeout
        self.default_params = default_params or {}
        self._client = OpenAI(base_url=base_url.rstrip("/"), api_key=api_key, timeout=timeout)

    def chat(self, messages, json_mode=False, max_tokens=None, **params):
        kwargs = dict(self.default_params)
        kwargs.update(params)
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        if max_tokens:
            kwargs["max_completion_tokens"] = max_tokens  # 新参数名；旧端点自动回退
        try:
            resp = self._client.chat.completions.create(model=self.model, messages=messages, **kwargs)
        except Exception as e:
            msg = str(e)
            if max_tokens and ("max_completion_tokens" in msg and "not supported" in msg
                               or "Unsupported parameter" in msg and "max_completion_tokens" in msg):
                kwargs.pop("max_completion_tokens", None)
                kwargs["max_tokens"] = max_tokens
                resp = self._client.chat.completions.create(model=self.model, messages=messages, **kwargs)
            elif "'temperature'" in msg and ("not support" in msg or "Unsupported value" in msg):
                # 推理模型等只允许默认 temperature：剥掉采样参数后重试一次
                kwargs.pop("temperature", None)
                resp = self._client.chat.completions.create(model=self.model, messages=messages, **kwargs)
            else:
                raise
        u = getattr(resp, "usage", None)
        return ChatResponse(
            text=resp.choices[0].message.content or "",
            usage=Usage(prompt_tokens=getattr(u, "prompt_tokens", 0) or 0,
                        completion_tokens=getattr(u, "completion_tokens", 0) or 0),
            raw=resp,
        )


class AnthropicClient:
    """Anthropic Messages API (claude-*)."""

    def __init__(self, api_key: str, model: str, timeout: int = 300,
                 default_params: dict | None = None):
        try:
            import anthropic
        except ImportError as e:
            raise RuntimeError("pip install anthropic") from e
        self.model = model
        self.default_params = default_params or {}
        self._client = anthropic.Anthropic(api_key=api_key, timeout=timeout)

    def chat(self, messages, json_mode=False, max_tokens=None, **params):
        system, user_msgs = [], []
        for m in messages:  # anthropic splits system out; images become source blocks
            role = m["role"]
            content = m["content"]
            if isinstance(content, str):
                content = [text_part(content)]
            blocks = []
            for part in content:
                if part["type"] == "text":
                    blocks.append({"type": "text", "text": part["text"]})
                elif part["type"] == "image_url":
                    url = part["image_url"]["url"]
                    b64 = url.split(",", 1)[1] if url.startswith("data:") else None
                    if b64 is None:
                        raise ValueError("Anthropic client needs base64 data URLs")
                    blocks.append({"type": "image",
                                   "source": {"type": "base64", "media_type": "image/jpeg",
                                              "data": b64}})
            (system if role == "system" else user_msgs).append({"role": role, "content": blocks})
        kwargs = dict(self.default_params)
        kwargs.update(params)
        resp = self._client.messages.create(
            model=self.model, system=" ".join(b["content"][0]["text"] for b in system),
            messages=user_msgs, max_tokens=max_tokens or 4096, **kwargs)
        u = getattr(resp, "usage", None)
        return ChatResponse(
            text="".join(b.text for b in resp.content if b.type == "text"),
            usage=Usage(prompt_tokens=getattr(u, "input_tokens", 0) or 0,
                        completion_tokens=getattr(u, "output_tokens", 0) or 0),
            raw=resp,
        )


class MockClient:
    """Offline client for pipeline tests: full marks, extracts ids from the prompt."""

    def chat(self, messages, json_mode=False, max_tokens=None, **params):
        prompt = " ".join(p.get("text", "") for m in messages
                          for p in (m["content"] if isinstance(m["content"], list)
                                    else [text_part(m["content"])]))
        ids = re.findall(r'"id"\s*:\s*"([^"]+)"', prompt)
        if "summary_json" in prompt[:300]:
            body = {"strengths": [
                        {"zh": "mock：数据记录完整规范。",
                         "en": "mock: data recording is complete and neat."},
                        {"zh": "mock：误差分析意识好。",
                         "en": "mock: good error-analysis awareness."}],
                    "notes": [{"zh": "mock：注意统一百分误差的有效数字。",
                               "en": "mock: keep consistent significant figures "
                                     "in percentage errors."}]}
        elif "translate_json" in prompt[:300]:
            def _items(key):
                m = re.search(r'"%s"\s*:\s*\[(.*?)\]' % key, prompt, re.S)
                return re.findall(r'"([^"]*)"', m.group(1)) if m else []
            body = {"translations": [
                        {"id": i, "feedback_en": f"mock EN feedback for {i}.",
                         "advice_en": f"mock EN advice for {i}."} for i in ids],
                    "summary": {"strengths_en": [f"mock EN strength {k + 1}."
                                                 for k in range(len(_items("strengths_zh")))],
                                "notes_en": [f"mock EN note {k + 1}."
                                             for k in range(len(_items("notes_zh")))]}}
        elif "page_map" in prompt[:200] or "PageMap" in prompt[:400]:
            pages = re.findall(r"page (\d+)", prompt)
            n = max([int(p) for p in pages], default=1)
            body = {"page_map": {i: list(range(1, n + 1)) for i in
                                 dict.fromkeys(re.findall(r'"task_id"\s*:\s*"([^"]+)"', prompt))}}
        else:
            marks = dict(zip(ids, [int(x) for x in re.findall(r'"max"\s*:\s*(\d+)', prompt)]))
            body = {"verdicts": [{"id": i, "score": mx, "confidence": "mock",
                                  "feedback_zh": "mock 判定：未接入真实模型。",
                                  "feedback_en": "mock verdict: no real model attached.",
                                  "advice_zh": "", "advice_en": ""}
                                 for i, mx in marks.items()]}
        return ChatResponse(text=json.dumps(body, ensure_ascii=False), usage=Usage())


def _env(key_env: str) -> str:
    """Resolve an API key: environment variable first, then fallback files.

    Fallback order when the env var is not set:
      1. ``.env`` in the current directory (KEY=VALUE lines)
      2. ``auth.json`` from Codex CLI (``~/.codex/auth.json`` or ``.codex/auth.json``),
         matching the requested key name or the generic ``OPENAI_API_KEY`` entry.
    """
    key = os.environ.get(key_env, "")
    if key:
        return key
    env_file = Path(".env")
    if env_file.is_file():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                if k.strip() == key_env:
                    v = v.strip().strip('"').strip("'")
                    if v:
                        return v
    for p in (Path.home() / ".codex" / "auth.json", Path(".codex") / "auth.json"):
        if p.is_file():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                continue
            for k in (key_env, "OPENAI_API_KEY", "api_key"):
                v = data.get(k)
                if isinstance(v, str) and v.strip():
                    return v.strip()
    raise RuntimeError(
        f"environment variable {key_env} is not set "
        f"(tried: env, .env, ~/.codex/auth.json, .codex/auth.json)")


def load_codex_model_config() -> dict:
    """Read model name + base_url from the Codex CLI config (~/.codex/config.toml).

    Returns {"model", "base_url", "wire_api", "provider_name"}; empty strings
    when the file or keys are missing.
    """
    cfg_path = Path.home() / ".codex" / "config.toml"
    if not cfg_path.is_file():
        return {"model": "", "base_url": "", "wire_api": "", "provider_name": ""}
    try:
        import tomllib
        data = tomllib.loads(cfg_path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - unreadable config -> caller raises
        return {"model": "", "base_url": "", "wire_api": "", "provider_name": ""}
    provider_name = data.get("model_provider", "")
    prov = (data.get("model_providers") or {}).get(provider_name) or {}
    return {"model": data.get("model", ""),
            "base_url": prov.get("base_url", ""),
            "wire_api": prov.get("wire_api", ""),
            "provider_name": provider_name}


def build_client(cfg: dict) -> ModelClient:
    """Instantiate a client from the ``model:`` block of the config file.

    With ``from_codex: true``, model and base_url are read from the Codex CLI
    config (~/.codex/config.toml) so switching models only touches Codex.
    """
    provider = cfg.get("provider", "openai_compat")
    params = cfg.get("params", {})
    if cfg.get("from_codex"):
        cx = load_codex_model_config()
        if not cx["model"] or not cx["base_url"]:
            raise RuntimeError(
                "from_codex is set but ~/.codex/config.toml has no model/base_url "
                "(model=%r, provider=%r)" % (cx["model"], cx["provider_name"]))
        cfg = {**cfg, "model": cx["model"], "base_url": cx["base_url"]}
        print(f"[model / 模型] {cx['model']}")
    if provider == "openai_compat":
        return OpenAICompatClient(
            base_url=cfg["base_url"],
            api_key=_env(cfg.get("api_key_env", "OPENAI_API_KEY")),
            model=cfg["model"],
            timeout=cfg.get("timeout", 300),
            default_params=params,
        )
    if provider == "anthropic":
        return AnthropicClient(
            api_key=_env(cfg.get("api_key_env", "ANTHROPIC_API_KEY")),
            model=cfg["model"],
            timeout=cfg.get("timeout", 300),
            default_params=params,
        )
    if provider == "mock":
        return MockClient()
    raise ValueError(f"unknown provider: {provider}")


def chat_with_retry(client: ModelClient, messages: Sequence[dict], json_mode: bool = False,
                    max_tokens: int | None = None, retries: int = 2,
                    retry_delay: float = 5.0, **params) -> ChatResponse:
    """Call client.chat with retry/backoff; raises the last error after ``retries``."""
    last = None
    for attempt in range(retries + 1):
        try:
            return client.chat(list(messages), json_mode=json_mode, max_tokens=max_tokens, **params)
        except Exception as e:  # noqa: BLE001 - network errors vary by provider
            last = e
            if attempt < retries:
                time.sleep(retry_delay * (attempt + 1))
    raise RuntimeError(f"model call failed after {retries + 1} attempts: {last}")
