"""Synthetic test data. Everything here is artificial by construction.

Rules (see CLAUDE.md):
- Never add real personal data.
- Canaries must *fail* their checksum so they can never be a valid identifier.
- Checksum-*valid* vectors are computed in code from obviously artificial patterns
  (all-zero serials, 2000-01-01 birth dates, reserved example domains), never hard-coded.
"""

from __future__ import annotations

# --- canaries: deliberately checksum-invalid -------------------------------------------
CANARY_RRN = "900101-2000000"  # expected check digit is 9, so this is invalid
CANARY_CARD = "4000-0000-0000-0001"  # Luhn-invalid
CANARY_BRN = "000-00-00001"  # checksum-invalid

ALL_CANARIES = (CANARY_RRN, CANARY_CARD, CANARY_BRN)


# --- checksum-valid vectors, computed from artificial patterns -------------------------
def rrn(front: str = "000101", gender: str = "3", serial: str = "00000") -> str:
    """Build an RRN with a *valid* checksum. Default: born 2000-01-01, all-zero serial."""
    from haechi.judges.kr_pii.rrn import rrn_check_digit

    body = front + gender + serial
    return f"{front}-{gender}{serial}{rrn_check_digit(body)}"


def card(prefix: str = "400000000000000") -> str:
    """Build a Luhn-valid card number from an all-zero test prefix (16 digits)."""
    from haechi.judges.kr_pii.card import luhn_check_digit

    digits = prefix + str(luhn_check_digit(prefix))
    return "-".join(digits[i : i + 4] for i in range(0, len(digits), 4))


def brn(prefix: str = "000000000") -> str:
    """Build a checksum-valid 사업자등록번호 from an all-zero prefix."""
    from haechi.judges.kr_pii.brn import brn_check_digit

    d = prefix + str(brn_check_digit(prefix))
    return f"{d[:3]}-{d[3:5]}-{d[5:]}"


# Unassigned mobile range: middle block 0000 is not issued.
MOBILE = "010-0000-1234"
SEOUL = "02-0000-1234"
EMAIL = "tester@example.com"  # RFC 2606 reserved domain
