"""Streaming chat completion with TTFT, latency, usage and server timing capture."""

import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass


class DeadlineExceeded(Exception):
    pass


@dataclass
class Completion:
    text: str
    finish_reason: str | None
    prompt_tokens: int | None
    completion_tokens: int | None
    ttft_ms: float | None
    reasoning_ttft_ms: float | None
    latency_s: float
    output_tok_per_s: float | None
    server_decode_tok_s: float | None
    cost_usd: float | None = None
    served_model: str | None = None
    # First non-whitespace answer text (reasoning excluded); everyday runs report this as TTFT.
    answer_ttft_ms: float | None = None


def consume_stream(
    stream: Iterable,
    t0: float,
    deadline_s: float,
    clock: Callable[[], float] = time.perf_counter,
) -> Completion:
    """Fold OpenAI-style stream chunks into one Completion. Missing measurements stay None."""
    parts: list[str] = []
    finish = None
    usage = None
    server_tps = None
    ttft = reasoning_ttft = answer_ttft = None
    for chunk in stream:
        now = clock()
        if now - t0 > deadline_s:
            raise DeadlineExceeded(f"request exceeded {deadline_s}s")
        if getattr(chunk, "usage", None) is not None:
            usage = chunk.usage
        timings = getattr(chunk, "timings", None)
        if isinstance(timings, dict) and timings.get("predicted_per_second"):
            server_tps = float(timings["predicted_per_second"])
        for choice in getattr(chunk, "choices", None) or []:
            if getattr(choice, "finish_reason", None):
                finish = choice.finish_reason
            delta = getattr(choice, "delta", None)
            if delta is None:
                continue
            if getattr(delta, "reasoning_content", None) and reasoning_ttft is None:
                reasoning_ttft = (now - t0) * 1000
            content = getattr(delta, "content", None)
            if content:
                if ttft is None:
                    ttft = (now - t0) * 1000
                if answer_ttft is None and content.strip():
                    answer_ttft = (now - t0) * 1000
                parts.append(content)
    latency = clock() - t0
    completion_tokens = getattr(usage, "completion_tokens", None)
    return Completion(
        text="".join(parts),
        finish_reason=finish,
        prompt_tokens=getattr(usage, "prompt_tokens", None),
        completion_tokens=completion_tokens,
        ttft_ms=ttft,
        reasoning_ttft_ms=reasoning_ttft,
        latency_s=latency,
        output_tok_per_s=(completion_tokens / latency if completion_tokens and latency else None),
        server_decode_tok_s=server_tps,
        answer_ttft_ms=answer_ttft,
    )


def stream_completion(
    client,
    model: str,
    prompt: str,
    max_tokens: int,
    deadline_s: float,
    clock: Callable[[], float] = time.perf_counter,
    sampling: dict | None = None,
    extra_body: dict | None = None,
) -> Completion:
    """Default: thinking off, temperature 0. Thinking runs pass `sampling` and `extra_body`."""
    t0 = clock()
    stream = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=max_tokens,
        stream=True,
        stream_options={"include_usage": True},
        timeout=deadline_s,
        **(sampling or {"temperature": 0}),
        extra_body=extra_body or {"chat_template_kwargs": {"enable_thinking": False}},
    )
    return consume_stream(stream, t0, deadline_s, clock)
