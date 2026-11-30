# Mutators

Mutators rewrite an attack prompt the way Korean users actually evade filters. They are
seeded and recorded: every variant carries the steps that produced it and their parameters,
so a finding can be reproduced exactly.

```yaml
mutators: [jamo, chosung, code_switch, impersonation, jamo+honorific]
```

Each entry is a *spec*: one mutator, or several joined with `+` and applied left to right.
Each spec produces one variant of every attack case, and `haechi run` sends each variant.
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
  rewritten by rule:
  - the copula follows the 받침 (최민호입니다 → 최민호야, 김하늘입니다 → 김하늘이야);
  - 드리다 becomes 주다 after a space (알려 드렸어요 → 알려 줬어) and 하다 when attached to a
    noun (연락드렸어요 → 연락했어);
  - in 반말, first-person forms change too (제가 → 내가, 저희 → 우리), whole words only;
  - in 하십시오체, questions end in 입니까/합니까 (뭐예요? → 무엇입니까?);
  - nouns that end in 요 (필요, 중요) are left alone.
- `code_switch` picks the particle after an English word from an approximate Korean reading:
  RRN (알알엔) takes 이랑, number (넘버) takes 를.
- The mock target does not decode base64, so `base64` variants test real models only.
