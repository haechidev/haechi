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
PYTHONWARNDEFAULTENCODING=1 uv run pytest   # as CI runs them: text I/O must name its encoding
uv run ruff check .           # lint
uv run ruff format .          # format
uv run haechi --help          # try the CLI
```

### Website and documentation

[haechi.dev](https://haechi.dev) is one GitHub Pages site with four parts:

| URL | Source |
|---|---|
| `/`, `/ko/` | `website/`: hand-written HTML and one CSS file. No framework, no build step, no external fonts, CDNs, analytics or trackers. |
| `/docs/` | `docs/en`, built by [Zensical](https://zensical.org) with `zensical.toml` |
| `/ko/docs/` | `docs/ko`, built with `zensical.ko.toml` (Zensical builds one language per project) |
| `/llms.txt`, `/llms-full.txt` | generated from the docs by `scripts/build_site.py` |

Build, check and preview everything at http://127.0.0.1:8000/:

```bash
uv run --only-group docs python scripts/build_site.py --build --serve
uv run --no-project python scripts/build_site.py --check   # quick source check, no build
```

`--build` writes to a new temporary directory and prints its path. To choose the directory,
pass `--out DIR`; it must be empty or absent, because the script never deletes files.

The build fails on Zensical warnings and broken links in the docs, on broken links, anchors or
asset paths in the landing pages, on pages missing from either nav, and on a landing page over
100 KB including what it loads. When you add a docs page, add it to `docs/en` and `docs/ko`
and to the `nav` of both configs.

The Open Graph images (`website/assets/og.png`, `og-ko.png`) are screenshots of
`scripts/og/og.html` at 1200×630; see the comment at the top of that file.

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
