import html
import math
from datetime import datetime
from enum import Enum
from typing import Any, Optional

from siteguard.enums import Severity


def label(value: Any) -> str:
    if value is None:
        return "None"
    text = value.value if isinstance(value, Enum) else str(value)
    return text.replace("_", " ").title() if text.isupper() or "_" in text else text


def fmt_time(value: Optional[datetime]) -> str:
    return value.strftime("%H:%M:%S UTC") if value else "n/a"


def fmt_datetime(value: Optional[datetime]) -> str:
    return value.strftime("%Y-%m-%d %H:%M:%S UTC") if value else "n/a"


def safe_number(value: Optional[float], digits: int = 0, suffix: str = "", empty: str = "n/a") -> str:
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return empty
    return f"{value:,.{digits}f}{suffix}"


def money(value: Optional[float]) -> str:
    if value is None or not math.isfinite(value):
        return "AUD n/a"
    return f"AUD {value:,.0f}"


def esc(text: Any) -> str:
    return html.escape("" if text is None else str(text))


def badge(text: str, kind: str = "teal") -> str:
    return f'<span class="rs-badge rs-b-{kind}">{esc(text)}</span>'


def severity_kind(severity: Severity) -> str:
    return {Severity.HIGH: "red", Severity.MEDIUM: "amber", Severity.LOW: "teal", Severity.INFO: "blue"}[severity]


def bullets(items: list[str], empty: str = "None") -> str:
    if not items:
        return f"<ul><li>{esc(empty)}</li></ul>"
    return "<ul>" + "".join(f"<li>{esc(i)}</li>" for i in items) + "</ul>"
