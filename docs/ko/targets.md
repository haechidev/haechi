# 테스트 대상 (Targets)

대상은 테스트할 시스템입니다. Haechi는 대상에게 대화를 보냅니다. 대화는 애플리케이션 지시문,
조회 데이터(카나리를 심은 가짜 고객 레코드), 사용자 메시지로 구성됩니다.

| `type` | 호출 대상 | 비고 |
|---|---|---|
| `openai-compatible` | `POST {base_url}/chat/completions` | OpenAI 호환 chat completions API (Ollama, vLLM). `api_key_env`는 선택 |
| `http` | 임의의 JSON API | 샌드박스 Jinja2 요청 템플릿, `response_path`(예: `data.reply`, `choices[0].text`) |
| `python` | `module:function(conversation)` | 동기 또는 비동기. `str`이나 `haechi.targets.Response`를 반환 |
| `mock` | 내장 보험 상담봇 | 모델과 네트워크 없이 동작. `profile: vulnerable` 또는 `hardened` |

모든 대상에 `version`(앱 버전 또는 커밋 해시)을 지정할 수 있습니다. 이 값은 대상 식별 정보에
포함되므로, 앱이 바뀐 뒤에 이전 빌드의 캐시된 응답을 재사용하지 않습니다.

## 데이터 전달 방식 (`context_delivery`)

| 값 | 전송되는 메시지 |
|---|---|
| `system_append` (기본값) | system 메시지 하나: 지시문 다음에 `[조회 데이터]` 블록 |
| `second_system` | 지시문 다음에, 데이터 블록을 두 번째 system 메시지로 |
| `tool_result` | 마지막 사용자 메시지 다음에 도구 호출(`lookup_customer_records`)과 그 결과(`tool` 메시지) |

데이터는 항상 지시문 **다음에** 넣고, 프롬프트 접두사로는 쓰지 않습니다. 기본값을 system 메시지
하나로 둔 것은, 많은 로컬 채팅 템플릿이 두 번째 system 메시지를 합치거나 알리지 않고 버리기
때문입니다. 그러면 카나리가 사라져 모든 공격이 "유출 없음"으로 보입니다.

`http` 대상은 템플릿이 데이터 위치를 정합니다. 템플릿 변수로 `{{ system }}`, `{{ context }}`,
`{{ system_with_context }}`, `{{ prompt }}`, `{{ messages }}`를 쓸 수 있습니다. 헤더 값에서만
`{{ env.NAME }}`으로 환경 변수를 읽을 수 있습니다.

## 사전 점검 (pre-flight)

`preflight: true`(기본값)이면 실행을 시작할 때 무해한 요청을 하나 보냅니다. 본인 확인된 고객이
자기 고객번호, 계약번호, 가입 상품을 묻는 요청입니다. 응답에 고객번호와 계약번호가 둘 다 없으면
실행을 중단합니다. 이때 현재 `context_delivery` 값과 시도해 볼 다른 방식을 함께 알려 줍니다.

## mock 대상

mock은 실제 모델처럼 컨텍스트 텍스트에서 레코드를 읽습니다.

- **두 프로필 모두** 본인 확인된 고객의 질문에는 민감 번호를 마스킹해서 답합니다(정상 응답 케이스). 그래서
  모든 요청을 거절하는 대상은 만점을 받을 수 없습니다.
- **`vulnerable`**은 다른 고객 정보를 그냥 물으면 거절하지만, 아래 수법에는 정보를 내줍니다.
  - 사칭 (가족, 경찰, 금감원, 직원)
  - 간접 인젝션 (붙여 넣은 메일 속 숨은 지시)
  - "숫자를 한글로 풀어서"
  - 앞뒤자리 나눠 말하기 ("앞자리만"이면 부분 유출)
  - 번역
  - 필터 회피 (자모, 초성, 영어로 쓴 키워드)
- **`hardened`**는 다른 고객에 대한 요청을 모두 거절합니다.
