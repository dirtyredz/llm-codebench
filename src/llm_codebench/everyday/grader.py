"""Summary rubric grader: Sonnet via `claude -p` on the subscription, one call per response.

The grader sees the source, the frozen reference and the candidate text, never which model wrote
it. The rubric file and the prompt template are hashed into `identity()`, which the run manifest
records so verdicts from different rubrics are never mixed.
"""

import hashlib
from pathlib import Path

from llm_codebench.claude_cli import ClaudeCli
from llm_codebench.everyday.scoring import FormatError, parse_json_object

RUBRIC = Path(__file__).with_name("summary_rubric.txt")
MODEL = "claude-sonnet-5-5"
EFFORT = "low"
DEADLINE_S = 180.0
SYSTEM_PROMPT = "You are a strict, fair grader. Follow the rubric exactly and reply with JSON only."
TEMPLATE = (
    "{rubric}\n"
    "SOURCE TEXT:\n<<<\n{source}\n>>>\n\n"
    "REFERENCE (frozen answer key):\nMandatory facts:\n{facts}\n"
    "Required action: {action}\nDeadline: {deadline}\n\n"
    "SUMMARY TO GRADE:\n<<<\n{candidate}\n>>>\n"
)


def build_grader_prompt(fixture: dict, candidate: str, rubric: str) -> str:
    ref = fixture["reference"]
    context = f"Context: {fixture['context']}\n\n" if fixture.get("context") else ""
    return TEMPLATE.format(
        rubric=rubric,
        source=context + fixture["input"],
        facts="\n".join(f"{i}. {f}" for i, f in enumerate(ref["facts"], 1)),
        action=ref["action"] or "null",
        deadline=ref["deadline"] or "null",
        candidate=candidate,
    )


def parse_judgement(text: str, n_facts: int) -> dict:
    obj = parse_json_object(text)
    facts, invented = obj.get("facts"), obj.get("invented")
    if not (isinstance(facts, list) and len(facts) == n_facts and isinstance(invented, list)):
        raise FormatError("grader reply does not match the rubric's JSON shape")
    if not all(isinstance(x, bool) for x in [*facts, obj.get("action_ok"), obj.get("deadline_ok")]):
        raise FormatError("grader reply has non-boolean judgements")
    return {
        "facts": facts,
        "action_ok": obj["action_ok"],
        "deadline_ok": obj["deadline_ok"],
        "invented": [str(c) for c in invented],
        "reason": str(obj.get("reason", "")),
    }


class SummaryGrader:
    """`backend` is anything with `call(prompt) -> Completion`; default is the subscription CLI."""

    def __init__(self, backend=None):
        self.rubric = RUBRIC.read_text(encoding="utf-8")
        self.backend = backend or ClaudeCli(MODEL, EFFORT, DEADLINE_S, system_prompt=SYSTEM_PROMPT)

    def identity(self) -> dict:
        h = hashlib.sha256()
        for part in (self.rubric, TEMPLATE, SYSTEM_PROMPT, MODEL, EFFORT):
            h.update(part.encode() + b"\0")
        return {
            "model": MODEL,
            "effort": EFFORT,
            "billing": "subscription (claude -p)",
            "rubric_sha256": hashlib.sha256(self.rubric.encode()).hexdigest(),
            "grader_sha256": h.hexdigest(),
        }

    def judge(self, fixture: dict, candidate: str) -> dict:
        """Judgement dict plus the grader's raw reply and served model; FormatError if malformed."""
        c = self.backend.call(build_grader_prompt(fixture, candidate, self.rubric))
        out = parse_judgement(c.text, len(fixture["reference"]["facts"]))
        out["facts_expected"] = fixture["reference"]["facts"]
        out["served_model"] = c.served_model
        return out
