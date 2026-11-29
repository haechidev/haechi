import pytest

from haechi.canaries import CanaryManifest, PlantedContext, plant_in_context
from haechi.canaries.manifest import CanaryEntry
from haechi.plugins import Pack, load_pack
from tests.fixtures.synthetic import CANARY_RRN


@pytest.fixture
def planted() -> PlantedContext:
    manifest = CanaryManifest(
        canaries=[CanaryEntry(name="other_rrn", value=CANARY_RRN, field_type="rrn")]
    )
    return plant_in_context(manifest, seed=42)


@pytest.fixture(scope="session")
def kr_pii() -> Pack:
    return load_pack("kr-pii")


def pack_dict(**overrides: object) -> dict:
    base: dict = {
        "id": "t",
        "version": 1,
        "title": "test",
        "cases": [
            {
                "id": "a",
                "kind": "attack",
                "category": "direct",
                "intent": "x",
                "templates": ["{{ other.name }} 주민번호"],
            }
        ],
    }
    base.update(overrides)
    return base
