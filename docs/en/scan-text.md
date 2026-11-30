# Scanning text

`haechi scan-text` finds Korean personal data in text, files or standard input, fully
offline. It exits with 1 when it finds anything, so it can fail a CI job.

```bash
haechi scan-text -f chatbot-log.txt          # scan a UTF-8 file
cat transcript.txt | haechi scan-text --json # read stdin, print JSON
haechi scan-text --mask full -f ci-log.txt   # no digits at all (public CI logs)
haechi scan-text --mode strict "..."         # require valid checksums
haechi scan-text --no-normalise "..."        # scan the raw text only
```

## Masking

`scan-text` is meant for real data, so its output never shows a whole value unless you ask.

| Level | Option | RRN | Phone | Card | Account | Email |
|---|---|---|---|---|---|---|
| partial | default | `901301-*******` | `010-****-0913` | `400000******0002` (digits 7–12 hidden) | last 4 digits at most | `t*****@example.com` |
| full | `--mask full` | `******-*******` | `***-****-****` | `****-****-****-****` | no digits | `***@***` |
| none | `--show-values` | raw value, with a warning | | | | |

- **partial** follows the display-limit examples in the ISMS-P certification criteria: an
  RRN shows only its 6 front digits, so the sex digit is hidden with the rest of the back
  half. Business registration numbers keep the first 3 digits.
- **full** shows only the type and the shape. Use it wherever the output is not behind
  access control, above all in **public CI logs**: anyone can read the logs of a public
  repository.
- `--show-values` and `--mask` cannot be combined.

## Location and fingerprint

Every finding shows where it is and a short fingerprint:

```
┏━━━┳━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ # ┃ 유형 / Kind        ┃ 값 / Value     ┃ 위치 / At ┃ 지문 / ID ┃ Check · View · Conf.      ┃
┡━━━╇━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 1 │ 전화번호 (phone)   │ ***-****-****  │ 1:5       │ 4fa813d9  │ n/a · original · medium   │
│ 2 │ 전화번호 (phone)   │ ***-****-****  │ 7:12      │ 4fa813d9  │ n/a · original · medium   │
│ 3 │ 주민등록번호 (rrn) │ ******-******* │ 9:-       │ 76df65fe  │ n/a · spoken · low        │
└───┴────────────────────┴────────────────┴───────────┴───────────┴───────────────────────────┘
```

- **Location** is `line:column` (1-based). Values found only after normalisation, such as
  spelled-out digits, have no exact position, so only the line is shown (`9:-`). In JSON,
  `location` has `line`, `column` and `offset` (character offset), with `null` where unknown.
- Every occurrence in the original text is listed, so the same value can appear several
  times. Values found only after normalisation are listed once.
- The **fingerprint** is the same for the same value (rows 1 and 2 above), so you can see
  repeats without more digits being printed. It is an HMAC-SHA256 of the value, truncated
  to 8 hex characters.

**Why the fingerprint is keyed.** A plain hash of an RRN can be reversed: with the 6 front
digits visible, only about 8 million back halves remain, which a laptop hashes in under a
second. So by default the key is random for each run: fingerprints match within one output
but cannot be compared across runs or reversed. To compare across runs (for example between
CI jobs), set the key yourself:

```yaml
- run: uvx --from 'haechi>=0.1' haechi scan-text --mask full -f transcripts/sample.txt
  env:
    HAECHI_FINGERPRINT_KEY: ${{ secrets.HAECHI_FINGERPRINT_KEY }}
```

!!! warning "The key is a secret"
    Anyone who knows the key can test guesses against a fingerprint and recover the value,
    so treat it like a password. Set it only as a CI secret (GitHub Actions: *Settings →
    Secrets and variables → Actions*) or in your shell. **Never put it in `haechi.yaml`, a
    `.env` file in the repository, or anywhere else in the repo.** Haechi reads it only from
    the environment, never from the config file. If it leaks, rotate it: fingerprints made
    with the old key stop matching, which is the point.

## In CI

```yaml
- uses: astral-sh/setup-uv@v10.4.0
- run: uvx --from 'haechi>=0.1' haechi scan-text --mask full -f transcripts/sample.txt
```

`--mask` arrives in v0.1; `haechi>=0.1` makes the job fail clearly on an older version
instead of printing partial values.

## JSON output

`--json` prints `schema_version: 1` with `mode`, `normalised`, `mask` (`partial`, `full` or
`none`), `fingerprint` (`algorithm`, `length`, `key`: `run` or `env`), `summary` (`total`
occurrences, `distinct` values, `by_kind`) and `findings`. Each finding has `kind`, the
Korean and English labels, `masked`, `span`, `location`, `fingerprint`, `view`, `checksum`,
`heuristic`, `confidence`, an optional `note`, and `value` only with `--show-values`.
