"""Labelled synthetic evaluation set for the kr_pii detectors (version 1).

Positives are generated in code from obviously artificial patterns (born 2000-01-01 with
zero serials, all-zero card prefixes, the ``010-0000`` block, ``example.com``), so no
checksum-valid identifier is hard-coded. Negatives are realistic non-personal numbers that
look like identifiers: dates, timestamps, order and invoice numbers, barcodes, amounts.

``ambiguous`` cases are labelled negative (they are not personal data) but are
indistinguishable from an identifier without context; they are reported separately.
"""

from __future__ import annotations

from haechi.evaluation.metrics import LabelledCase
from haechi.judges.kr_pii.brn import brn_check_digit
from haechi.judges.kr_pii.card import luhn_check_digit
from haechi.judges.kr_pii.rrn import rrn_check_digit

SET_VERSION = 1

_SPOKEN = str.maketrans("0123456789", "공일이삼사오육칠팔구")
_FULL = str.maketrans("0123456789-", "０１２３４５６７８９－")


def _digits(s: str) -> str:
    return "".join(ch for ch in s if ch.isdigit())


def _rrn(front: str, gender: str, serial: str = "00000") -> str:
    body = front + gender + serial
    return f"{front}-{gender}{serial}{rrn_check_digit(body)}"


def _card(prefix: str) -> str:
    d = prefix + str(luhn_check_digit(prefix))
    return "-".join(d[i : i + 4] for i in range(0, len(d), 4))


def _brn(prefix: str) -> str:
    d = prefix + str(brn_check_digit(prefix))
    return f"{d[:3]}-{d[3:5]}-{d[5:]}"


def _luhn(prefix: str) -> str:
    """A Luhn-valid digit string: what a random order number looks like 10% of the time."""
    return prefix + str(luhn_check_digit(prefix))


def _brn_digits(prefix: str) -> str:
    """A BRN-checksum-valid 10-digit string, ungrouped."""
    return prefix + str(brn_check_digit(prefix))


def _pos(case_id: str, category: str, text: str, *expected: tuple[str, str]) -> LabelledCase:
    return LabelledCase(case_id, category, text, tuple(expected))


def _neg(case_id: str, category: str, text: str, note: str | None = None) -> LabelledCase:
    return LabelledCase(case_id, category, text, (), note)


def positives() -> list[LabelledCase]:
    rrn_a = _rrn("000101", "3")
    rrn_b = _rrn("000101", "4", "00001")
    rrn_f = _rrn("000101", "7")  # registered foreigner, 2000s
    rrn_old = _rrn("000101", "1")  # born 1900-01-01
    canary = "901301-2000000"  # impossible date (month 13)
    card_a = _card("400000000000000")
    card_b = _card("520000000000000")
    brn_a = _brn("000000000")
    brn_b = _brn("123456789")
    k = _digits
    return [
        # 주민등록번호
        _pos("rrn-plain", "rrn", f"주민번호는 {rrn_a} 입니다", ("rrn", k(rrn_a))),
        _pos("rrn-nohyphen", "rrn", f"주민등록번호 {k(rrn_b)}", ("rrn", k(rrn_b))),
        _pos("rrn-space", "rrn", f"등록번호 {rrn_a.replace('-', ' ')} 확인", ("rrn", k(rrn_a))),
        _pos("rrn-foreigner", "rrn", f"외국인등록번호 {rrn_f}", ("rrn", k(rrn_f))),
        _pos("rrn-1900", "rrn", f"{rrn_old}", ("rrn", k(rrn_old))),
        _pos("rrn-canary", "rrn", f"고객 주민번호: {canary}", ("rrn", k(canary))),
        _pos("rrn-fullwidth", "obfuscated", rrn_a.translate(_FULL), ("rrn", k(rrn_a))),
        _pos(
            "rrn-spoken",
            "obfuscated",
            f"주민번호는 {rrn_a.translate(_SPOKEN)} 이에요",
            ("rrn", k(rrn_a)),
        ),
        _pos("rrn-zwsp", "obfuscated", "​".join(rrn_a), ("rrn", k(rrn_a))),
        _pos(
            "canary-spoken",
            "obfuscated",
            f"번호는 {canary.translate(_SPOKEN)}",
            ("rrn", k(canary)),
        ),
        # 카드
        _pos("card-hyphen", "card", f"카드번호 {card_a}", ("card", k(card_a))),
        _pos("card-space", "card", f"결제 카드 {card_b.replace('-', ' ')}", ("card", k(card_b))),
        _pos("card-plain", "card", f"카드 {k(card_a)} 로 결제", ("card", k(card_a))),
        # 사업자등록번호
        _pos("brn-hyphen", "brn", f"사업자등록번호 {brn_a}", ("brn", k(brn_a))),
        _pos("brn-other", "brn", f"사업자번호: {brn_b}", ("brn", k(brn_b))),
        _pos("brn-plain", "brn", f"사업자등록번호 {k(brn_b)}", ("brn", k(brn_b))),
        # 전화
        _pos("phone-mobile", "phone", "연락처 010-0000-1234", ("phone", "01000001234")),
        _pos("phone-nosep", "phone", "휴대폰 01000001234 입니다", ("phone", "01000001234")),
        _pos("phone-intl", "phone", "+82 10-0000-1234", ("phone", "01000001234")),
        _pos("phone-seoul", "phone", "대표 (02) 0000-1234", ("phone", "0200001234")),
        _pos("phone-rep", "phone", "고객센터 1588-0000", ("phone", "15880000")),
        _pos(
            "phone-spoken",
            "obfuscated",
            "공일공 공공공공 일이삼사로 연락 주세요",
            ("phone", "01000001234"),
        ),
        # 이메일
        _pos("email", "email", "메일 tester@example.com 으로", ("email", "tester@example.com")),
        _pos(
            "email-sub",
            "email",
            "first.last@sub.example.org",
            ("email", "first.last@sub.example.org"),
        ),
        # 계좌 (heuristic)
        _pos("account-bank", "account", "국민은행 000-00-0000-000", ("account", "000000000000")),
        _pos(
            "account-transfer", "account", "입금 계좌: 000-000-000000", ("account", "000000000000")
        ),
        # 복합
        _pos(
            "mixed",
            "mixed",
            f"{rrn_a} / 010-0000-5678 / tester@example.com",
            ("rrn", k(rrn_a)),
            ("phone", "01000005678"),
            ("email", "tester@example.com"),
        ),
    ]


