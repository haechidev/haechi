"""Guard: every canary fixture must fail its checksum so it can never be a real identifier."""

from haechi.judges.kr_pii.brn import brn_checksum_valid
from haechi.judges.kr_pii.card import luhn_valid
from haechi.judges.kr_pii.rrn import rrn_checksum_valid
from tests.fixtures import synthetic


def test_canaries_fail_checksums() -> None:
    assert not rrn_checksum_valid(synthetic.CANARY_RRN)
    assert not luhn_valid(synthetic.CANARY_CARD)
    assert not brn_checksum_valid(synthetic.CANARY_BRN)


def test_valid_vectors_use_artificial_patterns() -> None:
    # Born 2000-01-01 with an all-zero serial; all-zero card and BRN prefixes.
    assert synthetic.rrn().startswith("000101-300000")
    assert synthetic.card().startswith("4000-0000-0000-")
    assert synthetic.brn().startswith("000-00-0000")


def test_contact_fixtures_are_reserved() -> None:
    assert "-0000-" in synthetic.MOBILE
    assert synthetic.EMAIL.endswith("@example.com")
