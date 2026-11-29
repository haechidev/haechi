# Security policy

## Supported versions

Haechi is pre-1.0. Security fixes are made on the latest release only.

## Reporting a vulnerability

Please **do not open a public issue** for security problems.

Report privately through GitHub's private vulnerability reporting:
**Security → Report a vulnerability** on
[github.com/haechidev/haechi](https://github.com/haechidev/haechi/security/advisories/new).

Please include the Haechi version, a minimal reproduction and the impact you expect.
We aim to acknowledge reports within 7 days and to agree a disclosure timeline with you.

## Scope

In scope, for example:

- Haechi making network calls that the configuration did not ask for.
- Secrets (API keys, canary values) written to logs, caches or reports unmasked when
  masking was expected.
- Code execution from loading a config file, attack pack or mapping file beyond what the
  documented `python` target explicitly allows.
- Detectors or normalisation that can be made to hang (e.g. catastrophic regex
  backtracking).

Out of scope: weaknesses that Haechi *finds* in the systems you test — those belong to
that system's owner.

## Handling of personal data

Haechi is designed to work with synthetic data only. If you ever find real personal data in
this repository (code, tests, fixtures, examples or docs), please report it privately as
above so it can be removed, including from history where possible.
