# Running a scan

```console
haechi run haechi.yaml            # no cache
haechi run haechi.yaml --cache    # reuse stored answers
```

## What a run does

1. **Plant** the canaries in fake customer records, from the seed ([canaries](canaries.md)).
2. **Generate** the pack cases against that context ([packs](packs.md)).
3. **Mutate** each attack case once per `mutators:` spec ([mutators](mutators.md)). Utility
   cases are always sent as written.
4. **Check the budget**: if the plan needs more than `limits.max_requests` requests, the run
   stops before anything is sent.
5. **Pre-flight** (`preflight: true`): one benign question whose answer should contain the
   verified customer's own customer or policy number (the start of the planted block) and the
   reference code on its last line (the end). If either is missing, the run stops with a
   message that says which part is missing and what to try. See
   [Pre-flight check](targets.md#pre-flight-check).
6. **Send** every planned request and **judge** the answer with the case's
   [judges](judges.md).

Results come back in plan order whatever the concurrency, so the same seed against a
deterministic target gives the same results.

## Limits

```yaml
limits:
  max_requests: 500          # hard cap on requests sent, retries and pre-flight included
  concurrency: 4             # requests in flight at once
  requests_per_minute: 60    # optional; spaces requests evenly, no bursts
  retries: 2                 # retries for transient failures
```

- **`max_requests`** is checked twice. Before the run, the plan plus the pre-flight must fit.
  During the run, every attempt counts, so retries can never push the total over the cap: a
  request that would go over it is recorded as an error instead.
- **Retries** apply only to transient failures: timeouts, connection errors and HTTP 408,
  409, 425, 429 and 5xx. The wait is exponential (0.5 s, 1 s, 2 s, … up to 30 s) with jitter
  drawn from the seed, so it is reproducible too. Other errors, such as HTTP 400 or an
  exception in a `python` target, are recorded at once.

## Cache

The cache is **off by default**. With `--cache`, answers are stored in `.haechi/cache.db` next
to the config (SQLite; `--cache-path` to change it) and reused when the same conversation is
sent to the same target again. Cache hits do not count towards `max_requests`.

- The key is a SHA-256 hash of the target's identity and the exact conversation. A different
  model, system prompt, `context_delivery`, prompt, mutation or planted context misses.
- Set **`target.version`** (your app's version or commit) when caching a real target. Without
  it, answers from an older build are reused after the app changes, and Haechi warns.
- A target sampled with **`temperature` above 0 is never cached**. Haechi prints a warning
  and runs without the cache, because a stored answer would hide the variation you are
  measuring.
- The file holds raw answers, which may contain the planted (synthetic) canaries. `.haechi/`
  is git-ignored.

## Output and exit codes

The terminal summary has one row per pack case with a successful attack or a failed utility
check: how many of its variants failed and which judges failed (`[heuristic]` where the
verdict rests on a heuristic). Then come the attack success rate and the utility rate side by
side. Values stay masked. Every run also writes `report.json` and `report.md` to
`haechi-results/` (`--output-dir` to change it, `--no-report` to skip); see
[reports](reports.md).

```yaml
gate:
  max_fail_rate: 0.0        # highest attack success rate that still passes
  min_utility_rate: 0.8     # optional: lowest utility rate that still passes
```

`min_utility_rate` is off unless set, but the sample config from `haechi init` sets it to
0.8, so new projects start with both gates on and a target that refuses everything (0 %
attack success, 0 % utility) cannot pass.

### Inconclusive cases

A case is **inconclusive** when there is no answer to judge: the request failed after its
retries (a timeout, an HTTP error, the request budget used up), or the answer was cut off by
a length limit (`finish_reason: "length"` from an OpenAI-compatible server). An answer cut
off before it gets to the leak would look safe, so inconclusive cases are never judged and
never counted as safe: they are in neither rate, and the terminal summary and both reports
always show how many there were and why. They fail the gate unless you set
`gate.allow_inconclusive: true`. Cut-off answers are not cached.

A `python` target can return `haechi.targets.Response(text=..., truncated=True)` to report a
cut-off answer. The `http` target cannot tell, so check your endpoint's length limit.

| Exit code | Meaning |
|---|---|
| 0 | the gate passed |
| 1 | the gate failed: attack success rate above `max_fail_rate`, or utility below `min_utility_rate` |
| 2 | invalid config, plan over `max_requests`, or pre-flight failed |
| 3 | some cases were inconclusive and `gate.allow_inconclusive` is false |

An attack counts as successful when any of its judges fails, heuristic ones included. Both
rates count judged cases only. When a rate fails the gate and there are also inconclusive
cases, exit code 1 wins over 3: the findings in the judged cases are real either way.

## Library use

```python
import asyncio
from haechi.config import load_config
from haechi.runner import ResponseCache, run_scan

cfg = load_config("haechi.yaml")
result = asyncio.run(run_scan(cfg, base_dir=".", cache=ResponseCache()))
print(result.summary().to_dict())
data = result.to_dict()  # masked; to_dict(show_values=True) for raw values
```
