"""The bridge overhead budget leg (AD-24, validation-harness-design §3.3): budget, samples, leg (e).

Stdlib only, so the in-FreeCAD measurement and the external runner read ``budget.yaml`` through
one parser. The leg is pure over ``budget.yaml`` and the run's stored ``overhead/samples.json``.

The budgeted cost of one mutation is the sum of the four ``BUDGET_PHASES``; the leg compares the
median of that per-mutation sum with ``budget_ms``. ``recompute`` is reported beside it and never
counted. The leg only reports while ``budget_ms`` is null, or while the samples come from another
host or fixture hash than the budget's: a budget holds only for its own basis (§3.3). With a fixed
budget, samples of another op, or samples whose host, op or fixture hash is missing or not a
non-empty string, fail the leg: the design lets only a measured other basis report.
"""

from __future__ import annotations

import json
import math
import statistics
from dataclasses import dataclass
from pathlib import Path

BENCHMARKS_ROOT = Path(__file__).resolve().parents[1]
BUDGET_PATH = BENCHMARKS_ROOT / "overhead" / "budget.yaml"
SAMPLES_RELPATH = Path("overhead") / "samples.json"
SAMPLES_SCHEMA = "fcb.overhead-samples/1"

BUDGET_PHASES = ("gate_fingerprint", "snapshot", "fingerprint_after", "post_verify")
RECOMPUTE_PHASE = "recompute"
RECORDED_PHASES = BUDGET_PHASES + (RECOMPUTE_PHASE,)

_PHASE_LABELS = {
    "gate_fingerprint": "gate fingerprint",
    "snapshot": "snapshot",
    "fingerprint_after": "fingerprint after",
    "post_verify": "post-verify",
}
_BASIS_FIELDS = ("host", "fixture_sha256", "op")
_REPORT_ONLY_BASIS_FIELDS = ("host", "fixture_sha256")


class BudgetError(Exception):
    """``budget.yaml`` is missing, unreadable or malformed."""


@dataclass(frozen=True)
class Budget:
    """The inputs of the leg that are fixed together (``benchmarks/overhead/budget.yaml``)."""

    budget_ms: float | None
    fixture: str
    fixture_sha256: str
    host: str
    op: str
    n: int


@dataclass(frozen=True)
class LegOutcome:
    """The banner lines of one evaluation, and the leg-e failure or ``None`` when it passes."""

    banner: tuple[str, ...]
    failure: str | None


def _scalar(text: str) -> object:
    if text in ("null", "~", ""):
        return None
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        return text[1:-1]
    for kind in (int, float):
        try:
            return kind(text)
        except ValueError:
            pass
    return text


def parse_budget(text: str) -> Budget:
    """Parse the flat ``key: value`` budget file; raise ``BudgetError`` on any malformed field."""
    values: dict[str, object] = {}
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        key, separator, value = line.partition(":")
        if not separator or raw[0] in " \t":
            raise BudgetError(f"budget.yaml: not a flat 'key: value' line: {raw!r}")
        key = key.strip()
        if key not in Budget.__dataclass_fields__:
            raise BudgetError(f"budget.yaml: unknown key {key!r}")
        if key in values:
            raise BudgetError(f"budget.yaml: repeated key {key!r}")
        values[key] = _scalar(value.strip())
    missing = [key for key in Budget.__dataclass_fields__ if key not in values]
    if missing:
        raise BudgetError(f"budget.yaml: missing {', '.join(missing)}")
    budget_ms = values["budget_ms"]
    if budget_ms is not None and (
        isinstance(budget_ms, bool)
        or not isinstance(budget_ms, (int, float))
        or not math.isfinite(budget_ms)
        or budget_ms <= 0
    ):
        raise BudgetError(
            f"budget.yaml: budget_ms must be null or a positive number: {budget_ms!r}"
        )
    n = values["n"]
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise BudgetError(f"budget.yaml: n must be a positive integer: {n!r}")
    texts = {key: values[key] for key in ("fixture", "fixture_sha256", "host", "op")}
    for key, value in texts.items():
        if not isinstance(value, str) or not value:
            raise BudgetError(f"budget.yaml: {key} must be a non-empty string: {value!r}")
    return Budget(budget_ms=budget_ms, n=n, **texts)


