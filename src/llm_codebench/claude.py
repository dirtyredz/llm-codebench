"""Anthropic API backend: per-model request settings, price table and the hard budget guard."""

import math
import time
from collections.abc import Callable

from llm_codebench.stream import Completion, DeadlineExceeded

# USD per 1M tokens (in, out). Thinking tokens bill as output and are included in output_tokens.
PRICES = {
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}
# Model-gated request settings (no temperature/top_p: the API rejects non-default values).
SETTINGS = {
    "claude-sonnet-5-5": {"max_tokens": 2048, "thinking": {"type": "between_tools"}},
    "claude-opus-5-5": {"max_tokens": 8192, "output_config": {"effort": "low"}},
}
DEFAULT_BUDGET_USD = 15.00


def request_kwargs(model: str, prompt: str, deadline_s: float) -> dict:
    return {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "timeout": deadline_s,
        **SETTINGS[model],
    }


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    p_in, p_out = PRICES[model]
    return (input_tokens * p_in + output_tokens * p_out) / 1_000_000


def worst_case_usd(model: str, prompt: str) -> float:
    return cost_usd(model, math.ceil(len(prompt) / 3), SETTINGS[model]["max_tokens"])


def stream_claude(
    client,
    model: str,
    prompt: str,
    deadline_s: float,
    clock: Callable[[], float] = time.perf_counter,
) -> Completion:
    t0 = clock()
    parts: list[str] = []
    ttft = None
    with client.messages.stream(**request_kwargs(model, prompt, deadline_s)) as stream:
        for text in stream.text_stream:
            now = clock()
            if now - t0 > deadline_s:
                raise DeadlineExceeded(f"request exceeded {deadline_s}s")
            if text and ttft is None:
                ttft = (now - t0) * 1000
            parts.append(text)
        final = stream.get_final_message()
    latency = clock() - t0
    in_tok, out_tok = final.usage.input_tokens, final.usage.output_tokens
    return Completion(
        text="".join(parts),
        finish_reason="length" if final.stop_reason == "max_tokens" else "stop",
        prompt_tokens=in_tok,
        completion_tokens=out_tok,
        ttft_ms=ttft,
        reasoning_ttft_ms=None,
        latency_s=latency,
        output_tok_per_s=(out_tok / latency if out_tok and latency else None),
        server_decode_tok_s=None,
        cost_usd=cost_usd(model, in_tok, out_tok),
    )


class ClaudeApi:
    """Backend: Anthropic API with a hard per-invocation spend cap (prior spend included)."""

    provider = "claude"

    def __init__(
        self, model: str, client, budget_usd: float, prior_spend: float, deadline_s: float
    ):
        if model not in PRICES:
            raise SystemExit(f"unknown claude model {model!r}; known: {', '.join(PRICES)}")
        self.model, self.client, self.cap = model, client, budget_usd
        self.spent, self.deadline_s = prior_spend, deadline_s
        self.manifest = {
            "provider": self.provider,
            "model": model,
            "params": {
                "max_tokens": SETTINGS[model]["max_tokens"],
                "temperature": "omitted (API removed it)",
                "thinking": SETTINGS[model].get("thinking", "cannot be disabled (param omitted)"),
                "effort": SETTINGS[model].get("output_config", {}).get("effort"),
                "prices_usd_per_mtok": {"in": PRICES[model][0], "out": PRICES[model][1]},
                "budget_usd": budget_usd,
                "deadline_s": deadline_s,
                "retries": 0,
            },
        }

    def before(self, prompt: str) -> None:
        worst = worst_case_usd(self.model, prompt)
        if self.spent + worst > self.cap:
            raise SystemExit(
                f"budget guard: spent ${self.spent:.4f} + worst case ${worst:.4f} "
                f"exceeds cap ${self.cap:.2f}; stopped before sending"
            )

    def call(self, prompt: str) -> Completion:
        c = stream_claude(self.client, self.model, prompt, self.deadline_s)
        self.spent += c.cost_usd or 0.0
        print(f"spend ${self.spent:.4f} / ${self.cap:.2f}", flush=True)
        return c
