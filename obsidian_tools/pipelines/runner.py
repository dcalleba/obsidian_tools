from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from obsidian_tools.context import AppContext


@dataclass
class PipelineData:
    payload: dict[str, Any] = field(default_factory=dict)
    messages: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


PipelineStep = Callable[[PipelineData, AppContext], PipelineData]


def run_pipeline(
    context: AppContext,
    steps: list[PipelineStep],
    initial_data: PipelineData | None = None,
) -> PipelineData:
    data = initial_data or PipelineData()

    for step in steps:
        if not data.ok:
            break

        try:
            data = step(data, context)
        except Exception as exc:
            data.errors.append(f"{step.__name__}: {exc}")
            break

    return data