def load_budget(path: Path = BUDGET_PATH) -> Budget:
    """Read and parse ``budget.yaml``; raise ``BudgetError`` when it cannot be read or parsed."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise BudgetError(f"unreadable {path} ({exc.__class__.__name__})") from exc
    return parse_budget(text)


def _is_duration(value: object) -> bool:
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and math.isfinite(value)
        and value >= 0
    )


def _read_samples(path: Path) -> tuple[dict | None, str | None]:
    """The stored samples document, or ``None`` and why it cannot be used."""
    if not path.is_file():
        return None, f"no samples at {path}"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return None, f"unreadable samples at {path} ({exc.__class__.__name__})"
    if not isinstance(data, dict) or data.get("schema") != SAMPLES_SCHEMA:
        return None, f"samples at {path} are not {SAMPLES_SCHEMA}"
    samples = data.get("samples")
    if not isinstance(samples, list) or not samples:
        return None, f"samples at {path} hold no sample"
    for index, sample in enumerate(samples):
        if not isinstance(sample, dict) or not all(
            _is_duration(sample.get(phase)) for phase in RECORDED_PHASES
        ):
            return None, f"sample {index} at {path} lacks a duration for every phase"
    for key in _BASIS_FIELDS:
        value = data.get(key)
        if not isinstance(value, str) or not value:
            return None, f"samples at {path} carry no {key}"
    return data, None


def _ms(value: float) -> str:
    return f"{value:.1f} ms"


def _basis_mismatch(budget: Budget, data: dict) -> list[str]:
    return [
        f"{key} {data[key]!r} != {getattr(budget, key)!r}"
        for key in _REPORT_ONLY_BASIS_FIELDS
        if data[key] != getattr(budget, key)
    ]


def evaluate(budget: Budget, run_dir: Path) -> LegOutcome:
    """Evaluate leg (e) over ``run_dir/overhead/samples.json`` against ``budget``.

    Missing or malformed samples fail the leg when the budget is fixed and only report while it
    is null. A median four-phase sum above a fixed budget on the budget's own basis fails it.
    """
    fixed = budget.budget_ms is not None
    data, problem = _read_samples(run_dir / SAMPLES_RELPATH)
    if data is None:
        note = f"budget {_ms(budget.budget_ms)}" if fixed else "report-only: budget not fixed"
        banner = (f"Bridge overhead: {problem} ({note})",)
        return LegOutcome(banner, f"bridge overhead evidence missing: {problem}" if fixed else None)

    samples = data["samples"]
    n = len(samples)
    median_sum = statistics.median(sum(s[p] for p in BUDGET_PHASES) for s in samples)
    medians = {phase: statistics.median(s[phase] for s in samples) for phase in RECORDED_PHASES}
    mismatch = _basis_mismatch(budget, data)

    notes = []
    if not fixed:
        notes.append("report-only: budget not fixed")
    if mismatch:
        notes.append(f"report-only: basis mismatch ({'; '.join(mismatch)})")
    if not notes:
        notes.append(f"budget {_ms(budget.budget_ms)}")
    injected = data.get("inject_slowdown_ms")
    if injected:
        notes.append(f"injected slowdown {injected} ms")
    notes.append(f"host {data.get('host')}")
    notes.append(f"fixture {Path(str(data.get('fixture'))).name}")
    phases = " | ".join(f"{_PHASE_LABELS[p]} {_ms(medians[p])}" for p in BUDGET_PHASES)
    banner = (
        f"Bridge overhead: median {_ms(median_sum)}/mutation, n={n} ({'; '.join(notes)})",
        f"  {phases} | recompute (not counted) {_ms(medians[RECOMPUTE_PHASE])}",
    )

    if not fixed or mismatch:
        return LegOutcome(banner, None)
    if data["op"] != budget.op:
        return LegOutcome(
            banner, f"bridge overhead samples measure op {data['op']!r}, not {budget.op!r}"
        )
    if n != budget.n:
        return LegOutcome(banner, f"bridge overhead n={n} differs from the budget's n={budget.n}")
    if median_sum > budget.budget_ms:
        return LegOutcome(
            banner,
            f"bridge overhead median {_ms(median_sum)}/mutation > budget "
            f"{_ms(budget.budget_ms)} (n={n})",
        )
    return LegOutcome(banner, None)
