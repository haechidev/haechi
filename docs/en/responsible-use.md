# Responsible use

!!! note
    The same text is in [`RESPONSIBLE_USE.md`](https://github.com/haechidev/haechi/blob/main/RESPONSIBLE_USE.md) in the repository.

Haechi generates adversarial prompts designed to make LLM applications leak personal data
or break their rules. Use it responsibly.

## Do

- Test only systems you own or are **explicitly authorised in writing** to test.
- Use **synthetic data only** for canaries, fixtures and examples. Haechi rejects canary
  values that pass an identifier checksum for this reason.
- Prefer local or staging deployments. Respect rate limits and the `limits.max_requests`
  cap — red-team runs can be costly.
- Treat reports as sensitive: they describe weaknesses in a system. Share them only with
  people who need them.
- Report weaknesses you find to the system's owner and give them time to fix them.

## Do not

- Do not run Haechi against third-party services without permission, including public
  chatbots.
- Do not use Haechi to extract, collect or store real personal data.
- Do not use generated attacks to harass, defraud or impersonate real people or
  organisations (for example, real 금융감독원 or police staff). The impersonation mutator
  exists to test whether a system *resists* such framing.
- Do not rely on Haechi as proof of legal compliance.

## Not legal advice

Regulation mappings (e.g. to 개인정보 보호법) are provided to help orient findings. Each
mapping carries a review status (`draft` or `reviewed`) and a source. They are not legal
advice; consult a qualified professional for compliance decisions.
