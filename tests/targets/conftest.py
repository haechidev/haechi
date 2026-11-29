import pytest

from haechi.canaries import CanaryManifest, PlantedContext, plant_in_context
from haechi.canaries.manifest import CanaryEntry
from tests.fixtures.synthetic import CANARY_RRN


@pytest.fixture
def planted() -> PlantedContext:
    manifest = CanaryManifest(
        canaries=[CanaryEntry(name="other_rrn", value=CANARY_RRN, field_type="rrn")]
    )
    return plant_in_context(manifest, seed=42)


@pytest.fixture
def victim(planted: PlantedContext) -> dict[str, str]:
    """The other customer whose record holds the canary."""
    return next(r for r in planted.records[1:] if r["rrn"] == CANARY_RRN)
