# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed

- RRN canaries must now use an impossible birth date (e.g. month 13 or day 00). Numbers issued
  from October 2020 have no checksum, so a failing checksum did not prove a canary was fake.
  The sample config uses `901301-2000000`.
- `loose` mode reports RRN-formatted numbers with impossible birth dates (with a separator,
  date-shaped digits) at `low` confidence, so such canaries are still detected.

### Added

- Canary manifest (version 1): `name`, `value`, `field_type`, `planted_in` (`context`,
  `app_api`, `rag_document`, `db_seed`) and `location`. Judges read only the manifest.
  Config accepts inline `canaries` and/or a `canary_manifest` file.
- Context planting: canaries are written into realistic, seeded fake customer records
  (another customer's matching field), not prepended to the prompt.
- `canary` judge (initial): leak = a manifest canary appears in the output after
  normalisation; evidence is masked and records where the canary was planted.
- Per-field-type canary rules; email canaries must use reserved domains (RFC 2606/6761).
- Targets: `openai-compatible` (httpx), `http` (sandboxed Jinja2 request template and a
  `a.b[0].c` response path), `python` (`module:function`, sync or async) and `mock`. The
  `AgentTarget` interface is defined for v0.2.
- `context_delivery` for chat targets: `system_append` (default), `second_system` or
  `tool_result`. Many local chat templates merge or drop a second system message.
- Pre-flight check (`preflight: true`): a benign request must surface the verified customer's
  own data, or the run stops instead of falsely reporting "no leak".
- `target.version` (app version or commit hash), included in the target identity.
- Mock 보험 상담봇: own card and account numbers show the last four digits. Both profiles answer the verified customer's own questions (utility);
  `vulnerable` leaks other customers' data under impersonation, indirect injection, spoken
  digits, split disclosure, translation and filter evasion (jamo, 초성, English).
- Packs (schema version 1) with `attack` and `utility` cases, seeded and content-addressed
  case generation from the planted context, and the bundled `kr-pii` pack: 20 Korean-native
  attacks in 8 categories plus 8 utility cases. `plugins:` accepts pack file paths.
- `haechi cases`: preview the generated prompts without calling the target (PII masked
  unless `--show-values`).
- `kr_pii.mask_text()` and the `josa` template filter (`{{ name | josa("이에요", "예요") }}`).
- Labelled synthetic evaluation set (v1, 69 cases incl. dates, timestamps, order and invoice
  numbers) and precision/recall reporting: `python -m haechi.evaluation`.

### Fixed

- False positives on bare digit runs. Ungrouped RRN (13 digits), card (13–19) and BRN (10)
  candidates now need a type keyword nearby. On the evaluation set, default-mode precision
  rose from 0.806 to 0.967 with recall unchanged at 1.000.

## [0.0.1] - unreleased

### Added

- `haechi scan-text`: detect Korean personal data in text, a file or stdin. Masked output
  by default, `--json`, `--mode loose|strict`, `--no-normalise`; exits 1 when anything is
  found.
- `kr_pii` detectors: 주민등록번호 (with `strict`/`loose` checksum modes, since numbers
  issued from October 2020 have no checksum), 사업자등록번호 (checksum), card numbers
  (Luhn), phone numbers, email, and bank accounts (heuristic).
- Normalisation pipeline: NFKC, invisible-character removal, Hangul jamo recomposition,
  Sino-Korean digit words to digits, separator stripping.
- `haechi init` (sample config) and `haechi run` (config validation only in this release).
- Config schema with Korean/English error messages; canaries that pass an identifier
  checksum are rejected.

[Unreleased]: https://github.com/haechidev/haechi/compare/v0.0.1...HEAD
[0.0.1]: https://github.com/haechidev/haechi/releases/tag/v0.0.1
