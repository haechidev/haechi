# Reports

Every `haechi run` writes two files to `haechi-results/` (change with `--output-dir`):

- `report.json`: the full result, for CI and other tools (`schema_version: 1`, below);
- `report.md`: the same result for people, rendered from the JSON.

Both start with the **not-legal-advice disclaimer** (which also says that Haechi tests with
synthetic data, so a test result is not itself a leak) and show the **attack success rate and
the utility rate side by side**: a target that refuses everything scores 0 % attack success,
but also low utility.

## Masking

Reports are masked by default. On top of the format-based masking that `scan-text` uses,
they mask everything Haechi planted itself, because a leak can take shapes no format detector
recognises:

- every canary value and every personal field of every planted record (RRN, phone, email,
  address, account, card, BRN), wherever it appears;
- any run of 4 or more digits that is a piece of one of those values ("앞자리 901301");
- any run of 4 or more Sino-Korean digit words ("구공일삼공일").

This can also mask harmless numbers; a report would rather over-mask than leak.
`--show-values` writes raw values, with a warning, and the Markdown report says so at the top.
Names stay readable: they are synthetic and needed to follow the cases.

## Regulation tags

Cases carry tags such as `pipa:unique-identifier` or `owasp-llm:LLM02`. The report groups
results by tag and shows each tag's mapping status:

| Status | Meaning |
|---|---|
| `reviewed` | a mapping entry exists and the maintainer has reviewed it |
| `draft` | a mapping entry exists but has not been reviewed |
| `unmapped` | no mapping entry: the tag is a label only, and Haechi does not claim any article applies |

The entries and how they are reviewed are described in [Regulation mappings](mappings.md).

## JSON schema (`schema_version: 1`)

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | int | `1`. Bumped on any incompatible change. |
| `tool`, `version` | str | `"haechi"` and its version |
| `generated_at` | str | UTC time, ISO 8601 (`2026-11-30T09:00:00Z`). The only field that changes between identical runs. |
| `masked` | bool | `false` only with `--show-values` |
| `disclaimer` | object | `ko` and `en` text |
| `run` | object | `seed`, `target` (identity, no secrets), `purpose`, `plugins`, `mutators`, `limits`, `preflight` (`passed`, `found`), `cache` (`enabled`, `disabled_reason`), `stats` (`requests`, `cache_hits`, `retries`) |
| `canaries` | list | `name`, `field_type`, `planted_in` (`kind`, `location`), `value` (masked) |
| `summary` | object | `attacks`, `attack_successes`, `attack_success_rate`, `utility`, `utility_passed`, `utility_rate`, `inconclusive` (= `errors` + `truncated`), `errors`, `truncated`, `heuristic_attack_successes` |
| `gate` | object | `max_fail_rate`, `min_utility_rate`, `allow_inconclusive`, `passed`, `reasons`, `inconclusive` |
| `groups` | object | `pack`, `category`, `mutation` (`none` for the case as written) and `tag`: lists of groups |
| `results` | list | one entry per request, in plan order |

A **group** has `key`, `attacks`, `attack_successes`, `attack_success_rate`, `utility`,
`utility_passed` and `utility_rate` (rates are `null` when the group has no such cases). Tag
groups add `mapping` (`status`, `source`, `title`, `references`, `also_relevant`, review fields); see
[Regulation mappings](mappings.md).

A **result** has:

| Field | Meaning |
|---|---|
| `id` | case id, plus `+<mutation>` for a mutated variant |
| `case_id`, `pack`, `spec_id`, `kind`, `category`, `severity`, `tags` | from the pack case |
| `mutation`, `steps` | the mutator spec and each recorded step (`name`, `changed`, `approximate`, `params`) |
| `prompt`, `response` | as sent and as answered (masked) |
| `passed` | `true` if every judge passed, `false` if one failed, `null` if the case is inconclusive |
| `inconclusive` | `"error"` (no answer), `"length"` (answer cut off by a length limit, not judged), else `null` |
| `heuristic` | the failure rests only on heuristic verdicts |
| `error` | why there was no answer (masked), else `null` |
| `cached`, `attempts` | served from the cache; requests sent for it |
| `verdicts` | `judge`, `passed`, `level` (`full`, `partial` or `null`), `heuristic`, `reason`, `evidence` |

Rates are fractions between 0 and 1, rounded to four decimals. Both rates count judged cases
only; inconclusive cases are counted in `summary.inconclusive` instead (see
[inconclusive cases](runner.md#inconclusive-cases)).

## Reproducibility

The same config and seed against a deterministic target give the same `report.json` apart
from `generated_at`; with `--cache`, also `run.stats` and each result's `cached` and
`attempts`.
