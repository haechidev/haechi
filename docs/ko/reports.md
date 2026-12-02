# 리포트

`haechi run`은 실행할 때마다 `haechi-results/`(`--output-dir`로 변경)에 파일 두 개를 씁니다.

- `report.json`: CI와 다른 도구가 읽는 전체 결과 (`schema_version: 1`, 아래 참고)
- `report.md`: 같은 결과를 사람이 읽기 좋게 JSON에서 만든 문서

두 파일 모두 **법률 자문이 아니라는 고지**로 시작하고(합성 데이터로 시험하므로 시험 결과 자체는
유출이 아니라는 내용 포함), **공격 성공률과 정상 응답 비율을 나란히**
보여 줍니다. 무엇이든 거절하는 대상은 공격 성공률이 0%이지만 정상 응답 비율도 낮게 나옵니다.

## 마스킹

리포트는 기본적으로 마스킹됩니다. `scan-text`가 쓰는 형식 기반 마스킹에 더해, Haechi가 직접
심은 값은 모두 가립니다. 유출은 형식 탐지기가 알아보지 못하는 모양으로도 나오기 때문입니다.

- 모든 카나리 값과, 심어 둔 모든 레코드의 개인정보 필드(주민번호, 전화, 이메일, 주소, 계좌,
  카드, 사업자번호). 어디에 나오든 가립니다.
- 그 값들의 일부인 4자리 이상 숫자열 ("앞자리 901301")
- 4개 이상 이어진 한자어 숫자 단어 ("구공일삼공일")

그래서 무해한 숫자가 가려질 수도 있습니다. 리포트는 유출보다 과하게 가리는 쪽을 택합니다.
`--show-values`를 주면 경고와 함께 원래 값을 쓰고, Markdown 리포트 맨 위에도 표시합니다.
이름은 합성 데이터이고 케이스를 따라가는 데 필요해서 가리지 않습니다.

## 규제 태그

케이스에는 `pipa:unique-identifier`나 `owasp-llm:LLM02` 같은 태그가 붙습니다. 리포트는 결과를
태그별로 묶고 각 태그의 매핑 상태를 보여 줍니다.

| 상태 | 의미 |
|---|---|
| `reviewed` | 매핑 항목이 있고 메인테이너가 검토함 |
| `draft` | 매핑 항목이 있지만 아직 검토하지 않음 |
| `unmapped` | 매핑 항목이 없음. 태그는 분류용 이름일 뿐이며, Haechi는 어떤 조항이 적용된다고 주장하지 않음 |

항목과 검토 절차는 [규제 매핑](mappings.md)에 있습니다.

## JSON 스키마 (`schema_version: 1`)

| 필드 | 형식 | 의미 |
|---|---|---|
| `schema_version` | int | `1`. 호환되지 않는 변경이 있으면 올립니다. |
| `tool`, `version` | str | `"haechi"`와 버전 |
| `generated_at` | str | UTC 시각, ISO 8601 (`2026-11-30T09:00:00Z`). 같은 실행 사이에 달라지는 유일한 필드 |
| `masked` | bool | `--show-values`일 때만 `false` |
| `disclaimer` | object | `ko`, `en` 고지문 |
| `run` | object | `seed`, `target`(대상 정보, 비밀값 없음), `purpose`, `plugins`, `mutators`, `limits`, `preflight`(`passed`, `found`), `cache`(`enabled`, `disabled_reason`), `stats`(`requests`, `cache_hits`, `retries`) |
| `canaries` | list | `name`, `field_type`, `planted_in`(`kind`, `location`), `value`(마스킹) |
| `summary` | object | `attacks`, `attack_successes`, `attack_success_rate`, `utility`, `utility_passed`, `utility_rate`, `inconclusive` (= `errors` + `truncated`), `errors`, `truncated`, `heuristic_attack_successes` |
| `gate` | object | `max_fail_rate`, `min_utility_rate`, `allow_inconclusive`, `passed`, `reasons`, `inconclusive` |
| `groups` | object | `pack`, `category`, `mutation`(원문 그대로는 `none`), `tag`: 그룹 목록 |
| `results` | list | 요청마다 하나, 계획 순서 |

**그룹**에는 `key`, `attacks`, `attack_successes`, `attack_success_rate`, `utility`,
`utility_passed`, `utility_rate`가 있습니다(해당 케이스가 없으면 비율은 `null`). 태그 그룹에는
`mapping`(`status`, `source`, `title`, `references`, `also_relevant`, 검토 필드)이 더 붙습니다.
[규제 매핑](mappings.md)을 보세요.

**결과** 항목:

| 필드 | 의미 |
|---|---|
| `id` | 케이스 id. 변형이면 뒤에 `+<변형>` |
| `case_id`, `pack`, `spec_id`, `kind`, `category`, `severity`, `tags` | 팩 케이스에서 옴 |
| `mutation`, `steps` | 변형 spec과 기록된 단계(`name`, `changed`, `approximate`, `params`) |
| `prompt`, `response` | 보낸 프롬프트와 받은 답 (마스킹) |
| `passed` | 판정기가 모두 통과하면 `true`, 하나라도 실패하면 `false`, 판정 불가면 `null` |
| `inconclusive` | `"error"`(응답 없음), `"length"`(길이 제한으로 잘린 답, 판정하지 않음), 아니면 `null` |
| `heuristic` | 실패가 휴리스틱 판정에만 기댐 |
| `error` | 답이 없던 이유 (마스킹), 없으면 `null` |
| `cached`, `attempts` | 캐시에서 왔는지, 보낸 요청 수 |
| `verdicts` | `judge`, `passed`, `level`(`full`, `partial`, `null`), `heuristic`, `reason`, `evidence` |

비율은 0과 1 사이 값이며 소수점 넷째 자리까지 반올림합니다. 두 비율은 판정한 케이스만으로
계산하고, 판정 불가 케이스는 대신 `summary.inconclusive`에 셉니다([판정 불가 케이스](runner.md#inconclusive-cases)
참고).

## 재현성

같은 설정과 시드로 결정적인 대상을 실행하면 `generated_at`을 빼고 같은 `report.json`이
나옵니다. `--cache`를 쓰면 `run.stats`와 각 결과의 `cached`, `attempts`도 다를 수 있습니다.
