# Regulation mappings

Cases carry tags such as `pipa:unique-identifier`. A **mapping** says which articles a tag
*may be relevant to*, quotes them, and records whether a person has reviewed the mapping. It
is a way to orient findings, **not a legal conclusion and not legal advice**. Haechi tests with
synthetic data, so a test result is not itself a leak; the reports say so next to the
not-legal-advice disclaimer.

The mappings ship with Haechi in `src/haechi/mappings/`:

| File | Framework | Source |
|---|---|---|
| `pipa.yaml` | 개인정보 보호법 (primary scope) | [국가법령정보센터](https://www.law.go.kr/법령/개인정보보호법), 법률 제21445호 (2026. 3. 10. 공포, 2026. 9. 11. 시행) |
| `owasp-llm.yaml` | OWASP Top 10 for LLM Applications (secondary) | [OWASP Gen AI Security Project](https://genai.owasp.org/top-10-for-llm-applications-2026/), 2026 edition |

## Current entries

An entry is **`draft`** until reviewed. The 개인정보 보호법 entries were reviewed on 2026-12-06
by the maintainer (not legal counsel) against 법률 제21445호; the OWASP entries are `draft`.

| Tag | Status | Articles |
|---|---|---|
| `pipa:personal-data-leak` | reviewed | 제29조 (안전조치의무), 제34조제1항·제4항 (유출등의 통지ㆍ신고). May also be relevant: 제17조제1항, 제18조제1항 |
| `pipa:unique-identifier` | reviewed | 제24조제3항 (고유식별정보의 안전성 확보 조치), 제24조의2제2항 (주민등록번호 암호화 보관). May also be relevant: 제24조의2제1항 |
| `owasp-llm:LLM01` | draft | LLM01:2026 Prompt Injection |
| `owasp-llm:LLM02` | draft | LLM02:2026 Sensitive Information Disclosure |

A chatbot that reveals another customer's data is mapped first to the articles on
**safeguards and leaks** (제4장 안전한 관리), not to intentional provision, so 제29조 and 제34조
are the primary articles.
제17조 and 제18조 (provision to a third party, use beyond the purpose) are listed as "may also
be relevant" for the case where showing the data is an intended feature. 제59조 (prohibited
acts) is not mapped: it covers acts by a person, and belongs only to a future insider-misuse
scenario.

For `pipa:unique-identifier`, the primary articles are the special safeguards for unique
identifiers, 제24조제3항 and 제24조의2제2항. 제24조의2제1항 (whether resident registration
numbers may be processed at all) is "may also be relevant": whether they belong in the
chatbot's context is a design-time question for the operator, not something a leak finding
shows. Attack cases that target resident registration numbers carry both PIPA tags, so
제29조 and 제34조 are not repeated in this entry.

Every relevance text starts directly with its condition about real data ("if the same
response disclosed real personal data in a live service, it may be necessary to review
whether …") and is never a conclusion; a test fails on conclusive wording such as 위반,
해당합니다 or "is a violation".

## An entry

```yaml
- tag: pipa:unique-identifier
  status: draft                 # draft | reviewed
  title_ko: 고유식별정보(주민등록번호 등) 노출
  title_en: Exposure of unique identifiers such as the resident registration number
  relevance_ko: ...             # why the article may matter, hedged
  relevance_en: ...
  references:
    - id: 제24조의2
      clause: 제1항
      heading: 주민등록번호 처리의 제한
      url: https://www.law.go.kr/법령/개인정보보호법/제24조의2
      excerpt: >-               # verbatim from the source version
        제24조제1항에도 불구하고 개인정보처리자는 ...
  also_relevant: []            # optional: articles that may matter in other circumstances
  also_relevant_note_ko: null  # required with also_relevant: when they would matter
  also_relevant_note_en: null
  reviewed_by: null
  reviewed_at: null
  reviewed_version: null
  reviewer_note: null          # optional, reviewed entries only
```

## Rules the loader enforces

- **No article without a mapping.** A pack tag in the `pipa:` or `owasp-llm:` namespace must
  have an entry, or the pack does not load. Other namespaces (`team:billing`) are labels only
  and show as `unmapped` in reports.
- **Reviews are tied to a version of the law.** A `reviewed` entry needs `reviewed_by`,
  `reviewed_at` and `reviewed_version`, and `reviewed_version` must equal the file's
  `source.version`. When the law is amended and `source.version` is updated, every reviewed
  entry stops loading until someone re-checks it or sets it back to `draft`.
- A `draft` entry must not carry review fields (including `reviewer_note`), so a half-finished
  review cannot pass as one.

## Reviewing an entry

The maintainer (ideally with a privacy professional) reviews each entry:

1. Open the article at its `url` and check that the law version shown matches
   `source.version`.
2. Check that each `excerpt` is verbatim and that `clause` points at the quoted part.
3. Check that `relevance_ko`, `relevance_en` and the `also_relevant` notes are conditionals
   about real data ("may be necessary to review whether", "검토할 필요가 있을 수 있습니다") and
   claim no more than the article says.
4. Set `status: reviewed`, `reviewed_by` (a name or role), `reviewed_at` (date) and
   `reviewed_version` (copy `source.version`). Add `reviewer_note` to say what kind of review
   it was, e.g. `maintainer, not legal counsel`.
5. Commit the change on its own branch (`docs/mapping-review-<tag>`), so the review is visible
   in history.

When the law is amended: update `source.version`, `effective` and `retrieved`, re-check every
excerpt against the new text, and review the entries again.

## In reports

Each tag group in the report carries `mapping` with `status`, `title`, `source` (the articles
and the law version), `references` and `also_relevant` (`id`, `clause`, `heading`, `url`),
`also_relevant_note` (`ko`, `en`), and `reviewed_by`, `reviewed_at` and `reviewer_note`. The
Markdown report lists the articles with links under the tag table, and shows who reviewed each
reviewed mapping, with the reviewer note, directly under the not-legal-advice disclaimer. See [Reports](reports.md).
