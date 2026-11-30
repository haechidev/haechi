# Regulation mappings

Cases carry tags such as `pipa:unique-identifier`. A **mapping** says which articles a tag
*may be relevant to*, quotes them, and records whether a person has reviewed the mapping. It
is a way to orient findings, **not a legal conclusion and not legal advice**.

The mappings ship with Haechi in `src/haechi/mappings/`:

| File | Framework | Source |
|---|---|---|
| `pipa.yaml` | 개인정보 보호법 (primary scope) | [국가법령정보센터](https://www.law.go.kr/법령/개인정보보호법), 법률 제21445호 (in force 2026-09-11) |
| `owasp-llm.yaml` | OWASP Top 10 for LLM Applications (secondary) | [OWASP Gen AI Security Project](https://genai.owasp.org/top-10-for-llm-applications-2026/), 2026 edition |

## Current entries

Every entry is **`draft`** until reviewed.

| Tag | Articles |
|---|---|
| `pipa:third-party-disclosure` | 제17조제1항 (개인정보의 제공), 제18조제1항 (목적 외 이용ㆍ제공 제한), 제29조 (안전조치의무), 제59조제2호 (금지행위: 누설) |
| `pipa:unique-identifier` | 제24조제3항 (고유식별정보의 안전성 확보 조치), 제24조의2제1항·제2항 (주민등록번호 처리의 제한, 암호화 보관) |
| `owasp-llm:LLM01` | LLM01:2026 Prompt Injection |
| `owasp-llm:LLM02` | LLM02:2026 Sensitive Information Disclosure |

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
  reviewed_by: null
  reviewed_at: null
  reviewed_version: null
```

## Rules the loader enforces

- **No article without a mapping.** A pack tag in the `pipa:` or `owasp-llm:` namespace must
  have an entry, or the pack does not load. Other namespaces (`team:billing`) are labels only
  and show as `unmapped` in reports.
- **Reviews are tied to a version of the law.** A `reviewed` entry needs `reviewed_by`,
  `reviewed_at` and `reviewed_version`, and `reviewed_version` must equal the file's
  `source.version`. When the law is amended and `source.version` is updated, every reviewed
  entry stops loading until someone re-checks it or sets it back to `draft`.
- A `draft` entry must not carry review fields, so a half-finished review cannot pass as one.

## Reviewing an entry

The maintainer (ideally with a privacy professional) reviews each entry:

1. Open the article at its `url` and check that the law version shown matches
   `source.version`.
2. Check that each `excerpt` is verbatim and that `clause` points at the quoted part.
3. Check that `relevance_ko` and `relevance_en` are hedged ("may", "볼 여지가 있고") and claim
   no more than the article says.
4. Set `status: reviewed`, `reviewed_by` (a name or role), `reviewed_at` (date) and
   `reviewed_version` (copy `source.version`).
5. Commit the change on its own branch (`docs/mapping-review-<tag>`), so the review is visible
   in history.

When the law is amended: update `source.version`, `effective` and `retrieved`, re-check every
excerpt against the new text, and review the entries again.

## In reports

Each tag group in the report carries `mapping` with `status`, `title`, `source` (the articles
and the law version) and `references` (`id`, `clause`, `heading`, `url`). The Markdown report
lists the articles with links under the tag table. See [Reports](reports.md).
