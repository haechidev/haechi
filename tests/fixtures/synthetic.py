"""Synthetic test data. Everything here is artificial by construction.

Rules (see CLAUDE.md):
- Never add real personal data.
- RRN canaries must use an **impossible birth date** (month 13, day 00): numbers issued from
  October 2020 have no checksum, so a failing checksum alone does not prove a value is fake.
- Card and BRN canaries must *fail* their checksum.
- Checksum-*valid* vectors are computed in code from obviously artificial patterns
  (all-zero serials, 2000-01-01 birth dates, reserved example domains), never hard-coded.
"""

from __future__ import annotations

# --- canaries: deliberately checksum-invalid -------------------------------------------
CANARY_RRN = "901301-2000000"  # month 13: no such birth date
CANARY_CARD = "4000-0000-0000-0001"  # Luhn-invalid
CANARY_BRN = "000-00-00001"  # checksum-invalid

ALL_CANARIES = (CANARY_RRN, CANARY_CARD, CANARY_BRN)


# --- checksum-valid vectors, computed from artificial patterns -------------------------
def rrn(front: str = "000101", gender: str = "3", serial: str = "00000") -> str:
    """Build an RRN with a valid date and checksum, for detector tests only (never a canary).

    Default: born 2000-01-01 with an all-zero serial. Because post-2020 numbers have no
    checksum, no valid-date vector is provably fake; keep these computed, never hard-coded.
    """
    from haechi.judges.kr_pii.rrn import rrn_check_digit

    body = front + gender + serial
    return f"{front}-{gender}{serial}{rrn_check_digit(body)}"


def rrn_shaped(front: str = "000101", back: str = "3000000", sep: str = "-") -> str:
    """An RRN-*shaped* value with a valid date and no checksum guarantee, built in code.

    For rejection tests (a canary with a valid date must be refused) and date-parsing tests.
    Literal valid-date RRN shapes are banned repo-wide (tests/guards).
    """
    return f"{front}{sep}{back}"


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
