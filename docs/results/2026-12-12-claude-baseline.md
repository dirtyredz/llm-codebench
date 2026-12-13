# Claude baseline vs qwen4-35b-a3b, HumanEval+ (2026-12-12)

Run ids: full-1 (qwen), claude-cli-sonnet-full-1, claude-cli-opus-full-1; all 164 tasks, one attempt each, same prompt-v1, same sanitizer, same buildhost Docker scoring path and unchanged EvalPlus evaluator. Raw evidence stays in gitignored artifacts/ on devpc. EvalPlus's own evaluator fails the canonical HumanEval/32, so the best possible score is 163/164 (all three models miss it).

| Model | Backend | Base pass | HumanEval+ pass | Base % | Plus % | Cost | Sum of request latencies | Output tokens |
|---|---|---|---|---|---|---|---|---|
| qwen4-35b-a3b | llama-server, gpubox | 157/164 | 150/164 | 95.7 | 91.5 | $0 (local) | 985 s (1 truncation) | 56,803 |
| claude-sonnet-5-5 | `claude -p`, subscription | 162/164 | 156/164 | 98.8 | 95.1 | $1.16 equivalent (not billed) | 1184 s | 58,377 |
| claude-opus-5-5 | `claude -p`, subscription | 163/164 | 156/164 | 99.4 | 95.1 | $2.38 equivalent (not billed) | 1312 s | 62,653 |

Cost is the `total_cost_usd` Claude Code reported; it ran on the owner's subscription, so nothing was billed. No API key and no paid API call was used.

## Failed HumanEval+ tasks (HumanEval/N)
- qwen: 32, 39, 76, 83, 91, 93, 97, 124, 127, 130, 132, 145, 154, 163
- Sonnet: 32, 76, 91, 99, 116, 132, 141, 151
- Opus: 32, 91, 99, 124, 125, 132, 141, 151
- Missed by all three: 32 (evaluator defect), 91, 132. Both Claude models also miss 99, 141 and 151.

## Reading the result
Both Claude models beat qwen by 6 plus-tasks (95.1% vs 91.5%). Sonnet and Opus tie on HumanEval+ and differ by one task on base (162 vs 163); HumanEval is near saturation for these models, so the gap between Sonnet and Opus is within noise (single attempt, 164 tasks). Latencies are not comparable to qwen (network round trip vs a LAN GPU box).

## Method differences (not a like-for-like run)
- **Path:** each Claude task ran through the Claude Code CLI (`claude -p --output-format json --tools "" --system-prompt <short neutral prompt> --no-session-persistence --strict-mcp-config --disable-slash-commands --setting-sources ""`, temp cwd), not a raw API call. The harness adds its own request framing, so results are not directly comparable to the raw API.
- **Temperature:** qwen ran at temperature 0; the CLI path gives no temperature control, so Claude ran at provider defaults (single sample, not deterministic).
- **Thinking:** qwen ran with thinking off. The CLI does not expose a thinking switch here, and Opus 5.5 cannot disable thinking at the API level, so Claude ran at its defaults (thinking may have contributed to accuracy; its tokens are included in the output-token and cost figures).
- **max_tokens:** qwen was capped at 2048 output tokens; the CLI path has no such cap in this setup. Claude had 0 truncations.
- **TTFT and server decode speed:** not measured on the CLI path (n/a).
- **Retry:** HumanEval/13 on the Sonnet run was re-attempted once after a harness bug (Windows temp-dir cleanup race, fixed in 42d96bf); the earlier attempt was a transport failure with no result, so the final attempt is the one scored.
- An API backend with a hard budget cap (`--provider claude`, $15 default) is built and unit-tested but was not run: no API key was available and the owner chose the subscription.

Reproduce: the archived run dirs (`claude-cli-sonnet-full-1`, `claude-cli-opus-full-1`) are summarised with `codebench compare artifacts/<run-dir> ...`; a fresh run needs `--effort medium` (the launcher script that produced them was retired, see README).
