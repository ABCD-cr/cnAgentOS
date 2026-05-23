import json
from typing import Generator


def _build_client_kwargs(engine: dict, user_message: str) -> tuple[dict, str | None]:
    """构建 chat.completions.create 参数，返回 (kwargs, error)。"""
    if not user_message or not user_message.strip():
        return {}, "请输入测试消息"
    messages = [
        {"role": "system", "content": engine.get("system_prompt") or "You are a helpful assistant"},
        {"role": "user", "content": user_message.strip()},
    ]
    kwargs = {
        "model": engine["model_code"],
        "messages": messages,
        "stream": bool(engine.get("stream_enabled")),
    }
    effort = (engine.get("reasoning_effort") or "").strip()
    if effort:
        kwargs["reasoning_effort"] = effort

    extra_raw = engine.get("extra_body") or "{}"
    try:
        extra = json.loads(extra_raw) if isinstance(extra_raw, str) else extra_raw
        if extra and isinstance(extra, dict):
            kwargs["extra_body"] = extra
    except json.JSONDecodeError:
        return {}, "extra_body 不是合法 JSON"

    return kwargs, None


def _delta_text(delta) -> str:
    if not delta:
        return ""
    parts = []
    for attr in ("content", "reasoning_content", "reasoning"):
        val = getattr(delta, attr, None)
        if val:
            parts.append(val)
    return "".join(parts)


def chat_completion(engine: dict, user_message: str) -> tuple[bool, str, dict]:
    """非流式或流式聚合后一次性返回 (成功, 内容或错误, usage)。"""
    try:
        from openai import OpenAI
    except ImportError:
        return False, "未安装 openai 库，请在项目 venv 中执行: pip install openai", {}

    kwargs, err = _build_client_kwargs(engine, user_message)
    if err:
        return False, err, {}

    client = OpenAI(api_key=engine["api_key"], base_url=engine["base_url"])

    try:
        if kwargs.get("stream"):
            content_parts = []
            usage = {"prompt_tokens": 0, "completion_tokens": 0}
            stream = client.chat.completions.create(**kwargs)
            for chunk in stream:
                if chunk.choices:
                    text = _delta_text(chunk.choices[0].delta)
                    if text:
                        content_parts.append(text)
                if getattr(chunk, "usage", None) and chunk.usage:
                    usage = {
                        "prompt_tokens": chunk.usage.prompt_tokens or 0,
                        "completion_tokens": chunk.usage.completion_tokens or 0,
                    }
            text = "".join(content_parts)
            return True, text or "(无文本返回)", usage

        response = client.chat.completions.create(**{**kwargs, "stream": False})
        text = ""
        if response.choices:
            msg = response.choices[0].message
            text = getattr(msg, "content", None) or ""
        usage = {"prompt_tokens": 0, "completion_tokens": 0}
        if getattr(response, "usage", None):
            usage = {
                "prompt_tokens": response.usage.prompt_tokens or 0,
                "completion_tokens": response.usage.completion_tokens or 0,
            }
        return True, text or "(无文本返回)", usage
    except Exception as e:
        return False, str(e), {}


def chat_completion_events(engine: dict, user_message: str) -> Generator[dict, None, None]:
    """
    流式事件生成器。事件类型:
    - delta: {"type":"delta","content":"..."}
    - usage: {"type":"usage","prompt_tokens":n,"completion_tokens":n}
    - error: {"type":"error","message":"..."}
    - done:  {"type":"done"}
    """
    try:
        from openai import OpenAI
    except ImportError:
        yield {"type": "error", "message": "未安装 openai 库，请在项目 venv 中执行: pip install openai"}
        return

    kwargs, err = _build_client_kwargs(engine, user_message)
    if err:
        yield {"type": "error", "message": err}
        return

    client = OpenAI(api_key=engine["api_key"], base_url=engine["base_url"])

    try:
        if not kwargs.get("stream"):
            ok, content, usage = chat_completion(engine, user_message)
            if ok:
                if content:
                    yield {"type": "delta", "content": content}
                yield {
                    "type": "usage",
                    "prompt_tokens": usage.get("prompt_tokens", 0),
                    "completion_tokens": usage.get("completion_tokens", 0),
                }
                yield {"type": "done"}
            else:
                yield {"type": "error", "message": content}
            return

        stream_kwargs = {**kwargs, "stream_options": {"include_usage": True}}
        try:
            stream = client.chat.completions.create(**stream_kwargs)
        except Exception:
            stream = client.chat.completions.create(**kwargs)
        has_content = False
        for chunk in stream:
            if chunk.choices:
                text = _delta_text(chunk.choices[0].delta)
                if text:
                    has_content = True
                    yield {"type": "delta", "content": text}
            if getattr(chunk, "usage", None) and chunk.usage:
                yield {
                    "type": "usage",
                    "prompt_tokens": chunk.usage.prompt_tokens or 0,
                    "completion_tokens": chunk.usage.completion_tokens or 0,
                }
        if not has_content:
            yield {"type": "delta", "content": "(无文本返回)"}
        yield {"type": "done"}
    except Exception as e:
        yield {"type": "error", "message": str(e)}
