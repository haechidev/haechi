# Data handling

This page describes what Haechi sends over the network, what it writes to disk and how it
masks values. It is written from the code, and `tests/docs/test_claims.py` fails when the
defaults named here change.

**In short:** Haechi has no telemetry. It only connects to the target you configure, writes
reports to `haechi-results/`, writes a cache to `.haechi/cache.db` only when you pass
`--cache`, and masks detected and planted values unless you pass `--show-values`.

## Network

Haechi makes network calls only to the target in your config, and only while
`haechi run` is running. That includes the pre-flight check, which runs before the attacks
and counts towards `limits.max_requests`.

| Command or target | Network calls |
|---|---|
| `haechi scan-text` | None. |
| `haechi init`, `haechi cases` | None. |
| `haechi run` with `type: mock` | None. The mock target runs in-process. |
| `haechi run` with `type: python` | None from Haechi. It calls your function in-process, so your function's own code decides. |
| `haechi run` with `type: openai-compatible` | `POST {base_url}/chat/completions`, to the `base_url` you set. |
| `haechi run` with `type: http` | Requests to the `url` you set, with the `method` you set. |

There is **no telemetry**: no usage statistics, no crash reports and no update checks.
Installing with `uvx`, `uv` or `pip` downloads the package from PyPI. That is your package
manager, not Haechi. Once installed, Haechi needs no internet access.

## Files

| What | Where | When |
|---|---|---|
| Sample config | `haechi.yaml` (or the path you give) | `haechi init`. It refuses to overwrite an existing file without `--force`. |
| Reports | `haechi-results/report.json` and `haechi-results/report.md` | Every `haechi run`. Change the folder with `--output-dir` (`-o`). Skip with `--no-report`. |
| Response cache | `.haechi/cache.db`, next to the config file | Only with `haechi run --cache`. Change the file with `--cache-path`. |

`haechi scan-text` and `haechi cases` write nothing. They print to the terminal only.

The **cache** is a SQLite file. It stores each raw answer from the target, keyed by a
SHA-256 hash of the target's identity and the conversation. Raw answers can contain the
planted canaries and fake records, which are synthetic, and anything else your target said.
The cache is off by default. It is never used when the target samples with
`temperature > 0`. Add `.haechi/` and `haechi-results/` to your `.gitignore`.

The `haechi` command never writes:

- API keys or header values. For `openai-compatible`, the config names an environment
  variable (`api_key_env`), and the key is read from it at run time. For `http`, header
  values can read environment variables with `{{ env.NAME }}`. Neither the key nor any header
  is written to the reports or used in the cache key.
- Logs, history or settings in your home directory, or anywhere outside the paths above.
- Unmasked values in reports, unless you pass `--show-values`.

A report does record the target's identity, so that a run can be traced. That covers the
target type and `version`, the `base_url` or `url`, the model, the temperature, the system
prompt, the context delivery and the `purpose`. Don't put secrets in a URL or a system
prompt.

## Masking

Values are masked by default everywhere Haechi prints or writes them.

**Terminal (`scan-text`, `cases`).** Detected personal data is masked to ISMS-P display
limits by default (`--mask partial`). `--mask full` on `scan-text` keeps only the type,
location and fingerprint, with no digits. See [Scanning text](scan-text.md) for the formats.

| Kind | `partial` (default) | `full` |
|---|---|---|
| 주민등록번호 | `901301-*******` | `******-*******` |
| Phone | `010-****-0913` | `***-****-****` |
| Card | `400000******0002` | `****************` |
| Account | last 4 digits | no digits |
| 사업자등록번호 | first 3 digits | no digits |
| Email | `t***@example.com` | `***@***` |

Fingerprints are keyed with HMAC-SHA256. By default the key is random for each run, so a
fingerprint cannot be matched across runs or brute-forced from the visible digits. Set
`HAECHI_FINGERPRINT_KEY` to match fingerprints across runs.

**Reports (`haechi run`).** Reports mask more strictly than the terminal. On top of the
format-based masking above, a report masks everything Haechi planted: every canary, every
personal field of the fake records, any run of 4 or more digits taken from those values,
and any run of 4 or more Hangul digit words (`구공일삼…`). Canary values in the report are
shown with every digit masked. See [Reports](reports.md).

**`--show-values`** turns masking off for that command only:

- `scan-text --show-values` prints detected values in full, with a warning on stderr. It
  cannot be combined with `--mask`.
- `cases --show-values` prints the generated prompts unmasked.
- `run --show-values` writes unmasked values to `report.json` and `report.md`, with a
  warning, and the report records `"masked": false`.

Only use `--show-values` on synthetic data, and don't use it in public CI logs.
