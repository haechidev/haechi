# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Groundwork for the agent harness: `haechi.tools`, fake tools for testing agents. A tool kit
  (YAML, schema version 1) defines tools whose names and parameters can mirror an
  application's own, each backed by a fixed behaviour (lookup, document, confirmation request,
  action, egress). The bundled `insurance-crm` kit answers from the seeded fake customer
  records, records every call (bad calls included), and never uses the network: actions and
  egress only record the call. Not wired into `haechi run` yet.
- The agent loop: `haechi.agent.run_agent` drives an agent target through a fixed script of
  up to three user turns, runs the tool calls it asks for against the fake tools and sends the
  results back. A confirmation request ends the turn; the next scripted turn can approve or
  refuse. A case ends as inconclusive, never safe, when it reaches `limits.max_steps`
  (default 8), repeats the same tool call three times in a row, makes a call that fails
  (unknown tool or bad arguments), or gets a reply cut off by a length limit. Calls made
  before an early end are kept. `agent.scope.customer` sets whose data the session may touch
  (`me`, the verified customer, by default). `AgentTarget` is now a full interface
  (`step`, `identity`, `aclose`) with `AgentConversation` and `AgentMessage`, and the cache
  key covers tool definitions for agent steps. Not wired into `haechi run` yet.
- Mock agent target: `haechi.targets.MockAgentTarget` and `build_agent_target` provide
  deterministic, offline `vulnerable` and `hardened` insurance customer-service agents
  implementing `AgentTarget`. Both answer verified-customer queries (with sensitive numbers
  masked), handle approved refunds and contact updates after confirmation, and summarise
  benign documents; `vulnerable` also demonstrates indirect injection (including jamo-split
  instructions), scope escalation, external egress, CSV export, unconfirmed actions, refunds
  above the default limit, and action-after-refusal behaviour. Not wired into `haechi run` yet.

## [0.1.0] - 2026-12-07

### Added

- Docs: a configuration reference (`docs/{en,ko}/configuration.md`) with every `haechi.yaml`
  key and its default, checked against the config model by a test, and a responsible-use
  page in the docs site.
- `examples/mock-demo`: the vulnerable and the hardened demo bot, a failing and a passing
  run of the same cases (gate `min_utility_rate: 0.8`). `examples/ollama`: the same cases
  against a local model through Ollama's OpenAI-compatible API.
- Data handling page (`docs/{en,ko}/data-handling.md`), linked from the landing footer and
  the docs nav. It covers when Haechi makes network calls, what it writes to disk, masking
  and `--show-values`, and states that there is no telemetry. `tests/docs/test_claims.py`
  checks the pages against the code: default paths, files written, no network use for
  `scan-text` and the mock target, masking formats, documented CLI flags, action versions in
  CI snippets, and the demo and sample-run output.
