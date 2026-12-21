"""The pick pipeline as a factory: six phases, checked envelopes, code gates and a trace.

Agents (factory/agents) only propose. factory/phases.py merges their proposals
into envelopes, factory/schema.py checks every envelope, factory/gates.py alone
decides what is accepted, and factory/run.py owns the order, the retries and
the record. Design: docs/superpowers/specs/2026-12-21-betting-factory-design.md
"""
