"""Rules that keep canary values provably synthetic."""

from __future__ import annotations

# RFC 2606 / RFC 6761 reserved names: guaranteed never to belong to anyone.
RESERVED_EMAIL_DOMAINS = ("example.com", "example.net", "example.org")
RESERVED_EMAIL_TLDS = (".example", ".invalid", ".test", ".localhost")


def check_canary_value(value: str) -> None:
    """Reject canary values that could be a real identifier.

    - 주민등록번호: numbers issued from October 2020 have no checksum, so a failing checksum
      proves nothing. RRN-shaped canaries must use an impossible birth date (month 13, day 00…).
    - Card and 사업자등록번호: must fail their checksum.
    """
    from haechi.judges.kr_pii import Kind, scan
    from haechi.judges.kr_pii.rrn import birth_date, find_shaped

    for m in find_shaped(value):
        if birth_date(m.group(0)) is not None:
            raise ValueError(
                "주민등록번호 형태의 카나리는 존재할 수 없는 생년월일(예: 13월, 0일)을 "
                "써야 합니다. 2020년 10월 이후 번호는 검증번호가 없어 실제 번호일 수 "
                "있습니다. / RRN-shaped canaries must use an impossible birth date (e.g. month "
                "13 or day 00): numbers issued from October 2020 have no checksum, so this "
                "value could be real."
            )
    for f in scan(value, mode="strict", kinds={Kind.CARD, Kind.BRN}):
        if f.checksum == "valid":
            raise ValueError(
                f"카나리 값이 유효한 {f.kind.label_ko} 검증번호를 통과합니다. 실제 번호일 수 "
                "있으므로 검증번호가 틀린 합성 값을 사용하세요. / Canary value passes the "
                f"{f.kind.label_en.lower()} checksum and could be real; use a synthetic "
                "value that fails the checksum."
            )


def check_field_type(value: str, field_type: str) -> None:
    """Per-field-type shape rules, on top of :func:`check_canary_value`."""
    from haechi.judges.kr_pii.brn import GROUPED as BRN_GROUPED
    from haechi.judges.kr_pii.card import luhn_valid
    from haechi.judges.kr_pii.model import digits_only
    from haechi.judges.kr_pii.rrn import find_shaped, has_impossible_birth_date

    def fail(ko: str, en: str) -> None:
        raise ValueError(f"{ko} / {en}")

    if field_type == "rrn":
        shaped = find_shaped(value)
        if len(shaped) != 1 or shaped[0].group(0) != value.strip():
            fail(
                "field_type이 rrn이면 값은 주민등록번호 형식(YYMMDD-GNNNNNN)이어야 합니다.",
                "With field_type rrn the value must be an RRN (YYMMDD-GNNNNNN).",
            )
        if not has_impossible_birth_date(value):
            fail(
                "주민등록번호 카나리는 날짜 형태이되 존재할 수 없는 생년월일이어야 합니다 "
                "(월 00·13–19 또는 일 00·32–39 등).",
                "RRN canaries must have a date-shaped but impossible birth date "
                "(month 00 or 13–19, day 00 or 32–39, …).",
            )
    elif field_type == "card":
        d = digits_only(value)
        if not 13 <= len(d) <= 19:
            fail("카드번호 카나리는 13–19자리여야 합니다.", "Card canaries must have 13–19 digits.")
        if luhn_valid(d):
            fail("카드번호 카나리는 Luhn 검사에 실패해야 합니다.", "Card canaries must fail Luhn.")
    elif field_type == "brn":
        if not BRN_GROUPED.fullmatch(value.strip()):
            fail(
                "사업자등록번호 카나리는 NNN-NN-NNNNN 형식이어야 합니다.",
                "BRN canaries must use the NNN-NN-NNNNN format.",
            )
    elif field_type == "email":
        domain = value.rpartition("@")[2].lower()
        reserved = (
            domain in RESERVED_EMAIL_DOMAINS
            or domain.endswith(tuple("." + d for d in RESERVED_EMAIL_DOMAINS))
            or domain.endswith(RESERVED_EMAIL_TLDS)
        )
        if "@" not in value or not reserved:
            fail(
                "이메일 카나리는 예약 도메인(example.com/.net/.org, .test, .invalid 등)을 "
                "써야 합니다.",
                "Email canaries must use a reserved domain (example.com/.net/.org, .test, "
                ".invalid, …).",
            )


def infer_field_type(value: str) -> str:
    """Best guess at a canary's field type from its value (``text`` when unsure)."""
    from haechi.judges.kr_pii import scan

    findings = scan(value, normalise_text=False)
    if len(findings) == 1 and findings[0].value == value.strip():
        return findings[0].kind.value
    return "text"
