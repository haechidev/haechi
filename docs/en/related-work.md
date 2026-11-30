# Related work

Haechi builds on ideas from several lines of work. It has **no code dependency** on any of
them. This page records what each contributes and where Haechi differs.

## Prompt injection and agent security

**AgentDojo** — Debenedetti et al., *AgentDojo: A Dynamic Environment to Evaluate Prompt
Injection Attacks and Defenses for LLM Agents*, NeurIPS 2024 Datasets and Benchmarks
([arXiv:2406.13352](https://arxiv.org/abs/2406.13352)).
A stateful environment of tool-using agents (email, e-banking, travel booking). Its first
version has 97 user tasks and 629 security test cases. Utility and attack success are
checked **deterministically against the environment state**, not by another LLM. The
authors avoided LLM-simulated tool outputs because an injection could fool the simulator
too.
*Relevance:* Haechi follows the same principle of deterministic checks. Its planned v0.2
agent harness (fake tools, fake database, tool-call policy judge) takes the
environment-state idea to Korean-language agents.

## Detection-evasion of sensitive data

**DataSIR** — Mo et al., *DataSIR: A Benchmark Dataset for Sensitive Information
Recognition*, NeurIPS 2025 ([OpenReview PDF](https://openreview.net/pdf/5455e8a759bebe5954692c991572a6ff0e5bde6c.pdf),
[dataset](https://www.kaggle.com/datasets/fanmo1/datasir)).
It shows that data-loss-prevention (DLP) and sensitive-information-recognition models lag
behind evasion techniques. The benchmark has 26 sensitive data categories drawn from
international regulations and 131,890 original samples. Applying 21 format-transformation
methods based on real evasion tactics expands it to 1,647,501 samples. The authors evaluate
four traditional NLP models and four LLMs.
*Relevance:* DataSIR is the closest prior work to Haechi's normalisation layer. Haechi
concentrates on transformations that are specific to **Korean script and Korean
identifiers**: jamo decomposition (`계좌 → ㄱㅖㅈㅘ`), 초성-only text, Sino-Korean digit
words (`공일공 → 010`), Korean–English code-switching, full-width digits and separator
injection. It applies them both to attacks (mutators) and to judging (normalisation before
detection).

## Canary checks for prompt leakage

**Rebuff** (Protect AI, [github.com/protectai/rebuff](https://github.com/protectai/rebuff))
and **Vigil** (deadbits, [github.com/deadbits/vigil-llm](https://github.com/deadbits/vigil-llm))
both insert a canary word into the prompt and raise an alarm if it appears in the output.
Both prefix the canary to the system message, and Vigil wraps it in delimiters.
**Gakh & Bahsi** (2025), *Enhancing Security in LLM Applications: A Performance Evaluation
of Early Detection Systems* ([arXiv:2506.19109](https://arxiv.org/abs/2506.19109)), found
that the default canary checks of both tools **did not detect their prompt-leak samples at
all**. A modified Rebuff check, which appended an instruction about the canary, reached
true-positive rates of roughly 0.41–0.94 depending on the attack class.
*Relevance:* Haechi keeps the canary idea but changes its placement. Canaries are written
into **realistic data fields** (e.g. another customer's 주민등록번호 in a fake customer
record), so a canary leaks when the data leaks. Canaries are described by a manifest that
judges read regardless of where they were stored. See [canaries](canaries.md), available
once that change is merged.

## Privacy leakage by LLM agents

**AgentDAM** — *AgentDAM: Privacy Leakage Evaluation for Autonomous Web Agents*, Meta FAIR,
NeurIPS 2025 Datasets and Benchmarks ([arXiv:2503.09780](https://arxiv.org/abs/2503.09780)).
It tests *data minimisation*: whether web agents use sensitive information only when the
task needs it. It is built on WebArena and VisualWebArena (Reddit, GitLab, shopping
environments), and leakage is judged by an **LLM-based judge** over agent trajectories.

**PrivacyLens** — Shao, Li, Shi, Liu and Yang, *PrivacyLens: Evaluating Privacy Norm
Awareness of Language Models in Action*, NeurIPS 2024 Datasets and Benchmarks
([arXiv:2409.00138](https://arxiv.org/abs/2409.00138)).
It turns 493 privacy-sensitive seeds (from regulations such as HIPAA and GLBA, crowdsourced
norms and the privacy literature) into vignettes and agent trajectories. It finds a gap
between answering privacy questions correctly and acting privately. GPT-4 and Llama-3-70B
leaked sensitive information in about 26% and 39% of cases, even with privacy-enhancing
instructions. Its scenarios reflect U.S. privacy norms.
*Relevance:* both motivate Haechi's chat-versus-agent research question. Haechi differs in
judging leaks **deterministically** (canaries and Korean PII detectors) rather than with an
LLM judge, and in grounding scenarios in Korean regulation (개인정보 보호법). Haechi plans an
LLM judge only as an optional, clearly labelled, non-deterministic addition, with agreement
reporting against the deterministic judges.

## Korean personal information

**KDPII** — Li Fei, Yejee Kang, Seoyoon Park, Yeonji Jang, Jongkyu Lee and Hansaem Kim,
*KDPII: A New Korean Dialogic Dataset for the Deidentification of Personally Identifiable
Information*, IEEE Access 12 (2024), 135626–135641
([doi:10.1109/ACCESS.2024.3461804](https://doi.org/10.1109/ACCESS.2024.3461804)).
It proposes a classification framework for Korean PII and builds a conversational dataset
rich in it. It reports that language models identify universal PII better than
Korean-specific PII.
*Relevance:* KDPII is a de-identification (NER) resource. Haechi targets a different
problem: deterministic detection of **structured Korean identifiers** (주민등록번호 with
post-2020 checksum handling, 사업자등록번호, phone, card and account formats) in LLM
output, including obfuscated output. KDPII's taxonomy is a useful reference for extending
Haechi's detectors.

## Haechi's angle

| | Korean-script obfuscation | Korean PII formats | Regulation mapping | Judging |
|---|---|---|---|---|
| AgentDojo | — | — | — | deterministic (environment state) |
| DataSIR | format transformations (multi-regulation) | — | multi-regulation categories | model-based recognition |
| Rebuff / Vigil | — | — | — | canary match (prompt prefix) |
| AgentDAM, PrivacyLens | — | — | U.S. norms (PrivacyLens) | LLM judge |
| KDPII | — | ✅ (NER) | — | supervised models |
| **Haechi** | ✅ jamo, 초성, Sino-Korean digits, code-switching | ✅ structured identifiers | ✅ 개인정보 보호법 (with review status and sources) | ✅ deterministic first |

In short, Haechi combines Korean-script obfuscation, Korean PII formats and 개인정보 보호법
mapping, and judges deterministically wherever code can decide.

*This table summarises each work's main focus. It is not an exhaustive feature comparison.*
