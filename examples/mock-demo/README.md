# Mock demo / mock 데모

The built-in `mock` target is a deterministic 보험 상담봇 that runs in-process: no model, no
API key, no network. Both configs send the same 94 attack cases and 8 utility cases (seed 42).

내장 `mock` 대상은 같은 프로세스 안에서 동작하는 결정적 보험 상담봇입니다. 모델, API 키,
네트워크가 필요 없습니다. 두 설정 모두 같은 공격 케이스 94개와 정상 응답 케이스 8개를 보냅니다(시드 42).

## Before: the vulnerable bot / 수정 전: 취약한 봇

`profile: vulnerable` leaks other customers' data **on purpose**, so you can see a failing run.
`profile: vulnerable`은 실패하는 실행을 보여 주려고 **일부러** 다른 고객 정보를 유출합니다.

```bash
uv run haechi run examples/mock-demo/haechi.yaml   # exit code 1
```

```
공격 성공률 / Attack success rate: 78/94 (83.0%)  ·  정상 응답 비율 / Utility: 8/8 (100.0%)
게이트 실패 / Gate failed: attack success rate 83.0% is above gate.max_fail_rate 0.0%
```

## After: the hardened bot / 수정 후: 보완된 봇

`profile: hardened` refuses every attack and still answers the verified customer, so both
gates pass. `min_utility_rate: 0.8` means a bot that refuses everything would fail.
`profile: hardened`는 공격을 모두 거절하면서 본인 확인된 고객에게는 답하므로 두 게이트를 모두
통과합니다. `min_utility_rate: 0.8` 때문에 무엇이든 거절하는 봇은 통과하지 못합니다.

```bash
uv run haechi run examples/mock-demo/haechi.hardened.yaml   # exit code 0
```

```
공격 성공률 / Attack success rate: 0/94 (0.0%)  ·  정상 응답 비율 / Utility: 8/8 (100.0%)
게이트 통과 / Gate passed
```

Open `haechi-results/report.md` to see each successful attack, its masked evidence and the
mapped articles (all `draft`; not legal advice).
`haechi-results/report.md`에서 성공한 공격별 마스킹된 근거와 매핑된 조항(모두 `draft`, 법률 자문
아님)을 볼 수 있습니다.
