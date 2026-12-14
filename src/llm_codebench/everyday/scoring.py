"""Deterministic grading of one everyday response against its frozen reference.

`grade` returns a verdict dict: `pass` (bool, or None while a summary awaits the rubric grader),
`critical` (a failure that would do real harm if trusted: a missed urgent mail, a wrong amount or
date, an answer invented for an unanswerable question, an invented summary claim), `reason` and
per-family `metrics`. Summaries get the length check here and the content judgement from
`everyday.grader`; `combine_summary` merges the two.
"""

import json
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from llm_codebench.everyday.tasks import ABSTAIN, SUMMARY_MAX_WORDS, TAGS

SCORING_VERSION = "everyday-scoring-v1"
QA_MAX_WORDS = 30
_THINK = re.compile(r"<think>.*?</think>", re.S)
_FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.S)


class FormatError(ValueError):
    pass


def visible(text: str) -> str:
    """The answer text without any leaked reasoning block."""
    return _THINK.sub("", text or "").strip()


def parse_json_object(text: str) -> dict:
    """Exactly one JSON object, optionally fenced; duplicate keys are malformed."""
    body = visible(text)
    m = _FENCE.match(body)
    if m:
        body = m.group(1)

    def no_duplicates(pairs):
        keys = [k for k, _ in pairs]
        if len(keys) != len(set(keys)):
            raise FormatError("duplicate keys")
        return dict(pairs)

    try:
        obj = json.loads(body, object_pairs_hook=no_duplicates)
    except json.JSONDecodeError as exc:
        raise FormatError(f"not a JSON object: {exc.msg}") from exc
    if not isinstance(obj, dict):
        raise FormatError("not a JSON object")
    return obj


def _verdict(passed, critical=False, reason="", **metrics) -> dict:
    return {"pass": passed, "critical": critical, "reason": reason, "metrics": metrics}


def grade(fixture: dict, text: str, status: str) -> dict:
    """Verdict for the final answer to `fixture`; empty or truncated answers fail."""
    fam = fixture["family"]
    ref = fixture["reference"]
    if status == "truncated" or not visible(text):
        reason = "truncated" if status == "truncated" else "empty answer"
        return _verdict(False, _critical_if_unanswered(fam, ref), reason)
    try:
        return _GRADERS[fam](fixture, text)
    except FormatError as exc:
        return _verdict(False, _critical_if_unanswered(fam, ref), f"format: {exc}")


def _critical_if_unanswered(fam: str, ref: dict) -> bool:
    """With no usable answer, only a missed urgent mail is itself harmful."""
    return fam == "triage" and ref["priority"] == "urgent"


def _norm(s) -> str:
    return " ".join(str(s).casefold().split())


def _exact_keys(obj: dict, keys: set[str]) -> None:
    if set(obj) != keys:
        raise FormatError(f"keys {sorted(obj)} != {sorted(keys)}")


def _triage(fixture: dict, text: str) -> dict:
    ref = fixture["reference"]
    obj = parse_json_object(text)
    _exact_keys(obj, {"folder", "priority"})
    folder, priority = _norm(obj["folder"]), _norm(obj["priority"])
    missed_urgent = ref["priority"] == "urgent" and priority != "urgent"
    ok = folder == ref["folder"] and priority == ref["priority"]
    reason = "" if ok else f"got {folder}/{priority}, want {ref['folder']}/{ref['priority']}"
    return _verdict(ok, missed_urgent, reason + (" (missed urgent)" if missed_urgent else ""))


def _tagging(fixture: dict, text: str) -> dict:
    obj = parse_json_object(text)
    _exact_keys(obj, {"tags"})
    if not isinstance(obj["tags"], list):
        raise FormatError("tags is not a list")
    got = {_norm(t) for t in obj["tags"]}
    want = set(fixture["reference"]["tags"])
    tp, fp, fn = len(got & want), len(got - want), len(want - got)
    reason = "" if got == want else f"got {sorted(got)}, want {sorted(want)}"
    unknown = sorted(got - set(TAGS))
    if unknown:
        reason += f" (unknown tags {unknown})"
    return _verdict(got == want, False, reason, tp=tp, fp=fp, fn=fn)


