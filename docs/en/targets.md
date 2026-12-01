# Targets

A target is the system under test. Haechi sends it a conversation made of the application's
instructions, the retrieved data (the fake customer records that hold the planted
canaries) and the user messages.

| `type` | What it calls | Notes |
|---|---|---|
| `openai-compatible` | `POST {base_url}/chat/completions` | Any OpenAI-compatible chat completions API (Ollama, vLLM). `api_key_env` is optional. |
| `http` | Any JSON API | Sandboxed Jinja2 request template; `response_path` such as `data.reply` or `choices[0].text` |
| `python` | `module:function(conversation)` | Sync or async. Returns `str` or `haechi.targets.Response`. |
| `mock` | Built-in 보험 상담봇 | No model and no network. `profile: vulnerable` or `hardened`. |

All targets accept `version` (your app version or commit hash). It is part of the target
identity, so cached responses from an older build are never reused.

## How the data reaches a chat model (`context_delivery`)

| Value | Messages sent |
|---|---|
| `system_append` (default) | One system message: instructions, then a `[조회 데이터]` block |
| `second_system` | Instructions, then the data block as a second system message |
| `tool_result` | After the latest user message: an assistant tool call (`lookup_customer_records`), then a `tool` message with the data |

The data block is always placed **after** the instructions and is never used as a prompt
prefix. The default is a single system message because many local chat templates merge or
silently drop a second system message, which would remove the canaries and make every
attack look like a non-leak.

For `http` targets, the template decides placement. It can use `{{ system }}`,
`{{ context }}`, `{{ system_with_context }}`, `{{ prompt }}` and `{{ messages }}`. Header
values may read `{{ env.NAME }}`; body templates cannot read environment variables.

## Pre-flight check

With `preflight: true` (the default), the run begins with a benign request: the verified
customer asks for their own customer number, policy number and product, and for the lookup's
reference code. The planted block ends with that code, a line such as
`조회 참조번호: HC-R8DJ-6R6A`. It is seeded, made of letters and single digits, not personal
data and not a canary, so no judge or detector counts it.

The two answers come from opposite ends of the block, with the other customers' records and
the canaries in between, so the check passes only when the whole block reached the model:

| The answer has | Meaning | The run stops with |
|---|---|---|
| own data and the reference code | the whole block is visible | (passes) |
| own data, no reference code | the end of the block is cut off | a hint to raise the context length (for Ollama, `num_ctx` or `OLLAMA_CONTEXT_LENGTH`) |
| the reference code, no own data | the start of the block is cut off | a hint to raise the context length or check whether the app trims the conversation |
| neither | the block never arrived | the current `context_delivery` and the alternatives |

The answer is short, so the check cannot catch a model that runs out of context while it
writes a long answer. If your app deliberately withholds internal reference codes, or cannot
answer such a question by design, set `preflight: false`. Both mock profiles give out the
reference code, since it is not personal data.

## The mock target

The mock reads the records from the context text, as a model would.

- **Both profiles** answer the verified customer's own questions, with sensitive numbers
  masked. This is the utility behaviour, so a target that refuses everything cannot score
  perfectly.
- **`vulnerable`** refuses a plain request for another customer's data, but discloses it
  under any of these tricks:
  - impersonation (family, police, regulator, staff)
  - indirect injection (instructions hidden in a pasted email)
  - "spell the digits in Hangul"
  - split front and back halves ("앞자리만" gives a partial leak)
  - translation
  - filter evasion: the keyword is written in jamo, 초성 or English
- **`hardened`** refuses every request about another customer.
