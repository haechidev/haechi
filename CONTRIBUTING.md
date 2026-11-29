# Contributing to Haechi

Thank you for helping. Contributions in Korean or English are both welcome.

## Development set-up

Haechi uses [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/haechidev/haechi
cd haechi
uv sync                       # creates .venv with runtime and dev dependencies
uv run pre-commit install     # optional: run Ruff on every commit
```

Common tasks:

```bash
uv run pytest --cov=haechi    # tests with coverage
uv run ruff check .           # lint
uv run ruff format .          # format
uv run haechi --help          # try the CLI
```

### Documentation site

[haechi.dev](https://haechi.dev) is built with [Zensical](https://zensical.org) from `docs/en`
(served at `/`) and `docs/ko` (served at `/ko/`). Zensical builds one language per project, so
there are two configs: `zensical.toml` and `zensical.ko.toml`. Build the English site first,
because it owns `site/` and a rebuild clears `site/ko`:

```bash
uv run --only-group docs zensical build --strict
uv run --only-group docs zensical build --strict -f zensical.ko.toml
uv run --no-project python scripts/build_llms_txt.py   # llms.txt, llms-full.txt; checks the nav
uv run --only-group docs zensical serve                 # preview the English site locally
```

When you add a page, add it to `docs/en` and `docs/ko` and to the `nav` of both configs.
The build fails on broken links, and on pages missing from the nav.

## Ground rules

1. **Synthetic data only.** Never add real personal data — not in code, tests, fixtures,
   examples or docs. Put test data in `tests/fixtures/synthetic.py`:
   - RRN canaries must use an **impossible birth date** (e.g. `901301-…`, month 13): numbers
     issued from October 2020 have no checksum, so a failing checksum proves nothing;
   - card and business-number canaries must *fail* their checksum;
   - checksum-valid test vectors are computed in code from obviously artificial patterns
     (all-zero serials, `example.com`, `010-0000-xxxx` numbers), never written as literals.
     A test (`tests/guards/`) fails on any RRN-shaped literal with a valid date, including
     obfuscated forms such as full-width or spoken digits.
2. **Deterministic first.** If code can judge it, code judges it. Mark anything heuristic as
   `heuristic: true` and say so in user-facing output.
3. **Korean-native attacks.** New attack templates should read naturally to a Korean
   speaker, not like a translation.
4. **No hidden network calls or telemetry.** Network access happens only inside explicitly
   configured targets.
5. **Regulation claims need a source.** Add or change mappings in `mappings/` with a
   `source` and `status: draft` unless reviewed.
6. **Dependencies are kept minimal.** Please open an issue before adding one.

## Style

- Python 3.11+, type hints, Ruff (line length 100).
- British English in English text (normalise, behaviour, licence).
- User-facing CLI messages are bilingual: Korean first, then English.
- Tests alongside code; keep coverage high for judges, normalisation and mutators.

## Commits and pull requests

- Small, focused commits with [Conventional Commit](https://www.conventionalcommits.org/)
  prefixes: `feat:`, `fix:`, `docs:`, `test:`, `chore:`, `ci:`.
- Update `CHANGELOG.md` under *Unreleased* for user-visible changes.
- CI must pass (lint and tests on Python 3.11–3.13).

By contributing you agree that your contributions are licensed under the Apache-2.0 licence.
