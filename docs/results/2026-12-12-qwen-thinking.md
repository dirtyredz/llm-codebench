# qwen4-35b-a3b with thinking on vs off vs Claude, HumanEval+ (2026-12-12)

Run id: full-2-thinking (164 tasks, one attempt each). Same prompt-v1, same sanitizer, same buildhost Docker scoring path and unchanged EvalPlus evaluator as full-1 and the Claude baseline ([2026-12-12-claude-baseline.md](2026-12-12-claude-baseline.md)). Raw evidence stays in gitignored artifacts/ on devpc. EvalPlus fails the canonical HumanEval/32, so the best possible score is 163/164.

## Comparison
| Model | Base pass | HumanEval+ pass | Base % | Plus % | Sum of request latencies | Avg output tokens/answer | Cap hits |
|---|---|---|---|---|---|---|---|
| qwen4-35b-a3b, thinking off (full-1) | 157/164 | 150/164 | 95.7 | 91.5 | 985 s | 346 | 1 (2048 cap, HumanEval/132) |
| **qwen4-35b-a3b, thinking on (full-2-thinking)** | 158/164 | 150/164 | 96.3 | 91.5 | 2763 s | 1006 | 1 (16384 cap, HumanEval/32) |
| claude-sonnet-5-5 (`claude -p`) | 162/164 | 156/164 | 98.8 | 95.1 | 1184 s | 356 | 0 |
| claude-opus-5-5 (`claude -p`) | 163/164 | 156/164 | 99.4 | 95.1 | 1312 s | 382 | 0 |

Average tokens = total output tokens / 164 answers (for qwen thinking this includes reasoning tokens: 165,059 total, max 16,384). Claude latency is a network round trip, not comparable to the LAN GPU box.

## Reading the result
- **Thinking did not improve qwen's HumanEval+ score:** 150/164 both ways (base +1, 157 to 158), at 2.8x the latency and 2.9x the tokens. The Claude models stay 6 plus-tasks ahead.
- Same score, different failures: the two qwen runs share 8 failed tasks (32, 39, 76, 91, 124, 132, 145, 154). Thinking fixed 6 (83, 93, 97, 127, 130, 163) and broke 6 (55, 92, 99, 103, 141, 151). With one attempt at temperature 1.0 this swap is within sampling noise, so the on/off difference is not significant; HumanEval/N counts are single samples.
- The one cap hit with thinking on is HumanEval/32, the task EvalPlus's own evaluator fails for everyone, so it costs nothing. The earlier thinking-off truncation (HumanEval/132) did not recur. No answer was cut off by the 16384 cap that mattered.
- Failed tasks (plus), thinking on: 32, 39, 55, 76, 91, 92, 99, 103, 124, 132, 141, 145, 151, 154.

## Settings for the thinking-on run
- `codebench generate --suite full --run-id full-2-thinking --thinking`; the server request sets `chat_template_kwargs.enable_thinking: true`.
- Sampling is the Qwen model card's thinking-mode set (from the local-llm README): temperature 1.0, top_p 0.95, top_k 20, presence_penalty 0. Thinking off used temperature 0 (greedy), so the two runs also differ in sampling, not only in thinking.
- max_tokens 16384 (server context is 32768, 1 slot; thinking-off used 2048), request deadline 900 s (was 180 s). Reasoning arrives in the stream's `reasoning_content` field and is not part of the scored answer; completion tokens include it.
- Generation took about 50 minutes on gpubox with nothing else using the box.
- Other caveats from the Claude baseline doc still apply (Claude ran via the Claude Code CLI at provider-default sampling and thinking).
