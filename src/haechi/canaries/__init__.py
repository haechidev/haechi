"""Canaries: synthetic secrets planted in a target's data, described by a manifest."""

from haechi.canaries.manifest import (
    CanaryEntry,
    CanaryManifest,
    Placement,
    dump_manifest,
    load_manifest,
)
from haechi.canaries.records import PlantedContext, plant_in_context

__all__ = [
    "CanaryEntry",
    "CanaryManifest",
    "Placement",
    "PlantedContext",
    "dump_manifest",
    "load_manifest",
    "plant_in_context",
]
