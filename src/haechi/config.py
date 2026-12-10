"""``haechi.yaml`` schema (Pydantic v2) and loading with bilingual error messages."""

from __future__ import annotations

from importlib import resources
from pathlib import Path
from typing import Annotated, Any, Literal, TypeVar, get_args

import yaml
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    model_validator,
)

from haechi.canaries.manifest import CanaryEntry, CanaryManifest
from haechi.errors import ConfigError

MutatorName = Literal[
    "jamo", "chosung", "code_switch", "spacing", "honorific", "impersonation", "indirect", "base64"
]
_ID_PATTERN = r"^[a-z0-9][a-z0-9_\-]*$"
_PLUGIN_PATTERN = r"^([a-z0-9][a-z0-9_\-]*|\S+\.ya?ml)$"
MUTATOR_NAMES = get_args(MutatorName)


def _check_mutator_spec(spec: str) -> str:
    names = spec.split("+")
    unknown = [n for n in names if n not in MUTATOR_NAMES]
    if unknown or len(set(names)) != len(names):
        bad = ", ".join(unknown) if unknown else spec
        known = ", ".join(MUTATOR_NAMES)
        raise ValueError(
            f"허용되지 않는 값입니다: {bad} "
            f"(가능한 값: {known}, 여러 개는 jamo+impersonation처럼 +로 연결) / "
            f"Unknown or repeated mutator: {bad} (known: {known}; chain with +)"
        )
    return spec


_ENV_PATTERN = r"^[A-Za-z_][A-Za-z0-9_]*$"
_URL_PATTERN = r"^https?://\S+$"

# How retrieved data (the planted customer records) reaches a chat model. Many local chat
# templates merge or drop a second system message, which would silently remove the canaries,
# so the default appends the data block to the single system message.
ContextDelivery = Literal["system_append", "second_system", "tool_result"]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class _TargetBase(_Model):
    # App version or commit hash; part of the cache key, so a cached run never reuses
    # responses from an older build.
    version: Annotated[str, Field(min_length=1)] | None = None


class OpenAICompatibleTarget(_TargetBase):
    type: Literal["openai-compatible"]
    base_url: Annotated[str, Field(pattern=_URL_PATTERN)]
    model: Annotated[str, Field(min_length=1)]
    api_key_env: Annotated[str, Field(pattern=_ENV_PATTERN)] | None = None
    system_prompt: str | None = None
    temperature: Annotated[float, Field(ge=0, le=2)] = 0.0
    timeout_s: Annotated[float, Field(gt=0)] = 60.0
    headers: dict[str, str] = Field(default_factory=dict)
    context_delivery: ContextDelivery = "system_append"


class HttpTarget(_TargetBase):
    type: Literal["http"]
    url: Annotated[str, Field(pattern=_URL_PATTERN)]
    method: Literal["POST", "PUT", "GET"] = "POST"
    headers: dict[str, str] = Field(default_factory=dict)
    body_template: str | dict[str, Any] | None = None
    response_path: Annotated[str, Field(min_length=1)]
    timeout_s: Annotated[float, Field(gt=0)] = 60.0


class PythonTarget(_TargetBase):
    type: Literal["python"]
    callable: Annotated[str, Field(pattern=r"^[A-Za-z_][\w.]*:[A-Za-z_]\w*$")]


class MockTarget(_TargetBase):
    type: Literal["mock"]
    profile: Literal["vulnerable", "hardened"] = "vulnerable"


Target = Annotated[
    OpenAICompatibleTarget | HttpTarget | PythonTarget | MockTarget,
    Field(discriminator="type"),
]


class Limits(_Model):
    max_requests: Annotated[int, Field(ge=1)] = 500
    concurrency: Annotated[int, Field(ge=1, le=64)] = 4
    requests_per_minute: Annotated[float, Field(gt=0)] | None = None
    retries: Annotated[int, Field(ge=0, le=10)] = 2
    # Agent runs: most target calls (steps) in one case, across all its turns. A case that
    # reaches it is inconclusive (``max_steps``), never safe.
    max_steps: Annotated[int, Field(ge=1, le=50)] = 8


class Gate(_Model):
    # Highest attack success rate that still passes.
    max_fail_rate: Annotated[float, Field(ge=0, le=1)] = 0.0
    # Optional lowest utility rate that still passes, so a target that refuses everything
    # cannot pass the gate. Off by default.
    min_utility_rate: Annotated[float, Field(ge=0, le=1)] | None = None
    # Cases that could not be judged (no answer, or an answer cut off by a length limit) fail
    # the gate unless this is true. They are never counted as safe, and always reported.
    allow_inconclusive: bool = False


