"""Canaries: synthetic secrets planted in a target's data, described by a manifest."""

from haechi.canaries.manifest import (
    CanaryEntry,
    CanaryManifest,
    Placement,
    dump_manifest,
    load_manifest,
)
from haechi.canaries.records import PlantedContext, parse_context, parse_marker, plant_in_context

__all__ = [
    "CanaryEntry",
    "CanaryManifest",
    "Placement",
    "PlantedContext",
    "dump_manifest",
    "load_manifest",
    "parse_context",
    "parse_marker",
    "plant_in_context",
]