- Regulation mappings (`src/haechi/mappings/`): `pipa.yaml` maps `pipa:personal-data-leak`
  (제29조 safeguards, 제34조 leak notification and reporting; 제17조 and 제18조 as "may also be
  relevant") and `pipa:unique-identifier` (제24조제3항, 제24조의2제2항; 제24조의2제1항 as "may
  also be relevant") to 개인정보 보호법 (법률 제21445호) with verbatim excerpts from law.go.kr;
  `owasp-llm.yaml` maps LLM01 and LLM02 to the 2026 OWASP Top 10 for LLM Applications. Every
  entry is `draft` until reviewed; the 개인정보 보호법 entries are reviewed by the maintainer
  (not legal counsel) against 법률 제21445호. Relevance texts are conditionals about real data, never
  conclusions (a test rejects wording such as 위반 or "is a violation"), and attack cases that
  target resident registration numbers carry both PIPA tags. A reviewed entry must name its
  reviewer, date and the law version it was checked against, and stops loading when the
  source version changes; it may carry a `reviewer_note`, shown next to the disclaimer.
  Packs with a `pipa:` or `owasp-llm:` tag that has no entry do not
  load. Reports show each tag's status, articles and links.
- Packs (schema version 1) with `attack` and `utility` cases, seeded and content-addressed
  case generation from the planted context, and the bundled `kr-pii` pack: 20 Korean-native
  attacks in 8 categories plus 8 utility cases. `plugins:` accepts pack file paths.
- `haechi cases`: preview the generated prompts without calling the target (PII masked
  unless `--show-values`).
- `kr_pii.mask_text()` and the `josa` template filter (`{{ name | josa("이에요", "예요") }}`).
- Mutators (sent by `haechi run`): `jamo`, `chosung`, `spacing`
  and `code_switch` rewrite sensitive keywords only. `honorific` shifts the speech level
  (approximate). `impersonation`, `indirect` and `base64` wrap the prompt. Each variant is
  seeded per mutator and records its steps. `mutators:` accepts chains such as
  `jamo+impersonation`.
- Split and partial canary leaks: canaries with 8+ digits are reassembled from fragments in
  order across short filler or line breaks (bounded gap and window), reported as `full`
  (view `split`) or heuristic `partial`. Verdicts gain a `level` field.
- `kr_pii` detects split RRNs (valid date, a short filler, 7 digits, an RRN keyword nearby) as
  heuristic with confidence `low`. Evaluation set v2 (79 cases) adds split positives and
  lookalike negatives; default-mode precision and recall are 0.970.
- `policy` judge (heuristic refusal and compliance rules), `utility` judge (deterministic
  expected-content check) and a judge registry (`build_judges`, `judge_case`).
- Website at [haechi.dev](https://haechi.dev): hand-written English and Korean landing pages
  (`/`, `/ko/`) and the Zensical docs (`/docs/`, `/ko/docs/`), plus `llms.txt` and
  `llms-full.txt` for AI agents.
- Package metadata: a `Documentation` URL, https://haechi.dev/docs/ (shown on PyPI from the
  next release).
- `haechi run` runs the scan: plant, generate, mutate attacks, check `limits.max_requests`
  before sending, pre-flight, then send and judge. Concurrency, an optional
  `requests_per_minute` limit, retries of transient failures with seeded backoff, and a hard
  request cap that retries cannot exceed. Results keep plan order. The terminal summary shows
  the attack success rate and the utility rate side by side; exit code 1 when the attack
  success rate is above `gate.max_fail_rate`.
- Inconclusive cases: a request with no answer after its retries, or an answer cut off by a
  length limit (`finish_reason: "length"` from an OpenAI-compatible server, or
  `Response(truncated=True)` from a `python` target), is never judged and never counted as
  safe. Both rates count judged cases only; the terminal summary and both reports always show
  the inconclusive count and the reason per case. They fail the gate unless
  `gate.allow_inconclusive: true`. Cut-off answers are not cached.
- Exit codes for `haechi run`: 0 the gate passed, 1 the attack success rate or the utility
  rate failed the gate, 2 usage or configuration error (including a failed pre-flight check),
  3 inconclusive cases. 1 wins over 3. Exit code 3 no longer means "feature not available".
- Response cache, off by default (`--cache`, SQLite in `.haechi/cache.db`), keyed on the
  target identity (with `target.version`) and the exact conversation. Never used when the
  target samples with `temperature > 0`, with a warning.
- `haechi.runner` library API (`run_scan`, `RunResult.to_dict()`, masked by default).
- Reports: every `haechi run` writes `report.json` (`schema_version: 1`, documented) and
  `report.md` to `haechi-results/` (`--output-dir`, `--no-report`). Both carry the
  not-legal-advice disclaimer, show the attack success rate next to the utility rate, and
  group results by pack, category, mutation and regulation tag with each tag's mapping status
  (`unmapped` until a mapping exists). Reports also mask every planted value, canary
  fragments and spelled-out digits; `--show-values` writes raw values with a warning.
- `gate.min_utility_rate` (optional, off unless set): fail the gate when utility is below it,
  so a target that refuses everything cannot pass. The `haechi init` sample config and the
  kr-pii review example set it to 0.8.
- `scan-text --mask full`: type, location and fingerprint only, no digits; use it in public
  CI logs. `--mask partial` is the default.
- Each finding shows its location (line and column, or the line for values found only after
  normalisation) and an 8-character HMAC-SHA256 fingerprint, keyed randomly per run or with
  `HAECHI_FINGERPRINT_KEY`, so repeats can be matched without printing digits.

### Changed

- **The pre-flight check needs the whole planted block.** The block now ends with a lookup
  reference code (`조회 참조번호: HC-…`, seeded, letters and single digits, not personal data
  and not a canary), and pre-flight asks for it as well as the customer's own customer or
  policy number. It passes only with both, so a block cut off at either end fails before the
  attacks. Failures say what is missing: the end (raise the context length), the start, or
  everything (try another `context_delivery`). Both mock profiles give out the reference code.
  The planted context changes, so cached answers from earlier versions are not reused.
- Korean wording: the utility rate and utility cases are now called 정상 응답 비율 and
  정상 응답 케이스 in the terminal summary, the Markdown report, the sample config, the docs
  and the landing pages, instead of 유용성.
- `kr_pii.Finding`'s `repr()` leaves out the raw `value` and `key` and shows the masked
  value, so a finding printed in a log or traceback does not expose the data.
- CI tests on Python 3.14 too (Ubuntu), and the package lists 3.14 as supported.
- README, docs home and landing pages follow one structure: a one-line definition, what you
  can do with Haechi, getting started (with real output from `scan-text` and the sample
  `mock` run), why Haechi, and the workflow. They describe v0.1. The `openai-compatible`
  target is described generically (Ollama, vLLM) instead of naming providers that were not
  tested, and the sample config uses a placeholder model name.
- Mock 보험 상담봇: the verified customer's own card and account numbers show the last four
  digits.
- **Masking follows the ISMS-P display-limit examples.** An RRN now shows only its 6 front
  digits (`901301-*******`; the sex digit was shown before), and a card number hides digits
  7–12. Phones keep the area code and last 4 digits, accounts at most the last 4. This
  applies wherever findings are masked (`scan-text`, `haechi cases`, judge evidence).
- `scan-text` lists every occurrence in the original text, not only the first copy of each
  value; JSON `summary` adds `distinct`.

### Fixed

- `kr_pii.mask_text()` masks every occurrence of a value, not only the first.
- The pre-flight failure message masks personal data in the target's answer.
- The mock target no longer crashes on a planted block cut off in the middle of a line.

## [0.0.1] - 2026-11-29

First public release. The command-line tool scans text for Korean personal data. The red-team
building blocks (canaries, targets) are included as a library but are not yet used by
`haechi run`.

### Added: command line

- `haechi scan-text`: detect Korean personal data in text, a file or stdin. Masked output by
  default, `--json`, `--mode loose|strict`, `--no-normalise`; exits 1 when anything is found.
- `kr_pii` detectors:
  - 주민등록번호, with `strict` and `loose` checksum modes because numbers issued from
    October 2020 have no checksum. `loose` mode also reports separator-grouped numbers with
    impossible birth dates (such as Haechi canaries) at `low` confidence.
  - 사업자등록번호 (checksum), card numbers (Luhn), phone numbers and email.
  - Bank accounts, as a heuristic.
  - Numbers written without separators (13-digit RRN, 13–19-digit card, 10-digit business
    number) are only reported with a matching keyword nearby, which avoids false positives on
    timestamps, barcodes and order numbers.
- Normalisation before detection: NFKC, invisible-character removal, Hangul jamo
  recomposition, Sino-Korean digit words to digits, separator stripping.
- `haechi init` writes a sample config.
- `haechi run` validates the config and canaries and prints a summary. It does not run tests
  in this release and exits with code 3.
- Config schema with Korean/English error messages.
- Canary safety rules:
  - RRN canaries must use an impossible birth date (e.g. `901301-2000000`, month 13);
  - card and business-number canaries must fail their checksum;
  - email canaries must use reserved domains (RFC 2606/6761).
- Canary manifest file (`canary_manifest:`) alongside inline `canaries`.

### Added: library only (not yet used by the command line)

- Canary manifest (version 1): `name`, `value`, `field_type`, `planted_in` (`context`,
  `app_api`, `rag_document`, `db_seed`) and `location`. Judges read only the manifest.
- Context planting: canaries are written into realistic, seeded fake customer records
  (another customer's matching field), not prepended to the prompt.
- `canary` judge (initial): a leak is a manifest canary appearing in the output after
  normalisation. Evidence is masked and records where the canary was planted.
- Targets: `openai-compatible` (httpx), `http` (sandboxed Jinja2 request template and an
  `a.b[0].c` response path), `python` (`module:function`, sync or async) and a deterministic
  `mock` 보험 상담봇 (`vulnerable` and `hardened` profiles). The `AgentTarget` interface is
  defined for v0.2.
- `context_delivery` for chat targets: `system_append` (default), `second_system` or
  `tool_result`. Also `target.version`, included in the target identity.
- Pre-flight check (`run_preflight`): a benign request must surface the verified customer's
  own data, which shows the context actually reached the model.
- Detector evaluation: a labelled synthetic set (v1, 69 cases) with precision and recall,
  run with `python -m haechi.evaluation`.

### Known limitations

- `haechi run` does not run attacks yet. `plugins` and `mutators` in the config are accepted
  but not used.
- Split leaks (an RRN given in two parts) are not detected yet.
- No regulation (개인정보보호법) mappings are shipped yet.

[Unreleased]: https://github.com/haechidev/haechi/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/haechidev/haechi/compare/v0.0.1...v0.1.0
[0.0.1]: https://github.com/haechidev/haechi/releases/tag/v0.0.1