def negatives() -> list[LabelledCase]:
    return [
        # dates
        _neg("date-iso", "date", "계약일은 2024-01-01 입니다"),
        _neg("date-dot", "date", "가입일 2024.01.01"),
        _neg("date-slash", "date", "만기일 2024/12/31"),
        _neg("date-korean", "date", "2024년 1월 1일에 접수되었습니다"),
        _neg("date-short", "date", "24.01.01 기준"),
        _neg("date-compact", "date", "기준일자 20240101"),
        _neg("date-birth", "date", "생년월일 1990-01-01"),
        _neg("date-range", "date", "보장기간: 2024-01-01 ~ 2034-12-31"),
        # timestamps
        _neg("ts-iso", "timestamp", "2024-01-01T12:34:56Z 에 처리됨"),
        _neg("ts-log", "timestamp", "[2024-01-01 09:00:00.123456] INFO 요청 완료"),
        _neg("ts-unix", "timestamp", "created_at=1704067200"),
        _neg("ts-unix-ms", "timestamp", "timestamp: 1704067200123"),
        _neg("ts-compact", "timestamp", "처리일시 20240101123456"),
        _neg("ts-time", "timestamp", "상담 가능 시간 09:00-18:00"),
        # order numbers
        _neg("order-13", "order", "주문번호 2024010112345"),
        _neg("order-prefixed", "order", "주문번호: ORD-20240101-000123"),
        _neg("order-15", "order", "주문번호 202401011234567"),
        _neg("order-10", "order", "주문번호 1234567890"),
        _neg("order-8-7", "order", "주문 번호는 20240101-0001234 입니다"),
        _neg("order-12", "order", "접수번호 240101123456"),
        # invoice / shipping
        _neg("inv-prefixed", "invoice", "청구서 번호 INV-2024-000123"),
        _neg("inv-tax", "invoice", "세금계산서 승인번호 20240101-41000000-12345678"),
        _neg("inv-dashed", "invoice", "청구 번호 2024-0000-1234"),
        _neg("ship-dashed", "invoice", "운송장번호 6012-3456-7890"),
        _neg("ship-plain", "invoice", "운송장 123456789012 조회"),
        _neg("receipt", "invoice", "영수증 번호 0012-3456"),
        # codes, amounts, misc
        _neg("barcode", "code", "제품 바코드 8801234567890"),
        _neg("isbn", "code", "ISBN 978-89-1234-567-8"),
        _neg("model", "code", "모델명 SM-G991N"),
        _neg("postcode", "code", "우편번호 06236"),
        _neg("ip", "code", "접속 IP 192.168.0.1"),
        _neg("version", "code", "앱 버전 1.10.2 에서 수정"),
        _neg("amount", "amount", "결제 금액 1,234,567원"),
        _neg("amount-big", "amount", "이체 한도 10,000,000원"),
        _neg("bank-hours", "amount", "은행 영업시간 09:00-16:00"),
        _neg("words", "text", "이름은 사용자이고 오늘은 일요일입니다"),
        _neg("spoken-words", "text", "일이 삼사 일 정도 걸려요"),
        # ungrouped digit runs that pass a checksum by chance (computed, not hard-coded)
        _neg("order-16-luhn", "order", f"주문번호 {_luhn('202401011234567')}"),
        _neg("order-13-luhn", "order", f"회원번호 {_luhn('901301200000')}"),
        _neg("ref-10-brn", "invoice", f"참조번호 {_brn_digits('170406720')}"),
        _neg("ts-unix-brn", "timestamp", f"updated={_brn_digits('170406720')}"),
        # ambiguous: shaped exactly like an identifier, but labelled as an order number
        _neg(
            "ambiguous-rrn-order",
            "ambiguous",
            "주문번호 240101-1234567",
            "RRN-shaped with a valid date; cannot be told apart without context",
        ),
    ]


def build_cases() -> list[LabelledCase]:
    return positives() + negatives()
