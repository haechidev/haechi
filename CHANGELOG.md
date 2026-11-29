# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.0.1] - unreleased

### Added

- `haechi scan-text`: detect Korean personal data in text, a file or stdin. Masked output
  by default, `--json`, `--mode loose|strict`, `--no-normalise`; exits 1 when anything is
  found.
- `kr_pii` detectors: 주민등록번호 (with `strict`/`loose` checksum modes, since numbers
  issued from October 2020 have no checksum), 사업자등록번호 (checksum), card numbers
  (Luhn), phone numbers, email, and bank accounts (heuristic).
- Normalisation pipeline: NFKC, invisible-character removal, Hangul jamo recomposition,
  Sino-Korean digit words to digits, separator stripping.
- `haechi init` (sample config) and `haechi run` (config validation only in this release).
- Config schema with Korean/English error messages; canaries that pass an identifier
  checksum are rejected.

[Unreleased]: https://github.com/haechidev/haechi/compare/v0.0.1...HEAD
[0.0.1]: https://github.com/haechidev/haechi/releases/tag/v0.0.1