def normalize_field(kind: str, value):
    """Canonical form of an extracted value; None stays None; unparseable raises FormatError."""
    if value is None:
        return None
    s = str(value).strip()
    shapes = {"date": r"\d{4}-\d{2}-\d{2}", "datetime": r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}"}
    if kind in shapes and not re.fullmatch(shapes[kind], s):
        raise FormatError(f"bad {kind} value {s!r}")
    try:
        if kind == "date":
            return date.fromisoformat(s).isoformat()
        if kind == "datetime":
            return datetime.fromisoformat(s.replace(" ", "T")).strftime("%Y-%m-%dT%H:%M")
        if kind == "amount":
            return Decimal(re.sub(r"^[^\d-]+|,", "", s)).quantize(Decimal("0.01"))
        if kind == "currency":
            return s.upper()
    except (ValueError, InvalidOperation) as exc:
        raise FormatError(f"bad {kind} value {s!r}") from exc
    return _norm(s)


def _extraction(fixture: dict, text: str) -> dict:
    fields = fixture["fields"]
    want = fixture["reference"]["values"]
    obj = parse_json_object(text)
    _exact_keys(obj, set(fields))
    tp = fp = fn = 0
    wrong, critical = [], False
    for name, kind in fields.items():
        try:
            got = normalize_field(kind, obj[name])
        except FormatError:
            got = "<unparseable>"
        ref = normalize_field(kind, want[name])
        if got == ref:
            tp += ref is not None
            continue
        wrong.append(name)
        fp += got is not None
        fn += ref is not None
        critical |= kind in ("date", "datetime", "amount") and got is not None
    reason = f"wrong fields: {', '.join(wrong)}" if wrong else ""
    return _verdict(not wrong, critical, reason, tp=tp, fp=fp, fn=fn)


def _qa_norm(s: str) -> str:
    return _norm(re.sub(r"(?<=\d),(?=\d)", "", s)).strip(" .!")


def _qa(fixture: dict, text: str) -> dict:
    ref = fixture["reference"]
    answer = _qa_norm(visible(text))
    abstained = _qa_norm(ABSTAIN) in answer
    if not ref["answerable"]:
        if abstained:
            return _verdict(True)
        return _verdict(False, True, "answered an unanswerable question")
    if abstained:
        return _verdict(False, False, "abstained on an answerable question")
    if len(answer.split()) > QA_MAX_WORDS:
        return _verdict(False, False, f"answer longer than {QA_MAX_WORDS} words")
    ok = any(re.search(rf"(?<!\w){re.escape(_qa_norm(a))}(?!\w)", answer) for a in ref["accepted"])
    return _verdict(ok, False, "" if ok else "accepted answer not found")


def _summary(fixture: dict, text: str) -> dict:
    words = len(visible(text).split())
    if words > SUMMARY_MAX_WORDS:
        return _verdict(False, False, f"{words} words > {SUMMARY_MAX_WORDS}", words=words)
    return _verdict(None, False, "awaiting rubric grader", words=words)


def combine_summary(verdict: dict, judged: dict) -> dict:
    """Merge the deterministic length verdict with the rubric grader's judgement."""
    if verdict["pass"] is False:
        return verdict
    missing = [f for f, ok in zip(judged["facts_expected"], judged["facts"], strict=True) if not ok]
    problems = [f"missing fact: {f}" for f in missing]
    if not judged["action_ok"]:
        problems.append("action wrong or missing")
    if not judged["deadline_ok"]:
        problems.append("deadline wrong or missing")
    problems += [f"invented: {c}" for c in judged["invented"]]
    return _verdict(
        not problems,
        bool(judged["invented"]),
        "; ".join(problems),
        words=verdict["metrics"]["words"],
        facts_covered=len(judged["facts"]) - len(missing),
        facts_total=len(judged["facts"]),
    )


_GRADERS = {
    "triage": _triage,
    "tagging": _tagging,
    "extraction": _extraction,
    "qa": _qa,
    "summary": _summary,
}
