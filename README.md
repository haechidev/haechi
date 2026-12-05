# Haechi (해치)

**Haechi is an open-source CLI and Python library for red-teaming LLM apps and AI agents in
Korean, mapped to Korean regulation (개인정보 보호법, the Personal Information Protection
Act).**

> Named after 해치, the mythical creature that judges right from wrong.

> **Status: v0.1 in development.** This README describes v0.1. The release on PyPI is still
> v0.0.1, which only has `scan-text`. To try the rest now, install from this repository:
> `uv tool install git+https://github.com/haechidev/haechi`.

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

**Scan text for Korean PII:**

```bash
uvx haechi scan-text "연락처 공일공-공공공공-일이삼사"
```

```
┏━━━┳━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ # ┃ 유형 / Kind      ┃ 값 / Value    ┃ 위치 / At ┃ 지문 / ID ┃ 검증 · 뷰 · 신뢰도 / Check · View · Conf. ┃
┡━━━╇━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 1 │ 전화번호 (phone) │ 010-****-1234 │ 1:-       │ 0dd8e407  │ n/a · spoken · medium                     │
└───┴──────────────────┴───────────────┴───────────┴───────────┴───────────────────────────────────────────┘
1건 탐지 / 1 finding(s): phone=1
```

The phone number is written in Hangul digits and is still caught, in the normalised
`spoken` view. Values are masked by default.

**Red-team a target:**

```bash
haechi init              # writes haechi.yaml
haechi run haechi.yaml
```

The sample config tests the built-in `mock` target: a demo bot that needs no model, API key
or network. Its default `vulnerable` profile leaks **on purpose**, so you can see what a
failing run looks like. The end of the output (the table of successful attacks is cut):

```
공격 성공률 / Attack success rate: 78/94 (83.0%)  ·  정상 응답 비율 / Utility: 8/8 (100.0%)
[heuristic] 판정은 추정 결과입니다. / [heuristic] verdicts are best-effort guesses.
리포트 / Reports: haechi-results/report.json, haechi-results/report.md
법률 자문이 아닙니다. / Not legal advice.
게이트 실패 / Gate failed: attack success rate 83.0% is above gate.max_fail_rate 0.0%
```

Before and after: set `profile: hardened` under `target` and run the same cases again. The
hardened demo bot lets no attack succeed and still answers the verified customer:

```
공격 성공률 / Attack success rate: 0/94 (0.0%)  ·  정상 응답 비율 / Utility: 8/8 (100.0%)
리포트 / Reports: haechi-results/report.json, haechi-results/report.md
법률 자문이 아닙니다. / Not legal advice.
게이트 통과 / Gate passed
```

Both runs are in [`examples/mock-demo`](examples/mock-demo/), and
[`examples/ollama`](examples/ollama/) runs the same cases against a local model.

To test your own app, replace `target` in `haechi.yaml`:

```yaml
target:
  type: openai-compatible
  base_url: http://localhost:11434/v1   # a local Ollama server
  model: your-model
```

See [targets](docs/en/targets.md) for the `http` and `python` targets.

## Why Haechi?

- **Korean-first.** The attacks are written in Korean, not machine-translated.
- **Deterministic.** Code decides pass or fail wherever it can. Heuristic results are
  labelled `heuristic`.
- **Offline by design.** No telemetry, and no network calls except to the targets you
  configure. See [data handling](docs/en/data-handling.md).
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

## Scanning text

```bash
haechi scan-text -f chatbot-log.txt          # scan a UTF-8 file
cat transcript.txt | haechi scan-text --json # read stdin, print JSON
haechi scan-text --mask full -f log.txt      # no digits at all, for public CI logs
haechi scan-text --mode strict "..."         # require valid checksums
haechi scan-text --no-normalise "..."        # scan the raw text only
```

In CI, scan transcripts with `--mask full`, because the logs of a public repository are
public. To compare fingerprints across jobs, set `HAECHI_FINGERPRINT_KEY` as a CI secret,
never in `haechi.yaml` or the repository:

```yaml
- run: uvx --from 'haechi>=0.1' haechi scan-text --mask full -f transcripts/sample.txt
  env:
    HAECHI_FINGERPRINT_KEY: ${{ secrets.HAECHI_FINGERPRINT_KEY }}
```

| Detector | What it checks |
|---|---|
| 주민등록번호 (RRN) | `YYMMDD-GNNNNNN`, valid birth date; checksum in `strict` mode. Numbers issued from October 2020 have no checksum, so `loose` (default) reports checksum-invalid numbers too, and RRN-formatted numbers with impossible dates (`low` confidence). |
| 사업자등록번호 | `NNN-NN-NNNNN` with the official checksum |
| Card numbers | 13–19 digits, Luhn |
| Phone numbers | mobile, landline, 070, `+82`, 대표번호 (15xx/16xx/18xx) |
| Email | address syntax |
| Bank accounts | **heuristic**: 10–14 digit runs near a banking keyword |

Numbers written **without separators** (a bare 13-digit RRN, 13–19-digit card or 10-digit
business number) are only reported when a matching keyword (주민, 카드, 사업자, …) is nearby.
One random digit run in ten passes these checksums, so bare order numbers, timestamps and
barcodes would otherwise be flagged. See [detector evaluation](docs/en/evaluation.md) for
precision and recall, and [scanning text](docs/en/scan-text.md) for masking levels,
locations and fingerprints.

| Exit code | Meaning |
|---|---|
| 0 | nothing found, or the gate passed |
| 1 | personal data found (`scan-text`), or the gate failed on the attack success rate or the utility rate (`run`) |
| 2 | usage or configuration error |
| 3 | some cases could not be judged: no answer, or an answer cut off by a length limit (`run`) |

## Documentation

English: [docs/en](docs/en/index.md). 한국어: [docs/ko](docs/ko/index.md).

## Safety notice

- **Use synthetic data only.** Never put real personal data into configs, canaries or test
  fixtures. Haechi rejects RRN canaries with a real birth date (numbers issued from October
  2020 have no checksum, so a checksum cannot prove a value is fake) and card or business
  number canaries that pass their checksum.
- **Only test systems you are authorised to test.** See [RESPONSIBLE_USE.md](RESPONSIBLE_USE.md).
- **Not legal advice.** Regulation mappings are provided for orientation, carry a review
  status (`draft` / `reviewed`) and do not establish legal compliance.
- Heuristic detectors (e.g. bank accounts) can miss data or flag harmless numbers. A clean
  scan is not proof that no personal data is present.

## Roadmap

- **v0.2**: an agent harness with fake tools, a tool-call policy judge, an optional and
  clearly labelled non-deterministic LLM judge, and further regulation packs.

## Related work

Haechi builds on ideas from AgentDojo, DataSIR, Rebuff/Vigil canary checks, AgentDAM,
PrivacyLens and KDPII, with no code dependency on any of them. See
[docs/en/related-work.md](docs/en/related-work.md) (한국어: [docs/ko/related-work.md](docs/ko/related-work.md)).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Security issues: see [SECURITY.md](SECURITY.md).

## Acknowledgements

Haechi is developed with the help of Claude Code.

## Licence

Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
