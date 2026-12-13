# Measuring AI coding ability: why HumanEval+ tied Opus and Sonnet, and what to add

Date: 2026-12-12. Method: adversarial research. One researcher argued that HumanEval+ is a fair measure, the other argued it can't separate strong models, and the research director checked the key claims against primary sources. Every number below is dated. "(secondary)" marks figures that came from blogs or aggregators.

## Question and decision at stake

Owner's question: "with the benchmarking, it measured opus and sonnet at the same level despite opus beign a stronger developr. this doesnt match what ive seeon on the internet, get a research team together see how others are measuring ai coding ability"

Decision: should llm-codebench trust its HumanEval+ result (Opus 5.5 156/164, Sonnet 5.5 156/164, qwen4-35b-a3b 150/164)? Which 1 to 3 benchmarks should we add next so the gaps between Opus, Sonnet and the local model actually show?

## Bottom line (confidence: High)

The HumanEval+ tie is real for HumanEval+, but it says nothing about which model is the better developer. The test can't resolve a gap of that size:

- **Ceiling.** Only about 5 to 7 unsolved problems remain above the Claude models.
- **Noise.** Opus and Sonnet disagree on just 4 problems, a 2-to-2 split (McNemar p = 1.0).
- **Even Claude vs qwen isn't significant.** The 6-problem lead comes from a 10-to-4 split on discordant problems (problems where exactly one model passed), p = 0.18.

The field stopped using function-level benchmarks for frontier models. Labs now report agentic, multi-step evals such as Terminal-Bench, SWE-bench Pro and partner benchmarks.

