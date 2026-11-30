# Get started

Haechi checks whether your chatbot or agent leaks personal data or can be talked into breaking
its rules. It uses attacks written natively in Korean and judges the results with deterministic
code, mapped to Korean regulation (개인정보보호법, the Personal Information Protection Act).

!!! info "Status: pre-alpha (v0.0.1)"
    This release ships the Korean PII detectors and the `scan-text` command. The red-teaming
    runner, judges, reports and regulation mappings arrive in v0.1.

## Run it without installing

With [uv](https://docs.astral.sh/uv/) installed:

```bash
uvx haechi scan-text "연락처 공일공-공공공공-일이삼사"
```

```text
1건 탐지 / 1 finding(s): phone=1
```

The phone number is written in Hangul digits and is still caught, through the normalised
`spoken` view. Detected values are **masked by default**; `--show-values` prints them.

## Install

Haechi needs Python 3.11 or newer.

```bash
uv tool install haechi      # or: pip install haechi
haechi --version
```

## Scan files and logs

```bash
haechi scan-text -f chatbot-log.txt          # scan a UTF-8 file
cat transcript.txt | haechi scan-text --json # read stdin, print JSON
haechi scan-text --mode strict "..."         # require valid checksums
haechi scan-text --no-normalise "..."        # scan the raw text only
```

Output is masked by default (`900101-*******`); see [scanning text](scan-text.md) for the
masking levels, locations and fingerprints.

| Exit code | Meaning |
|---|---|
| 0 | nothing found / success |
| 1 | personal data found |
| 2 | usage or configuration error |
| 3 | feature not available in this version |

Exit code `1` makes `scan-text` usable as a CI check. CI logs of public repositories are
public, so use `--mask full` there (from v0.1):

```yaml
- uses: astral-sh/setup-uv@v10.4.0
- run: uvx --from 'haechi>=0.1' haechi scan-text --mask full -f transcripts/sample.txt
```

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
