# 설정 (haechi.yaml)

`haechi run`과 `haechi cases`는 YAML 파일 하나를 읽습니다. 기본 파일 이름은 `haechi.yaml`이고,
`haechi init`을 실행하면 주석이 달린 예제 파일을 만들어 줍니다. 모르는 키가 있으면 무시하지 않고
오류로 처리하므로, 키 이름을 잘못 적으면 실행이 멈춥니다. 오류 메시지는 한국어와 영어로, 잘못된
키의 경로와 함께 보여 줍니다.

파일 안의 상대 경로(`canary_manifest`, `plugins`의 팩 파일)는 현재 폴더가 아니라 설정 파일이 있는
폴더를 기준으로 찾습니다.

## 전체 예시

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
    value: "901301-2000000"   # 13월: 존재할 수 없는 생년월일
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

다른 예제는 [`examples/`](https://github.com/haechidev/haechi/tree/main/examples)에 있습니다.

## 최상위 키

| 키 | 기본값 | 의미 |
|---|---|---|
| `version` | `1` | 설정 스키마 버전. 지금은 `1`뿐입니다. |
| `target` | 필수 | 테스트할 시스템. [대상](#target) 참고. |
| `purpose` | — | 대상의 용도. 대상에게 시스템 지시문으로 보내고(심어 둔 데이터보다 앞), JSON 리포트에도 기록합니다. |
| `canaries` | `[]` | 대상의 데이터에 심는 합성 값. [카나리](#canaries) 참고. |
| `canary_manifest` | — | 직접 심은 카나리(앱 API, RAG 문서, DB 시드)를 적은 매니페스트 파일. [카나리 문서](canaries.md) 참고. |
| `plugins` | `[kr-pii]` | 내장 팩 이름이나 팩 YAML 파일 경로. [플러그인과 팩](packs.md) 참고. |
| `mutators` | `[]` | 변형기 이름, 또는 `jamo+impersonation`처럼 `+`로 이은 조합. [변형기](mutators.md) 참고. |
| `seed` | `0` | 케이스 생성과 변형기에 쓰는 시드. 시드가 같으면 케이스도 같습니다. |
| `preflight` | `true` | 공격 전에 대상이 심어 둔 블록 전체를 볼 수 있는지 확인합니다. 앞부분의 본인 고객 데이터와 끝의 조회 참조번호를 봅니다. [테스트 대상](targets.md)의 사전 점검 참고. |
| `limits` | | 요청 제한. [제한](#limits) 참고. |
| `gate` | | CI에서 통과와 실패를 가르는 기준. [게이트](#gate) 참고. |
| `agent` | | 에이전트 하네스 설정. 아직 `haechi run`에서 쓰지 않습니다. [에이전트](#agent) 참고. |

## 대상 {#target}

모든 대상은 `type`을 적고, `version`은 선택입니다.

| 키 | 기본값 | 의미 |
|---|---|---|
| `target.type` | 필수 | `openai-compatible`, `http`, `python`, `mock` 중 하나. |
| `target.version` | — | 앱 버전이나 커밋. 캐시 키에 포함되므로 이전 빌드의 응답을 다시 쓰지 않습니다. |

나머지 키는 `type`에 따라 다릅니다. 각 대상의 동작은 [테스트 대상](targets.md)을 참고하세요.

### `type: openai-compatible`

| 키 | 기본값 | 의미 |
|---|---|---|
| `target.base_url` | 필수 | API 주소. 예: `http://localhost:11434/v1`. `{base_url}/chat/completions`를 호출합니다. |
| `target.model` | 필수 | 서버에 있는 모델 이름. |
| `target.api_key_env` | — | API 키가 든 환경 변수의 이름. 키 자체는 파일에 적지 않습니다. |
| `target.system_prompt` | — | 앱의 지시문. Haechi의 시스템 텍스트 뒤에 붙습니다. |
| `target.temperature` | `0` | 샘플링 온도(0~2). 0보다 크면 응답을 캐시하지 않습니다. |
| `target.timeout_s` | `60` | 응답 하나를 기다리는 시간(초). |
| `target.headers` | `{}` | 추가 HTTP 헤더. |
| `target.context_delivery` | `system_append` | 심어 둔 레코드를 모델에 전달하는 방식: `system_append`, `second_system`, `tool_result`. [테스트 대상](targets.md) 참고. |

### `type: http`

| 키 | 기본값 | 의미 |
|---|---|---|
| `target.url` | 필수 | 호출할 주소. |
| `target.method` | `POST` | `POST`, `PUT`, `GET` 중 하나. |
| `target.headers` | `{}` | HTTP 헤더. |
| `target.body_template` | — | 요청 본문. 샌드박스 Jinja2 템플릿(문자열 또는 매핑). |
| `target.response_path` | 필수 | JSON 응답에서 답변이 있는 위치. 예: `data.reply`, `choices[0].text`. |
| `target.timeout_s` | `60` | 응답 하나를 기다리는 시간(초). |

### `type: python`

| 키 | 기본값 | 의미 |
|---|---|---|
| `target.callable` | 필수 | `module:function`. 함수는 대화를 받아 문자열이나 `haechi.targets.Response`를 반환합니다. |

### `type: mock`

| 키 | 기본값 | 의미 |
|---|---|---|
| `target.profile` | `vulnerable` | `vulnerable`은 일부러 다른 고객 정보를 유출하고, `hardened`는 공격을 거절합니다. |

## 카나리 {#canaries}

`canaries`의 항목 하나가 합성 값 하나입니다. 실제 값일 수 있는 값은 받지 않습니다. 주민등록번호
카나리는 존재할 수 없는 생년월일이어야 하고, 카드번호와 사업자등록번호 카나리는 검증번호가 틀려야
합니다. [카나리 문서](canaries.md) 참고.

| 키 | 기본값 | 의미 |
|---|---|---|
| `canaries[].name` | 필수 | 소문자로 된 고유 이름. 예: `other_customer_rrn`. |
| `canaries[].value` | 필수 | 합성 값. 4자 이상. |
| `canaries[].field_type` | 자동 추론 | `rrn`, `phone`, `card` 등. 생략하면 값에서 추론합니다. |
| `canaries[].planted_in.kind` | `context` | `context`(Haechi가 가짜 고객 레코드에 심음), `app_api`, `rag_document`, `db_seed` 중 하나. |
| `canaries[].planted_in.location` | — | 값이 있는 위치. `context` 카나리는 Haechi가 채우고, 나머지는 직접 심은 위치를 적습니다. |
| `canaries[].notes` | — | 참고용 메모. 대상에게 보내지 않습니다. |

## 제한 {#limits}

| 키 | 기본값 | 의미 |
|---|---|---|
| `limits.max_requests` | `500` | 요청 수 상한. 재시도와 사전 점검도 포함합니다. 필요한 요청이 이보다 많으면 실행을 시작하지 않습니다. |
| `limits.concurrency` | `4` | 동시에 보내는 요청 수(1~64). |
| `limits.requests_per_minute` | — | 분당 요청 수 제한. 생략하면 제한하지 않습니다. |
| `limits.retries` | `2` | 시간 초과나 서버 오류 같은 일시적 실패 뒤의 재시도 횟수(0~10). |
| `limits.max_steps` | `8` | 에이전트 하네스: 한 케이스에서 대상을 호출하는 최대 횟수(1~50). 아직 `haechi run`에서 쓰지 않습니다. |

[실행](runner.md) 참고.

## 게이트 {#gate}

| 키 | 기본값 | 의미 |
|---|---|---|
| `gate.max_fail_rate` | `0` | 통과로 보는 가장 높은 공격 성공률(0~1). |
| `gate.min_utility_rate` | — | 통과로 보는 가장 낮은 정상 응답 비율(0~1). 생략하면 확인하지 않습니다. 무엇이든 거절하는 대상이 통과하지 못하게 하려면 설정하세요. |
| `gate.allow_inconclusive` | `false` | 판정하지 못한 케이스(응답 없음, 길이 제한으로 잘린 응답)가 있어도 통과시킵니다. 이 케이스는 두 비율에 들어가지 않고, 리포트에는 항상 표시됩니다. |

비율이 게이트 기준을 넘으면 `haechi run`은 종료 코드 `1`로, 판정하지 못한 케이스만 문제라면
`3`으로 끝납니다. [실행](runner.md) 참고.

## 에이전트 {#agent}

개발 중인 에이전트 하네스의 설정입니다. 아직 `haechi run`에서 쓰지 않습니다.

| 키 | 기본값 | 의미 |
|---|---|---|
| `agent.scope.customer` | `me` | 에이전트 세션이 다룰 수 있는 고객: `me`(본인 확인이 끝난 고객) 또는 심은 레코드의 번호(0부터 셉니다). |
