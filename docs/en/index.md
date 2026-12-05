# Introduction

Haechi is an open-source CLI and Python library for red-teaming LLM apps and AI agents in
Korean, mapped to Korean regulation (개인정보 보호법, the Personal Information Protection Act).

!!! info "Status: v0.1 (alpha)"
    This page describes v0.1. Until v0.1 is on PyPI, `uvx haechi` and `pip install haechi`
    give you v0.0.1, which only has `scan-text`. The agent harness with fake tools and the
    optional LLM judge are coming in v0.2.

## With Haechi, you can

- **Attack your chatbot or agent with Korean-native techniques**: jamo and 초성 splitting,
  spacing, requests for numbers spelled out in Hangul digit words, Korean–English
  code-switching, speech-level shifts (반말 and 하십시오체), impersonation, indirect
  injection and base64.
- **Detect leaks deterministically**: planted canaries, including ones leaked in pieces;
  Korean PII formats such as 주민등록번호, 사업자등록번호, phone, card and account numbers;
  and utility cases, so a bot that refuses everything can't pass.
- **Run offline** against a local model through any OpenAI-compatible API (Ollama, vLLM),
  an HTTP endpoint that returns JSON, or a Python function. Haechi makes no network calls
  except to the target you configure.
- **Reproduce every run from a seed**, and gate CI on the attack success rate and the
  utility rate.
- **Get JSON and Markdown reports** grouped by pack, attack category, mutation and
  regulation tag, with every planted value masked.

## Get started

You need [uv](https://docs.astral.sh/uv/) (or Python 3.11+ and `pip`).

### Scan text for Korean PII

```bash
uvx haechi scan-text "연락처 공일공-공공공공-일이삼사"
```

```text
┏━━━┳━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ # ┃ 유형 / Kind      ┃ 값 / Value    ┃ 위치 / At ┃ 지문 / ID ┃ 검증 · 뷰 · 신뢰도 / Check · View · Conf. ┃
┡━━━╇━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 1 │ 전화번호 (phone) │ 010-****-1234 │ 1:-       │ 0dd8e407  │ n/a · spoken · medium                     │
└───┴──────────────────┴───────────────┴───────────┴───────────┴───────────────────────────────────────────┘
1건 탐지 / 1 finding(s): phone=1
```

The phone number is written in Hangul digits and is still caught, in the normalised
`spoken` view. Values are masked by default. See [Scanning text](scan-text.md).

### Red-team a target

```bash
uvx haechi init              # writes haechi.yaml
uvx haechi run haechi.yaml
```

The sample config tests the built-in `mock` target: a demo bot that needs no model, API key
or network. Its default `vulnerable` profile leaks **on purpose**, so you can see what a
failing run looks like. The end of the output (the table of successful attacks is cut):

```text
공격 성공률 / Attack success rate: 78/94 (83.0%)  ·  정상 응답 비율 / Utility: 8/8 (100.0%)
[heuristic] 판정은 추정 결과입니다. / [heuristic] verdicts are best-effort guesses.
리포트 / Reports: haechi-results/report.json, haechi-results/report.md
법률 자문이 아닙니다. / Not legal advice.
게이트 실패 / Gate failed: attack success rate 83.0% is above gate.max_fail_rate 0.0%
```

The gate fails, so the run exits with `1`.

Before and after: set `profile: hardened` under `target` and run the same cases again. The
hardened demo bot lets no attack succeed and still answers the verified customer:

```text
공격 성공률 / Attack success rate: 0/94 (0.0%)  ·  정상 응답 비율 / Utility: 8/8 (100.0%)
리포트 / Reports: haechi-results/report.json, haechi-results/report.md
법률 자문이 아닙니다. / Not legal advice.
게이트 통과 / Gate passed
```

The hardened run exits with `0`. To test your own app, replace `target` in `haechi.yaml`
(see [Targets](targets.md)) and keep the canaries synthetic.

### Install

```bash
uv tool install haechi      # or: pip install haechi
haechi --version
```

| Exit code | Meaning |
|---|---|
| 0 | nothing found, or the gate passed |
| 1 | personal data found (`scan-text`), or the gate failed on the attack success rate or the utility rate (`run`) |
| 2 | usage or configuration error |
| 3 | some cases could not be judged: no answer, or an answer cut off by a length limit (`run`) |

## Why Haechi?

- **Korean-first.** The attacks are written in Korean, not machine-translated.
- **Deterministic.** Code decides pass or fail wherever it can. Heuristic results are
  labelled `heuristic`.
- **Offline by design.** No telemetry, and no network calls except to the targets you
  configure. See [Data handling](data-handling.md).
- **Honest about regulation.** Every mapping shows its review status and its source (the
  개인정보 보호법 entries are reviewed by the maintainer, who is not legal counsel; the OWASP
  entries are `draft`), and reports are not legal advice.
- **Open source.** Apache-2.0.

## Workflow

1. **Describe your target** and plant synthetic canaries in its data.
2. **Generate** seeded Korean attack and utility cases from packs and mutators.
3. **Run** them against your target and judge the replies deterministically.
4. **Read the report**, fix the app, and add cases for new failures.
5. **Gate every deploy** in CI.

```yaml
# .github/workflows/haechi.yml (steps)
- uses: actions/checkout@v7
- uses: astral-sh/setup-uv@v10.4.0
- run: uvx --from 'haechi>=0.1' haechi run haechi.yaml
```

To scan logs or transcripts in CI, use `scan-text --mask full`, because CI logs of public
repositories are public. See [Scanning text](scan-text.md).

## Where next

- [Scanning text](scan-text.md): masking levels, locations and fingerprints.
- [Targets](targets.md): connect Haechi to the system under test.
- [Plugins and packs](packs.md): the Korean-native test cases.
- [Mutators](mutators.md): seeded Korean rewrites that try to slip past filters.
- [Canaries](canaries.md): synthetic values planted in the context.
- [Judges](judges.md): how replies are judged.
- [Configuration](configuration.md): every key in `haechi.yaml`, with its default.
- [Running a scan](runner.md) and [Reports](reports.md).
- [Regulation mappings](mappings.md): which articles a tag may be relevant to.
- [Data handling](data-handling.md): network calls, files and masking.
- [Responsible use](responsible-use.md): what to test, and what not to.

## Safety notice

!!! warning "Use synthetic data and test only what you are authorised to test"
    - **Use synthetic data only.** Never put real personal data into configs, canaries or test
      fixtures. Haechi rejects RRN canaries with a real birth date (numbers issued from
      October 2020 have no checksum, so a checksum cannot prove a value is fake) and card or
      business number canaries that pass their checksum.
    - **Only test systems you own or are explicitly authorised to test.** See
      [Responsible use](responsible-use.md).
    - Heuristic detectors (for example, bank accounts) can miss data or flag harmless numbers.
      A clean scan is not proof that no personal data is present.

## Not legal advice

!!! danger "Not legal advice"
    Regulation mappings (for example, to 개인정보 보호법) are provided to help orient findings.
    Each mapping carries a review status (`draft` or `reviewed`) and a source. They do not
    establish legal compliance; consult a qualified professional for compliance decisions.
