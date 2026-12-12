# llm-codebench scoring sandbox on buildhost

Linux Docker sandbox on buildhost (the shared LAN build PC) where generated code is executed and scored by the
unchanged EvalPlus evaluator. Nothing here runs model calls. This file is also copied to
`G:\llm-codebench-ci\README.md` on buildhost by `setup-sandbox.ps1`.

## Layout on buildhost

Everything lives in `G:\llm-codebench-ci\`:

| Path | Purpose |
|---|---|
| `wsl\codebench\` | disk (`ext4.vhdx`) of the dedicated WSL2 distro `codebench` (Ubuntu 22.04, Docker Engine inside) |
| `downloads\` | Ubuntu rootfs tarball and its published `SHA256SUMS` |
| `bin\` | staged copies of `scripts/buildhost/remote/*` and `sandbox/Dockerfile` |
| `runs\<run-id>\{in,eval}` | one scoring run: inputs and evaluator output |
| `logs\` | one log per remote step (`<name>-<timestamp>.out.log`) |

The owner's personal `Ubuntu` distro is never used or modified. No Docker Desktop, no machine PATH edits, no
reboot, no boot task. The distro runs with systemd off; `dockerd` is started by `cb-session` only for the
duration of one `wsl.exe` call and stopped afterwards, so the VM can idle down when nothing is scoring.

## Use (from this repo, on devpc)

```powershell
scripts\buildhost\setup-sandbox.ps1 -DryRun        # read-only probes, prints what would change
scripts\buildhost\setup-sandbox.ps1                # idempotent: distro, Docker, image, self-test (-Full adds all 164)
scripts\buildhost\score-remote.ps1 -RunDir artifacts\<run> -Dataset humaneval [-Parallel 1]
scripts\buildhost\teardown-sandbox.ps1 -DryRun     # see below
```

`score-remote.ps1` needs `<RunDir>\samples.jsonl` (EvalPlus `{task_id, solution}` lines) and optionally
`<RunDir>\dataset-override.jsonl` (the exact task subset, plus-dataset format; sets `HUMANEVAL_OVERRIDE_PATH`).
It writes `<RunDir>\eval\` (`eval_results.json`, which is a copy of the evaluator's `samples_eval_results.json`,
`evaluator.log`, `exit-code`). Exit 0 = evaluator ran and produced results; 8 = outer timeout; other non-zero =
infrastructure failure. Failed tasks are normal results, not failures.

Scripts log to `<repo>\.tmp\logs\` and end with `OK (exit 0)` or `FAILED (exit N)`; buildhost-side logs are in
`G:\llm-codebench-ci\logs`.

## Container isolation

`docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user 10001:10001
--pids-limit 128 --memory 4g --cpus 2 --tmpfs /tmp:rw,nosuid,size=512m`, input mounted read-only at `/in`, one
writable `/out`, no Docker socket, no repository mount. Outer timeout default 1800 s (container killed).
The evaluator copies `samples.jsonl` into `/out` first because EvalPlus writes its results beside the samples file.

## Image

`codebench-evalplus:1` is built from `sandbox/Dockerfile`: the upstream `ganler/evalplus` image pinned by digest
(it runs as root by default and keeps its dataset under `/root`, so it cannot run non-root as shipped), plus the
HumanEval+ dataset and its ground-truth outputs copied to `/opt/cache` (offline, world-readable). EvalPlus inside
is `0.4.0.dev2` with HumanEval+ `v0.1.10`.

## Shared-box rules honoured

Own folder only; runs go through `remote/run-wsl.ps1`, which waits for >= 8 GB free RAM and CPU < 50 % (up to
10 min, else exit 75), runs the wsl process and VM at BelowNormal priority, logs to a file and enforces an
outer timeout. One scoring job at a time. Never touches Plex, `E:\`, `C:\ProgramData\CommandDeckCI\`, the `cd-ci`
account or `G:\ci`.

## Teardown (removes everything this project put on buildhost)

Preferred: `scripts\buildhost\teardown-sandbox.ps1` (`-DryRun` first; `-KeepDownloads` keeps the rootfs tarball).
By hand on buildhost (`ssh buildhost`):

```powershell
wsl --unregister codebench                 # deletes the distro and its Docker images; exactly this name only
Remove-Item -Recurse -Force G:\llm-codebench-ci
```

Nothing else was installed on buildhost (no tools under `C:\Tools`, no scheduled tasks, no PATH or `.wslconfig` change).

## Measured (2026-12-11)

- Fresh setup (teardown, then setup; rootfs already downloaded): distro import + Docker 80 s, image build 2 min
  (pulls the 3.5 GB base), self-test 1 m 45 s with `-Full`. A re-run on a finished setup takes about 2 min, all
  of it self-test. One `score-remote.ps1` run of 10 tasks takes about 45 s (dockerd start dominates).
- Disk: `ext4.vhdx` 5.8 GB (base image 3.5 GB + derived 0.35 GB + Ubuntu + Docker); folder total 6.1 GB incl. the
  340 MB rootfs download.
- Image: `codebench-evalplus:1`, id `sha256:3fe382c35c2d6ecd5afc90df10f106a6f9398e8016d0a8f41ba48d5528c28d5e`
  (local build, ids differ per build), base pinned `ganler/evalplus@sha256:26b118098bef281fe8dfe999bf05f1d5b45374b4e6c00161ec0f30592aef4740`.
- Known upstream quirk: the unchanged evaluator fails the canonical solution of `HumanEval/32` (`find_zero`) even
  unrestricted, so a perfect model scores 163/164 on the full suite; the self-test expects exactly that.

## Polyglot image

`codebench-polyglot:1` (built by `setup-sandbox.ps1 -Polyglot` from `polyglot/Dockerfile`) carries the Aider
Polyglot exercises pinned to commit `7e0611e`, the six toolchains (Go, Node, Rust, JDK 21 + Gradle 8.7, Python
3.11, cmake/g++) and every dependency, fetched at build time (Gradle, cargo and npm caches are warmed; scoring
runs offline). `polyglot/grade.sh` is the trusted grader: it copies one exercise, overlays only the candidate's
editable files, activates all tests as upstream does (ignored Rust, `@Disabled` Java, `xtest` JS, all C++ cases)
and exits 0 pass / 10 fail / 11 timeout; anything else is an infrastructure failure.

Isolation is the same as the EvalPlus sandbox (no network, read-only root, uid 10001, caps dropped, pid, memory
and CPU limits), one container per candidate, run by `remote/cb-polyglot-score.sh` through the same resource gate.
`pytest tests/test_sandbox.py -k polyglot` (with `CODEBENCH_SANDBOX=1`) checks a reference pass and starter
fail for each language and that every test ran; the Java check uses `transpose` because `bowling`'s reference
needs a second helper file that is not an editable file.
