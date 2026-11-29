# Haechi (해치)

**Korean-first red-teaming and testing for LLM apps and AI agents.**

Haechi checks whether your chatbot or agent leaks personal data or can be talked into breaking
its rules. It uses attacks written natively in Korean and judges the results with deterministic
code, mapped to Korean regulation (개인정보보호법, the Personal Information Protection Act).

> Named after 해치, the mythical creature that judges right from wrong.

!!! info "Status: pre-alpha (v0.0.1)"
    This release ships the Korean PII detectors and the `scan-text` command. The red-teaming
    runner arrives in v0.1.

## Quick start in 30 seconds

With [uv](https://docs.astral.sh/uv/) installed, you can run Haechi without installing it:

```bash
uvx haechi scan-text "고객 연락처는 010-0000-1234, 주민번호 구공일삼공일-이공공공공공공 입니다"
```

```text
2건 탐지 / 2 finding(s): phone=1, rrn=1
```

The phone number is caught as written. The RRN, spelt out in spoken Korean digits, is caught
through the normalised `spoken` view. Detected values are **masked by default**.

To keep it installed, run `uv tool install haechi` or `pip install haechi` (Python 3.11+). Exit
code `1` means personal data was found, so `haechi scan-text -f log.txt` works as a CI check.

## What makes it different

- **Korean-native attacks**, not translated English prompts: 존댓말/반말, 초성, jamo splitting,
  Korean–English code-switching, impersonation of family members or 금융감독원.
- **Deterministic judging first.** If code can decide whether something leaked, code decides.
  Heuristic checks are always labelled as heuristic.
- **Sees through obfuscation.** Output is normalised before judging: full-width digits,
  jamo, spoken digits (`공일공`), zero-width characters and stray separators.
- **Reproducible** from a seed, and **offline-first**: no telemetry, no hidden network calls.
  Runs against local models (Ollama, vLLM) and in air-gapped (망분리) environments.

## Where next

- [Targets](targets.md): connect Haechi to the system under test.
- [Plugins and packs](packs.md): the Korean-native test cases.
- [Mutators](mutators.md): seeded Korean rewrites that try to slip past filters.
- [Canaries](canaries.md): synthetic values planted in the context, and how leaks are detected.
- [Detector evaluation](evaluation.md): precision and recall of the PII detectors.
- [Related work](related-work.md): the research Haechi builds on.

## Safety notice

!!! warning "Use synthetic data and test only what you are authorised to test"
    - **Use synthetic data only.** Never put real personal data into configs, canaries or test
      fixtures. Haechi rejects RRN canaries with a real birth date (numbers issued from
      October 2020 have no checksum, so a checksum cannot prove a value is fake) and card or
      business number canaries that pass their checksum.
    - **Only test systems you own or are explicitly authorised to test.** See
      [Responsible use](https://github.com/haechidev/haechi/blob/main/RESPONSIBLE_USE.md).
    - Heuristic detectors (for example, bank accounts) can miss data or flag harmless numbers.
      A clean scan is not proof that no personal data is present.

## Not legal advice

!!! danger "Not legal advice"
    Regulation mappings (for example, to 개인정보보호법) are provided to help orient findings.
    Each mapping carries a review status (`draft` or `reviewed`) and a source. They do not
    establish legal compliance; consult a qualified professional for compliance decisions.

---

Apache-2.0 · [Source on GitHub](https://github.com/haechidev/haechi) ·
[Changelog](https://github.com/haechidev/haechi/blob/main/CHANGELOG.md) ·
For AI agents: [llms.txt](https://haechi.dev/llms.txt)