What the owner has seen online is also partly right, in a way the run hid. Claude Code defaults both models to **Medium** effort (Anthropic launch page, verified 2026-12-12). At that setting, the launch charts show Opus far ahead on agentic coding, for example Terminal-Bench 4.0 Opus 57.6 vs Sonnet 28.8 (secondary transcription of Anthropic's chart). At the highest effort, Sonnet 5.5 catches up and the published gap is about 2 to 4 points either way.

So the honest answer to "is Opus the stronger developer?" is: clearly yes at default settings on multi-step work, and close to a tie at max effort. HumanEval+ can't show either.

**Recommendation:**
1. Fix the statistics in the current harness (cheap).
2. Add **Aider Polyglot**, the cheapest benchmark with a published 10-point Opus/Sonnet gap.
3. Add **Terminal-Bench 2.0 via Harbor** on buildhost, the current agentic standard.

Pin and record the effort level on every run.

## The case for (claims that survived)

1. **The tie is fair for what HumanEval+ measures.** The models agree on 160 of 164 problems. The 4 disagreements split 2-2: Opus alone fails 124 and 125, Sonnet alone fails 76 and 116 (`docs/results/2026-12-12-claude-baseline.md:14-17`). There is no hidden Opus advantage in this data.
2. **Opus 5.5 and Sonnet 5.5 really are close at high effort.** Anthropic's launch page (2026-09-28, primary) gives Sonnet 5.5 vs Opus 5.5 as follows:

   | Benchmark | Sonnet 5.5 | Opus 5.5 |
   |---|---|---|
   | Terminal-Bench 4.0 | 70.6 | 66.4 (Opus at Xhigh, its best) |
   | CursorBench 4.0 | 55.5 | 57.8 |
   | FrontierCode 1.1 | 52.1 (Xhigh), 46.2 (Max) | 54.4 |
   | OSWorld 2.1 | 80.1 | 81.8 |
   | GDPval-AA | 1844 | 1846 |

   Anthropic's Opus page treats Terminal-Bench differences of about 2.6 points as within one standard error.
3. **Sonnet tying Opus has precedent.**
   - SWE-bench Verified, Claude 4: Sonnet 4 72.7% vs Opus 4 72.5% (Anthropic, 2025-05-22, primary).
   - In Claude Code testing, users preferred Sonnet 4.6 to Opus 4.5 59% of the time (Anthropic, 2026-02-17, primary).
4. **HumanEval+ still has some value for weaker models.** Its tests are about 80 times larger than the original HumanEval's. That cut pass@k by 19 to 29% and changed model rankings (EvalPlus, arXiv 2305.01210, 2023, primary). Scoring is deterministic, offline and cheap. It still spreads out small models below the ceiling.
5. **The direction against qwen is plausibly right.** Claude beat qwen in both qwen configurations, and every agentic benchmark widens the same gap. Only the significance is missing, not the ranking.

## The case against (claims that survived)

1. **There is no statistical resolving power (dealbreaker).** These figures come from the repo's own result files.
   - Wilson 95% intervals: Claude 156/164 is 90.6 to 97.5%; qwen 150/164 is 86.2 to 94.9%. They overlap. The standard error is about 1.7 points, roughly 2.8 problems.
   - Paired exact McNemar tests:

     | Comparison | Discordant split | p |
     |---|---|---|
     | Opus vs Sonnet | 2 vs 2 | 1.0 |
     | Claude vs qwen, thinking off | 10 vs 4 | 0.18 |
     | Claude vs qwen, thinking on | 7 vs 1 | about 0.07 |

   - 142 of 164 problems (87%) were solved by every run, so they carry no ranking information.
2. **There is a hard ceiling (dealbreaker for Opus vs Sonnet).** EvalPlus fails the reference solution for HumanEval/32, so the maximum score is 163 (`claude-baseline.md:3`). Both Claude models miss 91, 99, 132, 141 and 151. That leaves at most about 7 problems of headroom, so the largest gap possible is about 4 points. That is below what 164 items can detect (see sample sizes below). Repeated sampling reduces per-problem noise but doesn't create more problems (Miller, arXiv 2411.00640, 2024-11, primary).
3. **The repo already contains a measurement of single-sample noise (serious).**
   - qwen scored 150 with thinking off and 150 with thinking on, yet 12 problems flipped: 6 newly passed, 6 newly failed (`docs/results/2026-12-12-qwen-thinking.md:17`).
   - That per-problem churn is about twice the whole Claude-vs-qwen gap.
   - This fits published findings: at default temperature, ChatGPT's test outcomes changed across repeat requests on 47.6% of HumanEval tasks (Ouyang et al., arXiv 2308.02828, TOSEM 2024, primary).
4. **The benchmark is contaminated and partly flawed (serious).**
   - HumanEval and MBPP solutions leaked into pretraining data, and models score higher on the leaked subset (Riddell et al., ACL 2024, primary).
   - EvalPlus found defects in about 11% of the original reference solutions (arXiv 2305.01210, primary).
   - The repo's plan already says the expanded tests improve checking, not contamination resistance (`docs/plans/benchmark-v1.md:66`).
5. **The run is confounded (serious).** These conditions differed between models (`claude-baseline.md:22-28`):

   | | Claude | qwen |
   |---|---|---|
   | Path | `claude -p` framing | Raw API |
   | Sampling | Provider default (temperature can't be set: Sonnet 5.5 returns a 400 error) | Temperature 0 |
   | Thinking | Adaptive thinking on | Off |
   | Output cap | None | 2,048 tokens |

   The effort level each Claude model got wasn't recorded. Per Anthropic's launch page (verified 2026-12-12), Claude Code defaults to **Medium**. The API defaults differ by model: Opus 5.5 `medium`, Sonnet 5.5 `high` (platform docs, verified 2026-12-12). Effort alone moves agentic scores by tens of points (see conflict 1).
6. **Function-level pass@1 doesn't predict agentic ability (serious, medium confidence).**
   - qwen trails Claude by 3.7 points on HumanEval+.
   - On Terminal-Bench, Qwen4-35B-A3B reports about 21 (TB 4.1, self-reported, secondary: marktechpost, 2026-12-04) against Claude's 66 to 71 (TB 4.0).
   - The versions differ, so this is directional only. Still, the gap is an order of magnitude larger.
7. **The labs have moved on.** No Claude launch table since 2025 reports HumanEval. Anthropic's Opus 5.5 launch says "benchmark margins have become a less reliable guide to real-world differences" (2026-09-22, primary).

## Genuine conflicts and how I weighed them

1. **"Opus and Sonnet are close" vs "Opus is clearly stronger."** Both are true, under different settings, and effort is what reconciles them.
   - Primary (launch page, 2026-09-28): Sonnet 5.5 at its best effort is within about 2 to 4 points of Opus. At Medium, Sonnet 5.5 merely "far exceeds Sonnet 5's best" (Sonnet 5 scored 10.3 on Terminal-Bench 4.0).
   - Secondary (apidog's transcription of the effort charts, 2026-09-29): Medium-effort scores were:

     | Benchmark | Opus | Sonnet |
     |---|---|---|
     | Terminal-Bench | 57.6 | 28.8 |
     | CursorBench | 52.5 | 39.2 |
     | FrontierCode | 54.6 | 36.5 |

   - I weight the primary qualitative statement plus the secondary numbers as **medium-high confidence**: Opus's lead is large at Medium and small at Max.
   - This also explains the owner's experience. Claude Code runs at Medium by default, which is where Opus is much stronger.
   - It also affects cost: matching Opus means running Sonnet at Max, which costs more per task than Opus at Medium (Terminal-Bench: $12.54 vs $2.94, secondary).
2. **SWE-bench Pro: Opus 89.9 vs Sonnet 81.3 for the 5.5 generation.** Both researchers found this only in blogs quoting the system cards, and neither could open the PDFs (over the size limit; my own fetch hit the same redirect to a large PDF). 89.9 is hard to square with frontier scores under 25% at Pro's launch (arXiv 2509.16941, 2025-09) and Opus 4.5's 45.9% on Scale's public board. It is likely a different split or scaffold. **Treated as unverified; it is not used in the verdict.**
3. **Is it worth adding benchmarks at all, given every replacement is flawed?** Both sides agree:
   - SWE-bench Verified is contaminated. OpenAI found flawed tests in 59.4% of the hard tasks it audited, and frontier models could reproduce gold patches (OpenAI, 2026-02-23, primary).
   - SWE-bench Pro has about 30% broken tasks (OpenAI, 2026-07-08, primary).
   - METR's horizon intervals are extremely wide.

   I still side with "add benchmarks", because the question is about *separation*. Aider Polyglot and Terminal-Bench have published, multi-point, effort-sensitive gaps; HumanEval+ has none.

## Where each side overreached

**Optimist:**
- "Close on coding" was true only at max effort; the optimist's own counter-evidence section conceded this.
- Its SWE-bench Pro and effort-table numbers lean on secondary transcriptions.
- "Our setup approximates a raw API call" is only partly true. Claude Code's Medium default differs from the API's `high` default for Sonnet.

**Pessimist:**
- "Opus vs Sonnet may never be separable at home" is too strong. At a pinned Medium effort, the transcribed Terminal-Bench gap (57.6 vs 28.8) would be visible even with 89 tasks.
- It is right that at max effort the gap (about 4 points, about 2 standard errors) is not reachable on a home budget.
- Its 30 to 100 task private-eval suggestion is honest about the ±10 to 18 point intervals. That makes it a sanity check, not a separator.

**Both:**
- Cost and wall-time figures for Aider and Terminal-Bench are estimates, not measurements. A 10-task smoke run should replace them.

## How the field measures coding ability now

| Benchmark | What it measures | Published Opus vs Sonnet gap (dated) | Home cost/difficulty | Contamination resistance |
|---|---|---|---|---|
| HumanEval / HumanEval+ | Single Python functions | Saturated. No lab reports it. Ours: 0 (2026-12-12). | Trivial | Poor |
| SWE-bench Verified (500) | Fixing real GitHub issues, agentic | Claude 4: Sonnet +0.2 (2025-05). Claude 4.5: Opus +3.7 to 4.3 (2025-11). Nothing for 5.5. | Heavy: x86, about 120 GB disk, per-repo images | Poor. OpenAI stopped reporting it (2026-02). |
| SWE-bench Pro (731 public plus held-out/commercial) | Harder multi-file repo tasks | Scale board (2026-09): Opus 4.5 45.9 vs Sonnet 4.5 43.6. 5.5 figures unverified. | Heavy | Better (copyleft and held-out splits), but about 30% of tasks broken (OpenAI, 2026-07) |
| Terminal-Bench 2.0 / 4.0 | Agent completing terminal tasks in Docker | TB4.0: Sonnet 5.5 70.6 vs Opus 5.5 66.4 at best effort (2026-09-28). At Medium about 29 vs 58 (secondary). Opus 5 51.8 vs Sonnet 5 10.3. | Medium: Harbor plus Docker on buildhost. 89 tasks in 2.0, leaderboard uses 5 trials. Local model needs much more than 32k context. | Medium (new, human-verified; arXiv 2601.11868, 2026-01) |
| Aider Polyglot (225 Exercism exercises, 6 languages) | Editing code from instructions across languages, 2 tries | Opus 4 72.0 vs Sonnet 4 61.3 with thinking; 70.7 vs 56.4 without (official board, last updated 2025-11-20). Opus 4.5 +10.6 over Sonnet 4.5 (Anthropic, 2025-11-24). | Low to medium: one Docker image, OpenAI-compatible local endpoint | Weak (public exercises). Ceiling risk: Opus 4.5 reported around 89% (secondary). |
| LiveCodeBench | Contest problems filtered by release date | No verified current Claude pair. Opus 4 Thinking 56.6 vs Sonnet 4 Thinking 55.9 (aggregator). | Low (same single-turn harness shape we already have) | Good in principle, but public release_v6 ends 2025-04, before current models' June 2026 cutoff |
| METR time horizon | Length (in human time) of task an agent finishes 50% of the time | Opus 4.5 about 4.8 to 5.3 h vs Sonnet 4.5 about 1.9 to 2.7 h (2026-01). Opus 5.5 39 h, 95% CI 12 to 1,253 h (2026-11-20). | Not runnable at home | Private suite |
| SWE-Lancer | 1,400+ Upwork tasks worth about $1M (arXiv 2502.12115, 2025) | No current Claude pair found | Heavy | Moderate |
| Codeforces Elo | Competitive programming | Not reported for Claude | n/a | n/a |
| Partner/private (CursorBench, FrontierCode) | Real agentic coding, vendor-run | About 2 to 3 points at best effort; 13 to 18 points at Medium (secondary for Medium) | Not runnable | Good (private) |

## Methodology best practice

- **pass@1 averaged over n samples, never single-sample pass@1, and never pass@k as a headline.** pass@k inflates scores. LiveCodeBench uses n = 10 at temperature 0.2. Anthropic's Claude 4.5 numbers average 5 to 10 trials.
- **Paired comparisons with error bars.** Report the per-problem paired difference, its standard error and confidence interval, and the discordant counts. Frontier models' per-question correlation is about 0.3 to 0.7, so paired tests are far more powerful than comparing two separate percentages. Clustered standard errors can be more than 3 times the naive ones (Miller / Anthropic, 2024-11, primary).
- **Pin and report the harness and the effort.**
  - Thinking budget moved Sonnet 4's Aider score by about 5 points.
  - Parallel test-time compute added about 7 points on SWE-bench for Claude 4.
  - Terminal-Bench scores for the same model vary by 7 to 11 points across scaffolds: Opus 4.5 scored 63.1 with Droid vs 51.9 with OpenHands (vals.ai), and Sonnet 5.5 scored 70.6 lab-reported vs 63.6 from Artificial Analysis.
  - Label every result "model + harness + effort", not "model".
- **How labs report.** Labs average several trials, state effort levels, give standard errors, and call differences within about 1 standard error "within noise". Anthropic said Opus 5's 51.8 vs 52.3 is within noise.

### Sample sizes needed (alpha 0.05, 80% power)

| Design | 3-point gap | 5-point gap | 10-point gap |
|---|---|---|---|
| Unpaired, pass rate near 50% | about 4,400 items per model | about 1,600 | about 390 |
| Paired, 10% of items discordant | about 870 | about 310 | about 70 |
| Paired, 20% discordant | about 1,740 | about 625 | about 150 |

What this means in practice:
- HumanEval+ (164 items, 7 items of headroom) can't detect any of these gaps.
- Aider Polyglot (225 items, paired, 2 to 3 runs per model) can detect a gap of about 8 to 10 points.
- Terminal-Bench 2.0 (89 tasks × 5 trials) can detect large effort-driven gaps (about 15 points and up) but not a 4-point max-effort gap.

## Recommendation for llm-codebench

**0. Fix the statistics on what exists (do first; cheap, no new benchmark).**
- Record the effort level per run. Pin it via the API `effort` parameter, or confirm what `claude -p` applies, and label the CLI path separately.
- Run k = 5 samples per problem.
- Report Wilson intervals, paired McNemar or bootstrap differences, and a table of discordant problems.
- Equalize qwen's output cap.
- Cost: about 5 × 20 min per Claude model on the subscription; about 80 min for qwen.
- Settles: whether Claude vs qwen is real (likely yes once n grows). It will not separate Opus from Sonnet. Accept that HumanEval+ is a smoke test.

**1. Aider Polyglot (top recommendation for a new benchmark).**
- Why: the cleanest published Opus/Sonnet gap (about 10 to 14 points across Claude 4 and 4.5). Cheap to run. Supports an OpenAI-compatible endpoint, so the GPU box's qwen plugs straight in. Tests editing across 6 languages.
- Where: Docker on buildhost runs the tests. The model is served from Anthropic or the GPU box.
- Cost (estimate): Opus 4 cost $65.75 at old pricing. At 5.5 prices ($4/$20 Opus, $2/$10 Sonnet), with about 30% tokenizer overhead, that is roughly **$18 to 30 per Opus run and $9 to 15 per Sonnet run**. qwen: about 3 to 6 h per run at the measured ~58 tok/s.
- Runs: 2 to 3 runs per model at a pinned effort (Medium and Max if budget allows).
- Risk: the frontier may sit near 90%, saturating it too. If both Claude models score above 88%, stop and lean on Terminal-Bench.

**2. Terminal-Bench 2.0 via Harbor on buildhost.**
- Why: the current agentic standard that labs report. It is effort-sensitive, and at Medium the transcribed gap is about 29 points.
- Plan: start with a 10-task smoke run to measure tokens and minutes per trial, then 89 × 1, then 89 × 3 to 5.
- Cost (estimate): about $0.3 to 2 per Opus trial, so roughly $30 to 180 per 89-task pass. Several hours of wall time per model.
- Blocker for qwen: the local server runs a 32k context with 1 slot (`qwen-thinking.md:24`). Raise the context or expect qwen near the floor. The paper reports about 15% for small models.
- One heavy job at a time on buildhost.

**Optional 3. A private, uncontaminated eval from the owner's repos.**
- Use bug-fix commits that come with tests: 30 to 100 tasks.
- It is a real-world sanity check with ±10 to 18 point intervals, not a separator.
- Defer until 1 and 2 are running.

**Skip for now:**
- SWE-bench Verified: contaminated and deprecated by OpenAI, and needs 120 GB of images.
- LiveCodeBench: its public problems predate current models' training cutoffs. Revisit if a post-June-2026 release appears.
- METR, SWE-Lancer, Codeforces: not practical or not comparable at home.

**Testable prediction:** at pinned Medium effort, Terminal-Bench 2.0 should show Opus clearly ahead of Sonnet, and both far ahead of qwen. At Max effort, Opus and Sonnet should be statistically indistinguishable at home sample sizes. If Medium also shows a tie, the secondary effort-chart numbers were wrong.

## Open questions and what would resolve them

1. **What effort did `claude -p` actually use in our run?** The launch page says Claude Code defaults to Medium. Confirm from the CLI's settings or by measuring the run's thinking tokens.
2. **SWE-bench Pro 5.5 figures (89.9 / 81.3).** Read the system-card PDFs locally (they are too large for web fetch) to get the split and scaffold.
3. **Do Opus and Sonnet 5.5 saturate Aider Polyglot?** Settle it with one Aider run per model at Medium.
4. **Real token cost per Terminal-Bench trial.** Settle it with the 10-task smoke run.
5. **Are HumanEval+ problems 91, 99, 132, 141 and 151 ambiguous specifications?** Settle it with a manual read. If they are, the real headroom is about 2 problems.

## Sources

Primary:
- Anthropic, Introducing Claude Sonnet 5.5, https://www.anthropic.com/claude-sonnet-5-5 (2026-09-28; fetched and checked 2026-12-12, including "Claude Code defaults to Medium")
- Anthropic, Claude Opus 5.5 launch, https://www.anthropic.com/claude-opus-5-5 and https://www.anthropic.com/claude/opus (2026-09-22)
- Claude platform docs, Sonnet 5.5 overview (default effort Opus `medium`, Sonnet `high`; temperature returns 400), https://platform.claude.com/docs/en/models/sonnet-5-5/overview (checked 2026-12-12)
- Claude pricing, https://platform.claude.com/docs/en/about-claude/pricing (current)
- Anthropic, Claude 4, https://www.anthropic.com/news/claude-4 (2025-05-22)
- Anthropic, Claude Sonnet 4.5, https://www.anthropic.com/news/claude-sonnet-4-5 (2025-09-29)
- Anthropic, Claude Opus 4.5, https://www.anthropic.com/news/claude-opus-4-5 (2025-11-24)
- Anthropic, Claude Sonnet 4.6, https://www.anthropic.com/news/claude-sonnet-4-6 (2026-02-17)
- Anthropic, A statistical approach to model evals, https://www.anthropic.com/research/statistical-approach-to-model-evals (2024-11-19); Miller, Adding Error Bars to Evals, https://arxiv.org/abs/2411.00640 (2024-11)
- OpenAI, Why we no longer evaluate SWE-bench Verified, https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/ (2026-02-23)
- OpenAI, Separating signal from noise in coding evaluations, https://openai.com/index/separating-signal-from-noise-coding-evaluations/ (2026-07-08)
- EvalPlus, arXiv 2305.01210 (v3 2023-10-30); leaderboard data https://evalplus.github.io/results.json (not updated since late 2024)
- Riddell et al., Quantifying contamination in code benchmarks, ACL 2024, https://aclanthology.org/2024.acl-long.761
- Ouyang et al., non-determinism of ChatGPT in code generation, https://arxiv.org/abs/2308.02828 (TOSEM 2024)
- LiveCodeBench, https://arxiv.org/abs/2403.07974 (2024); repo https://github.com/LiveCodeBench/LiveCodeBench
- SWE-bench Pro, https://arxiv.org/abs/2509.16941 (2025-09); Scale public board https://scale.com/leaderboard/swe_bench_pro_public (snapshot 2026-09-14)
- Terminal-Bench 2.0, https://arxiv.org/abs/2601.11868 (2026-01); Harbor https://github.com/harbor-framework/harbor; leaderboard https://huggingface.co/datasets/harborframework/terminal-bench-2-leaderboard
- Aider leaderboard, https://aider.chat/docs/leaderboards/ (last updated 2025-11-20)
- SWE-bench repo (hardware needs), https://github.com/SWE-bench/SWE-bench
- SWE-Lancer, https://arxiv.org/abs/2502.12115 (2025)
- METR, Time Horizon 1.1, https://metr.org/blog/2026-01-29-time-horizon-1-1 (2026-01-29); Q4 2026 update https://metr.org/blog/2026-11-20-q4-2026-capability-update/ (2026-11-20)
- System cards (not readable via fetch, too large): Sonnet 5.5 https://assets.claude.com/870c8f525702625d2c62fc6dd04c857e3250bec1.pdf, Opus 5.5 https://assets.claude.com/fc1b44717c85dc068bc6ba5024219938094694bd.pdf

Secondary (used only where flagged):
- apidog, Sonnet 5.5 vs Opus 5.5 effort tables, https://apidog.com/blog/claude-sonnet-5-5-vs-opus-5-5/ (2026-09-29)
- vals.ai Terminal-Bench 2, https://vals.ai/benchmarks/terminal-bench-2 (snapshot 2026-06-04)
- benchlm, https://benchlm.ai/compare/claude-opus-4-5-vs-claude-sonnet-4-5
- Epoch benchmarking hub, https://epoch.ai/data/benchmarking
- marktechpost, Qwen4-35B-A3B, https://www.marktechpost.com/2026/12/04/alibaba-qwen4-35b-a3b-open-weight-moe-1m-context/ (2026-12-04)

Repo references:
- `docs/results/2026-12-12-claude-baseline.md:3` (HumanEval/32 reference fails), `:14-17` (failure lists), `:22-28` (configuration confounds)
- `docs/results/2026-12-12-qwen-thinking.md:17` (12 flips at equal score), `:24` (32k context, 1 slot)
- `docs/plans/benchmark-v1.md:22` (Aider deferred), `:66` (contamination caveat), `:68` (LiveCodeBench licensing)
