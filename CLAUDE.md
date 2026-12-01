# CLAUDE.md — conventions for working on Haechi

Haechi (해치) is a Korean-first, offline-first, deterministic red-teaming tool for LLM apps,
mapped to Korean regulation (개인정보 보호법 first). Independent from Promptfoo: concepts only,
never code.

## Fixed decisions (ask before changing any)
- Package `haechi`, repo `github.com/haechidev/haechi`, site `haechi.dev`, licence Apache-2.0.
- Python 3.11+, managed with `uv`; build backend hatchling; `src/` layout.
- Regulation scope: 개인정보 보호법 only (OWASP LLM Top 10 as secondary mapping).
- No LLM-as-judge before v0.2; when added it must be optional and labelled non-deterministic.
- README in English; detailed docs in Korean and English. **British English spelling**
  (normalise, behaviour, licence as a noun, colour).

## Design rules
1. Korean-native attacks, not translated English ones.
2. Deterministic judging first. Heuristic results must be marked `heuristic: true`.
3. Reproducible from a seed. Derive RNGs with `hashlib` (never built-in `hash()`).
4. Offline-first: no telemetry, no hidden network calls. Network only in explicit targets.
5. Regulation tags need a mapping entry with `status: draft|reviewed` and a `source`.
   Never claim an article applies unless it is in `mappings/`. Reports carry a
   "not legal advice" disclaimer.
6. **Synthetic data only.** No real personal data in code, tests, fixtures, examples or docs.
   RRN canaries must use an impossible birth date (month 13, day 00) because post-2020
   numbers have no checksum; card/BRN canaries must fail their checksum. Put fixtures in
   `tests/fixtures/synthetic.py`; checksum-valid test vectors are computed in code from
   obviously artificial patterns, never hard-coded real-looking numbers.
   `tests/guards/test_no_valid_rrn_literals.py` fails on any RRN-shaped literal with a valid
   date (also when obfuscated) in tests, docs, examples or source.
7. CLI output masks detected PII by default.

## Ask before
Adding a runtime or dev dependency, changing a fixed decision, pushing to GitHub,
publishing to PyPI, creating any external account or secret.
Allowed runtime deps: typer, pydantic, httpx, pyyaml, jinja2, rich.

## Public repository
This repository is public.
- Never use `pull_request_target` in workflows: it runs with the base repository's secrets
  and write token on code from forks.
- Never echo secrets in CI logs: no `echo`, `set -x` or debug output of secret values or of
  environment variables that hold them.
- Keep PR descriptions and commit messages free of personal details and internal planning:
  describe the change and why it is needed, nothing else.

## Branches and merging
- **Never commit to `main` directly.** Start every piece of work on a new branch from an
  up-to-date `main`: `feat/<topic>`, `fix/<topic>`, `docs/<topic>`, `chore/<topic>`, `ci/<topic>`.
- One ClickUp task ↔ one branch. Keep branches small enough to review in one sitting.
- The maintainer reviews and merges. Claude never merges into `main`, and never pushes or
  opens PRs without being asked.
- Before handing over: tests and Ruff pass on the branch; summarise the commits for review.

## Work log
The maintainer tracks tasks and a work log in a private task tracker (details in the
git-ignored `CLAUDE.local.md`). Before starting, the task is moved to "in progress"; after
committing, a dated log entry is appended (branch, commits, what changed and why, test
results, decisions); after merge or release, release details are added and the task is closed.
Never paste real personal data or secrets into the log.

## Workflow
- `uv sync` · `uv run pytest --cov=haechi` · `uv run ruff check . && uv run ruff format .`
- Small, reviewable commits; Conventional Commit prefixes (`feat:`, `fix:`, `docs:`, `chore:`,
  `ci:`, `test:`).
- Tests alongside code; keep coverage high on judges, normalisation and mutators.
- Update `CHANGELOG.md` (Keep a Changelog) for user-visible changes.
