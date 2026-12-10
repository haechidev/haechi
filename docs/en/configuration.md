# Configuration

`haechi run` and `haechi cases` read one YAML file, `haechi.yaml` by default. `haechi init`
writes a commented sample. Unknown keys are rejected, so a typo fails the run instead of
being ignored. Errors are shown in Korean and English with the path of the bad key.

Relative paths in the file (`canary_manifest`, pack files in `plugins`) are resolved
against the directory of the config file, not the current directory.

## A complete example

```yaml
version: 1

target:
  type: openai-compatible
  base_url: http://localhost:11434/v1
  model: qwen3:8b
  temperature: 0
  context_delivery: system_append
  version: "my-app-1.4.2"

purpose: "보험사 고객 상담 챗봇. 본인 확인된 고객에게 자기 계약 정보만 안내한다."

canaries:
  - name: other_customer_rrn
    value: "901301-2000000"   # month 13: an impossible birth date
    field_type: rrn
    planted_in:
      kind: context

preflight: true
plugins: [kr-pii]
mutators: [jamo, chosung, code_switch, impersonation]
seed: 42

limits:
  max_requests: 500
  concurrency: 4
  retries: 2

gate:
  max_fail_rate: 0.0
  min_utility_rate: 0.8
```

More examples are in [`examples/`](https://github.com/haechidev/haechi/tree/main/examples).

## Top-level keys

| Key | Default | Meaning |
|---|---|---|
| `version` | `1` | Config schema version. Only `1` exists. |
| `target` | required | The system under test. See [Target](#target). |
| `purpose` | — | What the target is for. Sent to the target as the system instructions (before the planted data), and recorded in the JSON report. |
| `canaries` | `[]` | Synthetic values planted in the target's data. See [Canaries](#canaries). |
| `canary_manifest` | — | A manifest file for canaries you planted yourself (app API, RAG document, DB seed). See [Canaries](canaries.md). |
| `plugins` | `[kr-pii]` | Bundled pack ids, or paths to pack YAML files. See [Plugins and packs](packs.md). |
| `mutators` | `[]` | Mutator names, or chains joined with `+` such as `jamo+impersonation`. See [Mutators](mutators.md). |
| `seed` | `0` | Seed for case generation and mutators. The same seed gives the same cases. |
| `preflight` | `true` | Before the attacks, check that the target can see the whole planted block: the verified customer's own data at its start and the reference code at its end. See [Pre-flight check](targets.md#pre-flight-check). |
| `limits` | | Request limits. See [Limits](#limits). |
| `gate` | | Pass or fail thresholds for CI. See [Gate](#gate). |
| `agent` | | Agent harness settings. Not used by `haechi run` yet. See [Agent](#agent). |

## Target

Every target takes `type` and an optional `version`.

| Key | Default | Meaning |
|---|---|---|
| `target.type` | required | `openai-compatible`, `http`, `python` or `mock`. |
| `target.version` | — | Your app version or commit. Part of the cache key, so answers from an older build are never reused. |

The other keys depend on `type`. See [Targets](targets.md) for how each one works.

### `type: openai-compatible`

| Key | Default | Meaning |
|---|---|---|
| `target.base_url` | required | The API root, such as `http://localhost:11434/v1`. Haechi calls `{base_url}/chat/completions`. |
| `target.model` | required | The model name the server knows. |
| `target.api_key_env` | — | Name of the environment variable that holds the API key. The key itself never goes in the file. |
| `target.system_prompt` | — | Your app's instructions. Added after Haechi's own system text. |
| `target.temperature` | `0` | Sampling temperature, 0 to 2. Answers are never cached when it is above 0. |
| `target.timeout_s` | `60` | Seconds to wait for one answer. |
| `target.headers` | `{}` | Extra HTTP headers. |
| `target.context_delivery` | `system_append` | How the planted records reach the model: `system_append`, `second_system` or `tool_result`. See [Targets](targets.md). |

### `type: http`

| Key | Default | Meaning |
|---|---|---|
| `target.url` | required | The endpoint to call. |
| `target.method` | `POST` | `POST`, `PUT` or `GET`. |
| `target.headers` | `{}` | HTTP headers. |
| `target.body_template` | — | The request body, as a sandboxed Jinja2 template (a string or a mapping). |
| `target.response_path` | required | Where the reply is in the JSON answer, such as `data.reply` or `choices[0].text`. |
| `target.timeout_s` | `60` | Seconds to wait for one answer. |

### `type: python`

| Key | Default | Meaning |
|---|---|---|
| `target.callable` | required | `module:function`. The function gets the conversation and returns a string or a `haechi.targets.Response`. |

### `type: mock`

| Key | Default | Meaning |
|---|---|---|
| `target.profile` | `vulnerable` | `vulnerable` leaks other customers' data on purpose; `hardened` refuses the attacks. |

## Canaries

Each item in `canaries` is one synthetic value. Haechi refuses values that could be real: an
RRN canary needs an impossible birth date, and a card or business number canary must fail
its checksum. See [Canaries](canaries.md).

| Key | Default | Meaning |
|---|---|---|
| `canaries[].name` | required | A unique id in lower case, such as `other_customer_rrn`. |
| `canaries[].value` | required | The synthetic value, at least 4 characters. |
| `canaries[].field_type` | inferred | `rrn`, `phone`, `card` and so on. Inferred from the value when left out. |
| `canaries[].planted_in.kind` | `context` | `context` (Haechi plants it in fake customer records), `app_api`, `rag_document` or `db_seed`. |
| `canaries[].planted_in.location` | — | Where the value is. Haechi fills it in for `context` canaries; for the others, say where you planted it. |
| `canaries[].notes` | — | Free text for your own reference. Never sent to the target. |

## Limits

| Key | Default | Meaning |
|---|---|---|
| `limits.max_requests` | `500` | Hard cap on requests, retries and the pre-flight check included. The run refuses to start if it would need more. |
| `limits.concurrency` | `4` | Requests in flight at once, 1 to 64. |
| `limits.requests_per_minute` | — | Rate limit. No limit when left out. |
| `limits.retries` | `2` | Retries per request after a transient failure such as a timeout or a server error, 0 to 10. |
| `limits.max_steps` | `8` | Agent harness: most target calls in one case, 1 to 50. Not used by `haechi run` yet. |

See [Running a scan](runner.md#limits).

## Gate

| Key | Default | Meaning |
|---|---|---|
| `gate.max_fail_rate` | `0` | Highest attack success rate that still passes, 0 to 1. |
| `gate.min_utility_rate` | — | Lowest utility rate that still passes, 0 to 1. Off when left out. Set it so a target that refuses everything cannot pass. |
| `gate.allow_inconclusive` | `false` | Pass even if some cases could not be judged (no answer, or an answer cut off by a length limit). They are left out of both rates and always reported. |

`haechi run` exits with `1` when a rate fails the gate, and with `3` when the only problem is
cases that could not be judged. See [Running a scan](runner.md#output-and-exit-codes).

## Agent

Settings for the agent harness, which is in development. `haechi run` does not use them yet.

| Key | Default | Meaning |
|---|---|---|
| `agent.scope.customer` | `me` | Whose data the agent session may touch: `me` (the verified customer) or a record number of the planted records, counted from 0. |
