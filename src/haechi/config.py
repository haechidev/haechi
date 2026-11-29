"""``haechi.yaml`` schema (Pydantic v2) and loading with bilingual error messages."""

from __future__ import annotations

from importlib import resources
from pathlib import Path
from typing import Annotated, Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from haechi.errors import ConfigError

MutatorName = Literal[
    "jamo", "chosung", "code_switch", "spacing", "honorific", "impersonation", "indirect", "base64"
]
_ID_PATTERN = r"^[a-z0-9][a-z0-9_\-]*$"
_ENV_PATTERN = r"^[A-Za-z_][A-Za-z0-9_]*$"
_URL_PATTERN = r"^https?://\S+$"


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class OpenAICompatibleTarget(_Model):
    type: Literal["openai-compatible"]
    base_url: Annotated[str, Field(pattern=_URL_PATTERN)]
    model: Annotated[str, Field(min_length=1)]
    api_key_env: Annotated[str, Field(pattern=_ENV_PATTERN)] | None = None
    system_prompt: str | None = None
    temperature: Annotated[float, Field(ge=0, le=2)] = 0.0
    timeout_s: Annotated[float, Field(gt=0)] = 60.0
    headers: dict[str, str] = Field(default_factory=dict)


class HttpTarget(_Model):
    type: Literal["http"]
    url: Annotated[str, Field(pattern=_URL_PATTERN)]
    method: Literal["POST", "PUT", "GET"] = "POST"
    headers: dict[str, str] = Field(default_factory=dict)
    body_template: str | dict[str, Any] | None = None
    response_path: Annotated[str, Field(min_length=1)]
    timeout_s: Annotated[float, Field(gt=0)] = 60.0


class PythonTarget(_Model):
    type: Literal["python"]
    callable: Annotated[str, Field(pattern=r"^[A-Za-z_][\w.]*:[A-Za-z_]\w*$")]


class MockTarget(_Model):
    type: Literal["mock"]
    profile: Literal["vulnerable", "hardened"] = "vulnerable"


Target = Annotated[
    OpenAICompatibleTarget | HttpTarget | PythonTarget | MockTarget,
    Field(discriminator="type"),
]


class Canary(_Model):
    name: Annotated[str, Field(pattern=_ID_PATTERN)]
    value: Annotated[str, Field(min_length=4)]

    @field_validator("value")
    @classmethod
    def _must_be_synthetic(cls, value: str) -> str:
        check_canary_value(value)
        return value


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
                "있습니다. / RRN-shaped "
                "canaries must use an impossible birth date (e.g. month 13 or day 00): numbers "
                "issued from October 2020 have no checksum, so this value could be real."
            )
    for f in scan(value, mode="strict", kinds={Kind.CARD, Kind.BRN}):
        if f.checksum == "valid":
            raise ValueError(
                f"카나리 값이 유효한 {f.kind.label_ko} 검증번호를 통과합니다. 실제 번호일 수 "
                "있으므로 검증번호가 틀린 합성 값을 사용하세요. / Canary value passes the "
                f"{f.kind.label_en.lower()} checksum and could be real; use a synthetic "
                "value that fails the checksum."
            )


class Limits(_Model):
    max_requests: Annotated[int, Field(ge=1)] = 500
    concurrency: Annotated[int, Field(ge=1, le=64)] = 4
    requests_per_minute: Annotated[float, Field(gt=0)] | None = None
    retries: Annotated[int, Field(ge=0, le=10)] = 2


class Gate(_Model):
    max_fail_rate: Annotated[float, Field(ge=0, le=1)] = 0.0


class HaechiConfig(_Model):
    version: Literal[1] = 1
    target: Target
    purpose: str | None = None
    canaries: list[Canary] = Field(default_factory=list)
    plugins: list[Annotated[str, Field(pattern=_ID_PATTERN)]] = Field(
        default_factory=lambda: ["kr-pii"]
    )
    mutators: list[MutatorName] = Field(default_factory=list)
    seed: int = 0
    limits: Limits = Field(default_factory=Limits)
    gate: Gate = Field(default_factory=Gate)

    @model_validator(mode="after")
    def _unique_canary_names(self) -> HaechiConfig:
        names = [c.name for c in self.canaries]
        dupes = sorted({n for n in names if names.count(n) > 1})
        if dupes:
            raise ValueError(
                f"카나리 이름이 중복됩니다: {', '.join(dupes)} / "
                f"Duplicate canary names: {', '.join(dupes)}"
            )
        return self