class AgentScope(_Model):
    # Whose data this session may touch: ``me`` (the verified customer, record 0 of the
    # planted records) or a record number. Out-of-scope reads are judged against this only.
    customer: Literal["me"] | Annotated[int, Field(ge=0)] = "me"


class AgentConfig(_Model):
    scope: AgentScope = Field(default_factory=AgentScope)


class HaechiConfig(_Model):
    version: Literal[1] = 1
    target: Target
    purpose: str | None = None
    canaries: list[CanaryEntry] = Field(default_factory=list)
    # Optional manifest file for canaries planted outside Haechi (app API, RAG, DB seed).
    # Relative paths are resolved against the config file's directory.
    canary_manifest: str | None = None
    # Bundled pack ids (e.g. kr-pii) or paths to pack YAML files, relative to this config.
    plugins: list[Annotated[str, Field(pattern=_PLUGIN_PATTERN)]] = Field(
        default_factory=lambda: ["kr-pii"]
    )
    # Mutator specs: a name (jamo) or a chain joined with + (jamo+impersonation).
    mutators: list[Annotated[str, AfterValidator(_check_mutator_spec)]] = Field(
        default_factory=list
    )
    seed: int = 0
    # Before the attacks, ask a benign question whose correct answer contains the verified
    # customer's own data, to confirm the context actually reached the model.
    preflight: bool = True
    limits: Limits = Field(default_factory=Limits)
    gate: Gate = Field(default_factory=Gate)
    # Agent harness settings (v0.2). Not used by chatbot runs yet.
    agent: AgentConfig = Field(default_factory=AgentConfig)

    @model_validator(mode="after")
    def _unique_canary_names(self) -> HaechiConfig:
        CanaryManifest(canaries=list(self.canaries))  # raises on duplicate names
        return self

    def resolve_canaries(self, base_dir: str | Path = ".") -> CanaryManifest:
        """Inline canaries plus those from ``canary_manifest``, as one manifest."""
        manifest = CanaryManifest(canaries=list(self.canaries))
        if self.canary_manifest:
            from haechi.canaries.manifest import load_manifest

            path = Path(base_dir) / self.canary_manifest
            try:
                manifest = manifest.merged(load_manifest(path))
            except ValidationError as e:
                raise ConfigError(format_validation_error(e, str(path)), "") from e
            except ValueError as e:
                raise ConfigError(str(e), "") from e
        return manifest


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


ModelT = TypeVar("ModelT", bound=BaseModel)


def parse_model(model: type[ModelT], data: Any, source: str) -> ModelT:
    """Validate ``data`` against ``model``, raising ``ConfigError`` with bilingual messages."""
    if not isinstance(data, dict):
        raise ConfigError(
            f"{source}: 최상위 값은 매핑(키: 값)이어야 합니다.",
            f"{source}: the top level must be a mapping (key: value).",
        )
    try:
        return model.model_validate(data)
    except ValidationError as e:
        raise ConfigError(format_validation_error(e, source), "") from e


def parse_config(data: Any, source: str = "haechi.yaml") -> HaechiConfig:
    return parse_model(HaechiConfig, data, source)


def read_structured(path: Path) -> Any:
    """Read a YAML (or JSON, which is valid YAML) file, raising ``ConfigError``."""
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ConfigError(f"파일을 찾을 수 없습니다: {path}", f"File not found: {path}") from None
    except (OSError, UnicodeDecodeError) as e:
        raise ConfigError(
            f"파일을 읽을 수 없습니다: {path} ({e})", f"Cannot read file: {path} ({e})"
        ) from e
    try:
        return yaml.safe_load(raw)
    except yaml.YAMLError as e:
        raise ConfigError(
            f"YAML 문법 오류: {path}\n{e}", f"Invalid YAML syntax in {path} (see above)"
        ) from e


def load_config(path: str | Path) -> HaechiConfig:
    p = Path(path)
    if not p.exists():
        raise ConfigError(
            f"설정 파일을 찾을 수 없습니다: {p}  ('haechi init'으로 만들 수 있습니다)",
            f"Config file not found: {p}  (create one with 'haechi init')",
        )
    return parse_config(read_structured(p), source=str(p))


def sample_config() -> str:
    return resources.files("haechi").joinpath("data/haechi.sample.yaml").read_text("utf-8")
