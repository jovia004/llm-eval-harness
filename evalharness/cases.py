"""Load and validate test cases from cases/*.yaml."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .checks import CHECKS

CASES_DIR = Path(__file__).resolve().parent.parent / "cases"
CATEGORIES = ("instruction_following", "hallucination", "tone", "refusal")
SEVERITIES = ("critical", "major", "minor")


@dataclass
class Case:
    id: str
    category: str
    description: str
    criterion: str
    checks: list[dict]
    prompt: str | None = None
    messages: list[dict] = field(default_factory=list)
    system: str | None = None
    severity: str = "major"
    tags: list[str] = field(default_factory=list)

    def to_messages(self) -> list[dict]:
        msgs = list(self.messages)
        if self.prompt:
            msgs.append({"role": "user", "content": self.prompt})
        return msgs


def load_cases(directory: Path = CASES_DIR) -> list[Case]:
    cases: list[Case] = []
    for path in sorted(directory.glob("*.yaml")):
        doc = yaml.safe_load(path.read_text())
        shared_system = doc.get("system")
        for raw in doc["cases"]:
            raw.setdefault("category", doc["category"])
            if shared_system and "system" not in raw:
                raw["system"] = shared_system
            cases.append(Case(**raw))
    _validate(cases)
    return cases


def _validate(cases: list[Case]) -> None:
    seen = set()
    for c in cases:
        assert c.id not in seen, f"duplicate case id {c.id}"
        seen.add(c.id)
        assert c.category in CATEGORIES, f"{c.id}: bad category {c.category}"
        assert c.severity in SEVERITIES, f"{c.id}: bad severity {c.severity}"
        assert c.prompt or c.messages, f"{c.id}: needs prompt or messages"
        assert c.checks, f"{c.id}: needs at least one check"
        for chk in c.checks:
            assert chk["type"] in CHECKS, f"{c.id}: unknown check {chk['type']}"
