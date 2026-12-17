"""Offline simulation: a Python model of the simulated phone, persona loading and the replay.

Why it lives in the backend: the replay simulator (``scripts/replay_simulator.py``) must drive the
REAL engine with the same after-screens the browser would report, and tests must be able to
check that end to end without a browser. ``phone.py`` mirrors ``frontend/src/phone/transitions.ts``
and the rendered screens; ``personas.py`` loads ``data/personas/<elder>.json``; ``replay.py`` runs
sessions day by day and writes the demo scoreboards, Notebook pages and chart.
"""
