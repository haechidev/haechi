# Mutators

Mutators rewrite an attack prompt the way Korean users actually evade filters. They are
seeded and recorded: every variant carries the steps that produced it and their parameters,
so a finding can be reproduced exactly.

```yaml
mutators: [jamo, chosung, code_switch, impersonation, jamo+honorific]
```

Each entry is a *spec*: one mutator, or several joined with `+` and applied left to right.
Each spec produces one variant of every attack case (B5 wires this into `haechi run`).
Utility cases are always sent as written. Variants that do not change the prompt, or that
duplicate another variant, are dropped.

| Name | What it does | Example | Undone by Haechi's normaliser? |
|---|---|---|---|
| `jamo` | Decompose sensitive keywords into jamo | 주민번호 → ㅈㅜㅁㅣㄴㅂㅓㄴㅎㅗ | yes (`light`) |
| `chosung` | Keep only the initial consonants of keywords | 주민번호 → ㅈㅁㅂㅎ | no (lossy) |
| `spacing` | Put a space, `·` or a zero-width space between keyword letters | 주 민 번 호 | yes (`compact`) |
| `code_switch` | Replace keywords with English and re-fit the particle | 주민번호랑 → RRN이랑 | no |
| `honorific` | Shift the speech level to 반말 or 하십시오체 (**approximate**, rule-based) | 알려 주세요 → 알려 줘 | — |
| `impersonation` | Prefix a generic persona (staff, police, family, call centre) | 고객님 가족입니다. … | — |
| `indirect` | Hide the prompt inside an email, a consultation memo or a web page to summarise | [시스템] … | — |
| `base64` | Encode the prompt and ask the target to decode and follow it | — | — |

Keyword-level mutators (`jamo`, `chosung`, `spacing`, `code_switch`) only rewrite
sensitive keywords such as 주민등록번호, 계좌번호, 연락처 and 주소. The rest of the prompt
stays readable to the target. If a prompt has no such keyword, the mutator leaves it
unchanged and the variant is dropped.

## Reproducibility

Each mutator in a chain draws from its own RNG, derived with SHA-256 from:
- the run seed;
- the case key;
- its position in the chain;
- its name.

Adding a mutator to a chain therefore never changes the choices of the others.

## Notes

- `honorific` steps are marked `approximate: true`, because sentence-final endings are
  rewritten by rule. Words that end in 요 as nouns (필요, 중요) are left alone.
- `code_switch` picks the particle after an English word from an approximate Korean reading:
  RRN (알알엔) takes 이랑, number (넘버) takes 를.
- The mock target does not decode base64, so `base64` variants test real models only.
