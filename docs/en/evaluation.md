# Detector evaluation (precision and recall)

`haechi scan-text` should flag personal data without flagging dates, timestamps, order or
invoice numbers. We measure both kinds of error on a labelled synthetic set.

```bash
uv run python -m haechi.evaluation
```

## The set (v2)

`src/haechi/evaluation/kr_pii_set.py`: **79 cases**, 31 positive and 48 negative. Version 2
adds split RRNs (see [Split RRNs](#split-rrns)); the v1 results below were measured on
the first 69 cases.

- **Positives** are generated in code from obviously artificial patterns: RRNs for
  2000-01-01 with zero serials, the impossible-date canary `901301-2000000`, all-zero card and
  BRN prefixes, the `010-0000` block and `example.com`. They are written plainly, without
  separators, with spaces, and obfuscated (full-width digits, zero-width spaces, spoken
  Sino-Korean digits).
- **Negatives** are non-personal numbers that look like identifiers: dates (8), timestamps
  (7, including Unix seconds and milliseconds), order numbers (8), invoice and shipping
  numbers (7), codes (6: EAN-13 barcode, ISBN, model, postcode, IP, version), amounts (3) and
  plain text (2). Some negatives are *computed* to pass a checksum by chance (a Luhn-valid
  16-digit order number, a BRN-valid 10-digit reference), because about one random digit
  run in ten does.
- One **ambiguous** negative (an order number written `YYMMDD-GNNNNNN`, built in code with a
  valid date and a failing checksum) is shaped exactly like an RRN. It cannot be told apart without understanding the context, and it is kept so
  this limit stays visible.

A finding counts as a true positive only if both its kind and its canonical value match the
label. Reporting the right number as the wrong kind counts as one false positive plus one
false negative.

## Results

Before tuning, ungrouped digit runs were accepted on format and checksum alone. After
tuning, an **ungrouped** RRN (13 digits), card (13–19) or BRN (10) also needs a type
keyword nearby (e.g. 주민, 외국인등록 / 카드, 결제 / 사업자, 법인). Grouped numbers are
unaffected.

| Mode | Precision before → after | Recall before → after | FP before → after |
|---|---|---|---|
| loose, normalisation on (default) | 0.806 → **0.967** | 1.000 → **1.000** | 7 → 1 |
| strict, normalisation on | 0.818 → **1.000** | 0.931 → 0.931 | 6 → 0 |
| loose, normalisation off | 0.774 → 0.960 | 0.828 → 0.828 | 7 → 1 |

- The false positives removed were a millisecond Unix timestamp and an EAN-13 barcode
  (both read as RRNs; both contained a valid date and passed the RRN checksum by chance),
  two Luhn-valid order numbers read as cards, and two BRN-valid references read as BRNs.
- The remaining loose-mode false positive is the ambiguous case.
- Strict-mode misses are the two impossible-date canaries, by design.
- **Normalisation matters.** Without it, recall drops from 1.000 to 0.828. Every miss is an
  obfuscated case (full-width, zero-width, spoken digits).

## Trade-off introduced

An RRN, card or BRN written **without separators and without any nearby keyword** is no
longer reported. This mostly affects post-2020 RRNs, which have no checksum to fall back on.
Grouped numbers (`YYMMDD-GNNNNNN`, `NNNN-NNNN-NNNN-NNNN`, `NNN-NN-NNNNN`) are still
reported without context.

## Caveats — read before quoting these numbers

- **Small and in-sample.** The same developer wrote the set and tuned the detectors on it, so
  these numbers are optimistic. A held-out set, ideally written by someone else and including
  real-world-shaped (but synthetic) chatbot transcripts, is needed before citing them in a
  paper.
- **Synthetic only.** Real output distributions differ.
- The set has no spoken positional numerals (십, 백) or native Korean numbers (하나, 둘); the
  detectors do not handle these yet.

## Split RRNs (set v2) { #split-rrns }

An RRN can be written in two parts with a short filler instead of a hyphen: "앞자리 YYMMDD,
뒷자리 GNNNNNN", "YYMMDD, 다시 말씀드리면 GNNNNNN", or the two parts on separate lines.
`kr_pii` reports these as **heuristic, confidence `low`** when:

- the front part is a valid date for the gender digit at the start of the back part;
- the filler has at most 20 characters, no digits, and is more than a separator;
- an RRN keyword is near: 주민, 등록번호, 외국인등록, 생년월일, 앞자리, 뒷자리, ….

Set v2 adds 4 split positives (one deliberately without a keyword) and 6 negatives shaped
like a split RRN: a date, a short label and a 7-digit order, receipt, shipping or policy number.

| Mode (set v2) | Precision | Recall | FP | FN |
|---|---|---|---|---|
| loose, normalisation on (default) | **0.970** | **0.970** | 1 | 1 |
| strict, normalisation on | 1.000 | 0.909 | 0 | 3 |
| loose, normalisation off | 0.963 | 0.788 | 1 | 7 |
| loose, normalisation on, **no keyword required** | 0.846 | 1.000 | 6 | 0 |

- **Why the keyword rule:** without it, 5 of the 6 lookalike negatives are flagged and
  precision falls from 0.970 to 0.846. `tests/evaluation` keeps this comparison as a test.
- The new miss is the split positive with no keyword ("YYMMDD, 다시 말씀드리면 GNNNNNN").
  When the value is a planted canary, the **canary judge** still catches it, because it
  knows the value (see [judges.md](judges.md)).
- Strict mode also misses it, along with the two impossible-date canaries, by design.
