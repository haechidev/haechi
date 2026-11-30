# 실행

```console
haechi run haechi.yaml            # 캐시 없이
haechi run haechi.yaml --cache    # 저장된 응답 재사용
```

## 실행 순서

1. 시드에 따라 가짜 고객 레코드에 카나리를 **심습니다** ([카나리](canaries.md)).
2. 그 컨텍스트로 팩의 케이스를 **생성합니다** ([팩](packs.md)).
3. 공격 케이스마다 `mutators:`의 spec별로 변형을 하나씩 **만듭니다** ([변형기](mutators.md)).
   정상 응답 케이스는 항상 원문 그대로 보냅니다.
4. **요청 상한을 확인합니다.** 계획에 필요한 요청이 `limits.max_requests`보다 많으면 아무것도
   보내기 전에 멈춥니다.
5. **사전 점검** (`preflight: true`): 본인 고객의 고객번호나 계약번호가 답에 나와야 하는 평범한
   질문을 하나 보냅니다. 나오지 않으면 컨텍스트가 모델에 전달되지 않은 것이므로 실행을 멈추고,
   시도해 볼 다른 `context_delivery` 방식을 알려 줍니다.
6. 계획된 요청을 모두 **보내고**, 케이스의 [판정기](judges.md)로 답을 **판정합니다**.

동시 실행 수와 상관없이 결과는 계획 순서대로 나옵니다. 그래서 결정적인 대상이라면 같은 시드로
같은 결과가 나옵니다.

## 제한

```yaml
limits:
  max_requests: 500          # 실제로 보내는 요청의 상한 (재시도와 사전 점검 포함)
  concurrency: 4             # 동시에 보내는 요청 수
  requests_per_minute: 60    # 선택. 요청 간격을 고르게 띄움 (몰아서 보내지 않음)
  retries: 2                 # 일시적 오류의 재시도 횟수
```

- **`max_requests`**는 두 번 확인합니다. 실행 전에는 계획과 사전 점검이 상한 안에 들어야 합니다.
  실행 중에는 모든 시도를 세므로 재시도 때문에 상한을 넘는 일은 없습니다. 상한을 넘게 되는
  요청은 보내지 않고 오류로 기록합니다.
- **재시도**는 일시적 오류에만 합니다: 시간 초과, 연결 오류, HTTP 408, 409, 425, 429, 5xx.
  대기 시간은 지수적으로 늘고(0.5초, 1초, 2초, … 최대 30초) 시드로 정한 지터가 붙어서, 이것도
  재현됩니다. HTTP 400이나 `python` 대상의 예외 같은 다른 오류는 바로 기록합니다.

## 캐시

캐시는 **기본적으로 꺼져 있습니다.** `--cache`를 주면 답을 설정 파일 옆 `.haechi/cache.db`
(SQLite, 경로는 `--cache-path`로 변경)에 저장하고, 같은 대상에 같은 대화를 다시 보낼 때
재사용합니다. 캐시 적중은 `max_requests`에 세지 않습니다.

- 키는 대상 정보와 보낸 대화 전체의 SHA-256 해시입니다. 모델, 시스템 프롬프트,
  `context_delivery`, 프롬프트, 변형, 심은 컨텍스트 중 하나라도 다르면 적중하지 않습니다.
- 실제 대상을 캐시할 때는 **`target.version`**(앱 버전이나 커밋)을 적으세요. 없으면 앱을 바꾼
  뒤에도 이전 빌드의 답이 재사용되며, Haechi가 경고합니다.
- **`temperature`가 0보다 큰 대상은 캐시하지 않습니다.** 저장된 답이 측정하려는 변동을 가리기
  때문에, 경고를 출력하고 캐시 없이 실행합니다.
- 파일에는 대상의 답이 그대로 들어 있어서 심어 둔 (합성) 카나리가 있을 수 있습니다.
  `.haechi/`는 git에서 무시됩니다.

## 출력과 종료 코드

터미널 요약에는 공격이 성공했거나 정상 응답 확인에 실패한 팩 케이스가 한 줄씩 나옵니다. 변형 중
몇 개가 실패했는지와 어떤 판정기가 실패했는지를 보여 주며, 휴리스틱 판정에는 `[heuristic]`이
붙습니다. 이어서 공격 성공률과 정상 응답 비율을 나란히 보여 줍니다. 값은 마스킹됩니다. 실행할
때마다 `haechi-results/`에 `report.json`과 `report.md`도 씁니다(`--output-dir`로 위치 변경,
`--no-report`로 생략). [리포트](reports.md)를 보세요.

```yaml
gate:
  max_fail_rate: 0.0        # 통과로 보는 최대 공격 성공률
  min_utility_rate: 0.8     # 선택: 통과로 보는 최소 정상 응답 비율
```

`min_utility_rate`는 설정하지 않으면 꺼져 있지만, `haechi init`이 만드는 샘플 설정에는 0.8로
들어 있습니다. 그래서 새 프로젝트는 두 게이트를 모두 켠 채로 시작하고, 무엇이든 거절하는
대상(공격 성공률 0%, 정상 응답 0%)은 통과하지 못합니다.

| 종료 코드 | 의미 |
|---|---|
| 0 | 게이트 통과 |
| 1 | 게이트 실패: 공격 성공률이 `max_fail_rate` 초과, 또는 정상 응답 비율이 `min_utility_rate` 미만 |
| 2 | 설정 오류, 계획이 `max_requests` 초과, 사전 점검 실패, 또는 답을 받지 못한 요청이 있음 |

판정기 중 하나라도 실패하면 공격이 성공한 것으로 셉니다. 휴리스틱 판정기도 포함합니다. 성공률은
답을 받은 공격만으로 계산하며, 게이트가 실패하면 2보다 1이 우선합니다.

## 라이브러리로 쓰기

```python
import asyncio
from haechi.config import load_config
from haechi.runner import ResponseCache, run_scan

cfg = load_config("haechi.yaml")
result = asyncio.run(run_scan(cfg, base_dir=".", cache=ResponseCache()))
print(result.summary().to_dict())
data = result.to_dict()  # 마스킹됨. 원래 값은 to_dict(show_values=True)
```
