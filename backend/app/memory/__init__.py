"""Hindsight adapter, fake memory, bank selection, Why? chips and the Notebook (mental models).

The app talks to memory ONLY through ``gateway.MemoryGateway`` (scrub, read-only guard, tags).
Submodules are imported directly (``from app.memory.gateway import MemoryGateway``); this package
init stays import-free so loading one piece never drags in the Hindsight client.
"""
