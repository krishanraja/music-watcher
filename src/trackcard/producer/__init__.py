"""The private producer: context snapshots, bounded production plans, manual candidate import and human decisions.

Offline foundation (phase 1 of docs/producer/ARCHITECTURE.md). It prepares and records; it executes nothing on any
provider. Suno and Splice lead; Soundverse is listed for precise editing only, pending its own trial.
"""
from __future__ import annotations

from . import assets, capabilities, context, contracts, planner, policy  # noqa: F401
from .contracts import ProducerError  # noqa: F401
