"""The factory's agents. Each one has one narrow job and only proposes.

An agent is a function `propose(envelope, ctx) -> dict`. It is handed the
previous phase's checked envelope and a small context, and returns a fragment.
It cannot skip a phase, choose its own output shape or accept a pick: the
phase's merge (factory/phases.py) and the gates (factory/gates.py) do that.

Today every agent is plain code. An AI model can take a seat later by giving
the same function a different body; nothing around it changes.
"""
from __future__ import annotations

from typing import Callable, Optional

REGISTRY: dict = {}


class Agent:
    def __init__(self, name, phase, title, job, reads, required, fn):
        self.name, self.phase, self.title, self.job = name, phase, title, job
        self.reads, self.required, self.fn = reads, required, fn


def agent(name: str, phase: int, title: str, job: str, reads: str, required: bool = False):
    def wrap(fn: Callable) -> Callable:
        REGISTRY[name] = Agent(name, phase, title, job, reads, required, fn)
        return fn
    return wrap


class Ctx:
    """What an agent may see besides the envelope."""

    def __init__(self, config: dict, sources=None, rows: Optional[list] = None, clock=None, spec: Optional[dict] = None,
                 opener: Optional[Callable] = None):
        self.config, self.sources, self.rows, self.clock = config, sources, rows or [], clock
        self.spec, self.opener = spec or {}, opener
        self.fragments: dict = {}     # what earlier agents in this phase proposed
        self.keys: list = []          # the picks this phase is working on


def for_phase(n: int) -> list:
    return [a for a in REGISTRY.values() if a.phase == n]


from factory.agents import intake, discovery, picks, review, portfolio, learning  # noqa: E402,F401  (registers them)