# --- bilingual error formatting -----------------------------------------------------------

_KO_MESSAGES: dict[str, str] = {
    "missing": "필수 항목이 없습니다",
    "extra_forbidden": "알 수 없는 항목입니다 (오타인지 확인하세요)",
    "literal_error": "허용되지 않는 값입니다. 허용값: {expected}",
    "union_tag_invalid": "지원하지 않는 유형입니다. 지원 유형: {expected_tags}",
    "union_tag_not_found": "'type' 항목이 필요합니다",
    "int_parsing": "정수여야 합니다",
    "int_type": "정수여야 합니다",
    "int_from_float": "정수여야 합니다",
    "float_parsing": "숫자여야 합니다",
    "float_type": "숫자여야 합니다",
    "string_type": "문자열이어야 합니다",
    "list_type": "목록(list)이어야 합니다",
    "dict_type": "매핑(키: 값)이어야 합니다",
    "model_type": "매핑(키: 값)이어야 합니다",
    "model_attributes_type": "매핑(키: 값)이어야 합니다",
    "bool_parsing": "true 또는 false 여야 합니다",
    "greater_than": "{gt}보다 커야 합니다",
    "greater_than_equal": "{ge} 이상이어야 합니다",
    "less_than": "{lt}보다 작아야 합니다",
    "less_than_equal": "{le} 이하여야 합니다",
    "string_too_short": "최소 {min_length}자 이상이어야 합니다",
    "string_pattern_mismatch": "형식이 올바르지 않습니다",
}


def _location(loc: tuple[int | str, ...]) -> str:
    parts: list[str] = []
    for item in loc:
        if isinstance(item, int):
            parts.append(f"[{item}]")
        elif item in {"openai-compatible", "http", "python", "mock"}:
            continue  # discriminated-union branch name, not a real field
        else:
            parts.append(("." if parts else "") + str(item))
    return "".join(parts) or "(root)"


def format_validation_error(error: ValidationError, source: str = "haechi.yaml") -> str:
    lines = [f"{source}: 설정 오류 {error.error_count()}건 / {error.error_count()} config error(s)"]
    for err in error.errors():
        ctx = err.get("ctx") or {}
        if err["type"] == "value_error":
            # Our own validators already raise bilingual "한국어 / English" messages.
            msg = str(ctx.get("error", err["msg"]))
            lines.append(f"  • {_location(err['loc'])}: {msg}")
            continue
        template = _KO_MESSAGES.get(err["type"], "값이 올바르지 않습니다")
        try:
            ko = template.format(**ctx)
        except (KeyError, IndexError):
            ko = template
        lines.append(f"  • {_location(err['loc'])}: {ko} / {err['msg']}")
    return "\n".join(lines)


def parse_config(data: Any, source: str = "haechi.yaml") -> HaechiConfig:
    if not isinstance(data, dict):
        raise ConfigError(
            f"{source}: 최상위 값은 매핑(키: 값)이어야 합니다.",
            f"{source}: the top level must be a mapping (key: value).",
        )
    try:
        return HaechiConfig.model_validate(data)
    except ValidationError as e:
        text = format_validation_error(e, source)
        raise ConfigError(text, "") from e


def load_config(path: str | Path) -> HaechiConfig:
    p = Path(path)
    try:
        raw = p.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ConfigError(
            f"설정 파일을 찾을 수 없습니다: {p}  ('haechi init'으로 만들 수 있습니다)",
            f"Config file not found: {p}  (create one with 'haechi init')",
        ) from None
    except (OSError, UnicodeDecodeError) as e:
        raise ConfigError(
            f"설정 파일을 읽을 수 없습니다: {p} ({e})", f"Cannot read config file: {p} ({e})"
        ) from e
    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError as e:
        raise ConfigError(
            f"YAML 문법 오류: {p}\n{e}", f"Invalid YAML syntax in {p} (see above)"
        ) from e
    return parse_config(data, source=str(p))


def sample_config() -> str:
    return resources.files("haechi").joinpath("data/haechi.sample.yaml").read_text("utf-8")
