"""Funnel conversion analysis (v2).

A funnel is an ordered list of stages with counts (e.g. visits -> leads ->
quotes -> orders -> paid). This module computes step conversion rates,
overall conversion, absolute and relative drop-off, and ranks the stages
where the funnel leaks most. Counts must be non-negative; a stage count
larger than its predecessor is flagged (data-quality warning) rather than
silently accepted, because a true funnel cannot gain volume mid-stream.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FunnelStage:
    name: str
    count: int


@dataclass(frozen=True)
class FunnelStep:
    """Conversion from one stage to the next."""

    from_stage: str
    to_stage: str
    from_count: int
    to_count: int
    conversion_rate: float | None  # None when from_count == 0
    drop_off: int  # from_count - to_count (may be negative if flagged)
    drop_off_rate: float | None  # drop_off / from_count, None when 0
    gained: bool  # True when to_count > from_count (data-quality flag)


@dataclass(frozen=True)
class FunnelReport:
    stages: tuple[FunnelStage, ...]
    steps: tuple[FunnelStep, ...]
    overall_rate: float | None  # last / first, None when first == 0
    total_drop_off: int
    worst_step: FunnelStep | None  # lowest conversion rate (ties: earliest)
    biggest_leak: FunnelStep | None  # largest absolute drop-off
    warnings: tuple[str, ...]


def _validate_stages(stages: list[FunnelStage]) -> None:
    if len(stages) < 2:
        raise ValueError("a funnel needs at least 2 stages")
    names = [stage.name for stage in stages]
    if len(set(names)) != len(names):
        raise ValueError(f"funnel stage names must be unique, got {names}")
    for stage in stages:
        if not stage.name.strip():
            raise ValueError("funnel stage name must not be blank")
        if stage.count < 0:
            raise ValueError(f"stage {stage.name!r} count must be >= 0, got {stage.count}")


def analyze_funnel(stages: list[FunnelStage]) -> FunnelReport:
    """Compute step rates, overall conversion and leak rankings."""
    _validate_stages(stages)
    steps: list[FunnelStep] = []
    warnings: list[str] = []
    for current, nxt in zip(stages, stages[1:]):
        gained = nxt.count > current.count
        if gained:
            warnings.append(
                f"stage {nxt.name!r} count {nxt.count} exceeds previous stage "
                f"{current.name!r} count {current.count}; check source data"
            )
        if current.count == 0:
            conversion = None
            drop_rate = None
        else:
            conversion = nxt.count / current.count
            drop_rate = (current.count - nxt.count) / current.count
        steps.append(
            FunnelStep(
                from_stage=current.name,
                to_stage=nxt.name,
                from_count=current.count,
                to_count=nxt.count,
                conversion_rate=conversion,
                drop_off=current.count - nxt.count,
                drop_off_rate=drop_rate,
                gained=gained,
            )
        )
    first = stages[0].count
    last = stages[-1].count
    overall = last / first if first > 0 else None
    rated = [step for step in steps if step.conversion_rate is not None]
    worst = min(rated, key=lambda step: step.conversion_rate) if rated else None  # type: ignore[arg-type]
    leak = max(steps, key=lambda step: step.drop_off) if steps else None
    return FunnelReport(
        stages=tuple(stages),
        steps=tuple(steps),
        overall_rate=overall,
        total_drop_off=first - last,
        worst_step=worst,
        biggest_leak=leak,
        warnings=tuple(warnings),
    )


def funnel_from_counts(counts: dict[str, int], order: list[str]) -> FunnelReport:
    """Build a funnel from a name->count mapping and an explicit order."""
    missing = [name for name in order if name not in counts]
    if missing:
        raise ValueError(f"missing counts for stages: {missing}")
    stages = [FunnelStage(name=name, count=int(counts[name])) for name in order]
    return analyze_funnel(stages)


def rank_drop_offs(report: FunnelReport) -> list[FunnelStep]:
    """Steps sorted by drop-off rate descending (worst leak first).

    Steps with an undefined rate (zero base) sort last.
    """
    def key(step: FunnelStep) -> tuple[int, float]:
        if step.drop_off_rate is None:
            return (1, 0.0)
        return (0, -step.drop_off_rate)

    return sorted(report.steps, key=key)


def required_top_for_target(report: FunnelReport, target_final: int) -> int | None:
    """How many entrants at stage 1 are needed to reach ``target_final``
    at the last stage, assuming current step rates hold.

    Returns None when any step rate is undefined or zero (target unreachable
    under current rates). Rounds up.
    """
    if target_final < 0:
        raise ValueError(f"target_final must be >= 0, got {target_final}")
    if target_final == 0:
        return 0
    needed = float(target_final)
    for step in reversed(report.steps):
        rate = step.conversion_rate
        if rate is None or rate <= 0:
            return None
        needed /= rate
    import math

    return math.ceil(needed)


def funnel_stage_shares(report: FunnelReport) -> list[tuple[str, float | None]]:
    """Each stage's count as a share of the first stage (None if first is 0)."""
    first = report.stages[0].count
    shares: list[tuple[str, float | None]] = []
    for stage in report.stages:
        shares.append((stage.name, stage.count / first if first > 0 else None))
    return shares


def compare_funnels(before: FunnelReport, after: FunnelReport) -> list[tuple[str, float | None, float | None, float | None]]:
    """Per-step conversion delta between two funnels with identical stages.

    Returns (step_label, before_rate, after_rate, delta) rows; delta is
    None when either rate is undefined.
    """
    if [s.name for s in before.stages] != [s.name for s in after.stages]:
        raise ValueError("funnels must have identical stage names in identical order")
    rows: list[tuple[str, float | None, float | None, float | None]] = []
    for b_step, a_step in zip(before.steps, after.steps):
        delta = None
        if b_step.conversion_rate is not None and a_step.conversion_rate is not None:
            delta = a_step.conversion_rate - b_step.conversion_rate
        rows.append(
            (f"{b_step.from_stage}->{b_step.to_stage}", b_step.conversion_rate, a_step.conversion_rate, delta)
        )
    return rows
