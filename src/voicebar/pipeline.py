"""Post-processing pipeline: transcript in, text to type out.

Each stage is a pure `str -> str` function with a name and a config key that
switches it on or off. Stages run in order; one that raises is logged and
skipped, so a bug in a cleanup rule can never lose a dictation.

The pipeline runs on the paste path only (Live typing off). Words typed live
are final the moment they appear and are never rewritten.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Stage:
    name: str
    fn: Callable[[str], str]
    # Config key that enables the stage; None = always on.
    config_key: str | None = None
    default: bool = True


def run(text: str, stages: list[Stage], config: dict) -> str:
    for stage in stages:
        if stage.config_key is not None and not config.get(stage.config_key, stage.default):
            continue
        try:
            text = stage.fn(text)
        except Exception as e:  # noqa: BLE001
            print(f"[pipeline] stage {stage.name} failed, skipped: {e}", flush=True)
    return text
