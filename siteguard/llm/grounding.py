"""Checks that model output stays inside the facts it was given. Any failure means the template answer is shown."""
import re

from pydantic import BaseModel, Field

_NUMBER = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)?(?![\w])")
_IDENTIFIER = re.compile(r"\b(?:INC-S\d-\d{2}|DEC-\d{4}|ACT-\d{4}|[A-Z]{3,6}-(?:GEE|BAL|BEN)-\d{3}|SITE-[A-Z]+-\d{2})\b")
_THEFT = re.compile(r"\b(stolen|steal|stole|theft|thief|thieves|robbed|criminal)\b", re.I)
_ALLOWED_THEFT = re.compile(r"(not|never|no)\b[^.]{0,80}\b(theft|stolen|wrongdoing)", re.I)
_ACTION_CLAIMS = re.compile(r"\b(I|we|Resilio)\s+(have\s+|has\s+)?(approved|dispatched|escalated|contacted|notified the police|"
                            r"disabled|immobili[sz]ed|shut down|sent an? (email|sms))\b", re.I)
_SMALL_NUMBERS = {str(n) for n in range(0, 11)}


class GroundingCheck(BaseModel):
    passed: bool
    problems: list[str] = Field(default_factory=list)
    checked_figures: int = 0


def _normalise(number: str) -> str:
    return number.replace(",", "")


def verify(output: str, facts: str) -> GroundingCheck:
    problems: list[str] = []
    fact_numbers = {_normalise(n) for n in _NUMBER.findall(facts)}
    out_numbers = [_normalise(n) for n in _NUMBER.findall(output)]
    unknown = sorted({n for n in out_numbers if n not in fact_numbers and n not in _SMALL_NUMBERS})
    if unknown:
        problems.append(f"Figures not in the sources: {', '.join(unknown[:5])}")
    unknown_ids = sorted(set(_IDENTIFIER.findall(output)) - set(_IDENTIFIER.findall(facts)))
    if unknown_ids:
        problems.append(f"Identifiers not in the sources: {', '.join(unknown_ids[:5])}")
    for sentence in re.split(r"(?<=[.!?])\s+", output):
        if _THEFT.search(sentence) and not _ALLOWED_THEFT.search(sentence):
            problems.append("States or implies theft")
            break
    if _ACTION_CLAIMS.search(output):
        problems.append("Claims an action was taken")
    return GroundingCheck(passed=not problems, problems=problems, checked_figures=len(out_numbers))
