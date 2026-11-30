# 데이터 처리

Haechi가 네트워크로 무엇을 보내는지, 디스크에 무엇을 쓰는지, 값을 어떻게 가리는지 설명합니다.
코드를 보고 작성했으며, 여기 적은 기본값이 코드에서 바뀌면 `tests/docs/test_claims.py`가
실패합니다.

**요약:** 텔레메트리는 없습니다. 설정한 대상에만 연결하고, 리포트는 `haechi-results/`에,
캐시는 `--cache`를 줄 때만 `.haechi/cache.db`에 씁니다. `--show-values`를 주지 않으면 탐지한
값과 심어 둔 값을 가립니다.

## 네트워크

Haechi는 `haechi run`을 실행하는 동안, 설정 파일에 적은 대상에만 네트워크 요청을 보냅니다.
공격 전에 하는 사전 점검(pre-flight)도 여기에 포함되며 `limits.max_requests`에 함께 셉니다.

| 명령 또는 대상 | 네트워크 요청 |
|---|---|
| `haechi scan-text` | 없음 |
| `haechi init`, `haechi cases` | 없음 |
| `type: mock`으로 `haechi run` | 없음. mock 대상은 같은 프로세스 안에서 동작합니다. |
| `type: python`으로 `haechi run` | Haechi가 보내는 요청은 없음. 같은 프로세스에서 지정한 함수를 호출하므로, 네트워크 사용 여부는 그 함수의 코드에 달려 있습니다. |
| `type: openai-compatible`로 `haechi run` | 설정한 `base_url`로 `POST {base_url}/chat/completions` |
| `type: http`로 `haechi run` | 설정한 `url`로, 설정한 `method`의 요청 |

**텔레메트리는 없습니다.** 사용 통계, 오류 보고, 업데이트 확인을 보내지 않습니다.
`uvx`, `uv`, `pip`로 설치할 때 PyPI에서 패키지를 내려받는 것은 패키지 관리자가 하는 일이고,
설치한 뒤에는 인터넷 연결 없이 동작합니다.

## 파일

| 무엇 | 위치 | 언제 |
|---|---|---|
| 예제 설정 | `haechi.yaml` (또는 지정한 경로) | `haechi init`. 파일이 이미 있으면 `--force` 없이는 덮어쓰지 않습니다. |
| 리포트 | `haechi-results/report.json`, `haechi-results/report.md` | `haechi run`을 실행할 때마다. `--output-dir`(`-o`)로 폴더 변경, `--no-report`로 생략 |
| 응답 캐시 | 설정 파일 옆 `.haechi/cache.db` | `haechi run --cache`일 때만. `--cache-path`로 파일 변경 |

`haechi scan-text`와 `haechi cases`는 파일을 쓰지 않고 터미널에만 출력합니다.

**캐시**는 SQLite 파일입니다. 대상의 식별 정보와 대화 내용의 SHA-256 해시를 키로, 대상이 보낸
원래 답을 그대로 저장합니다. 이 답에는 심어 둔 카나리와 가짜 레코드(모두 합성 값)뿐 아니라
대상이 말한 다른 내용도 들어갈 수 있습니다. 캐시는 기본적으로 꺼져 있고, 대상이
`temperature > 0`으로 샘플링하면 쓰지 않습니다. `.haechi/`와 `haechi-results/`는
`.gitignore`에 추가하세요.

`haechi` 명령이 쓰지 않는 것:

- API 키와 헤더 값. `openai-compatible`은 설정 파일에 환경 변수 이름(`api_key_env`)만 적고,
  키는 실행할 때 그 변수에서 읽습니다. `http`의 헤더 값은 `{{ env.NAME }}`으로 환경 변수를
  읽을 수 있습니다. 키와 헤더는 리포트에 쓰지 않고 캐시 키에도 넣지 않습니다.
- 홈 디렉터리의 로그, 기록, 설정. 위에 적은 경로 밖에는 아무것도 쓰지 않습니다.
- `--show-values`를 주지 않았을 때 리포트의 원래 값

다만 실행을 추적할 수 있도록, 리포트에는 대상의 식별 정보가 들어갑니다. 대상 유형과 `version`,
`base_url` 또는 `url`, 모델, temperature, system 프롬프트, 컨텍스트 전달 방식, `purpose`입니다.
URL이나 system 프롬프트에 비밀값을 넣지 마세요.

## 마스킹

Haechi가 값을 출력하거나 파일에 쓸 때는 기본적으로 항상 가립니다.

**터미널(`scan-text`, `cases`).** 탐지한 개인정보는 기본적으로 ISMS-P 표시 제한에 맞춰
가립니다(`--mask partial`). `scan-text`에 `--mask full`을 주면 숫자 없이 유형·위치·지문만
남깁니다. 형식은 [텍스트 검사](scan-text.md)를 참고하세요.

| 종류 | `partial` (기본값) | `full` |
|---|---|---|
| 주민등록번호 | `901301-*******` | `******-*******` |
| 전화번호 | `010-****-0913` | `***-****-****` |
| 카드번호 | `400000******0002` | `****************` |
| 계좌번호 | 끝 4자리 | 숫자 없음 |
| 사업자등록번호 | 앞 3자리 | 숫자 없음 |
| 이메일 | `t***@example.com` | `***@***` |

지문은 HMAC-SHA256에 키를 써서 만듭니다. 기본 키는 실행마다 무작위로 새로 만들기 때문에,
실행 사이에 지문을 비교하거나 보이는 숫자로부터 원래 값을 대입해 찾아낼 수 없습니다.
실행 사이에 비교하려면 `HAECHI_FINGERPRINT_KEY`를 설정하세요.

**리포트(`haechi run`).** 리포트는 터미널보다 더 많이 가립니다. 위의 형식별 마스킹에 더해,
Haechi가 직접 심은 값을 모두 가립니다. 모든 카나리, 가짜 레코드의 모든 개인정보 필드, 그 값에서
나온 4자리 이상 숫자 조각, 4개 이상 이어진 한글 숫자 단어(`구공일삼…`)입니다. 리포트에 적는
카나리 값은 숫자를 모두 가립니다. [리포트](reports.md)를 참고하세요.

**`--show-values`** 는 그 명령에서만 마스킹을 끕니다.

- `scan-text --show-values`: 탐지한 값을 그대로 출력하고 표준 오류에 경고를 냅니다.
  `--mask`와 함께 쓸 수 없습니다.
- `cases --show-values`: 생성한 프롬프트를 가리지 않고 출력합니다.
- `run --show-values`: 경고와 함께 `report.json`과 `report.md`에 원래 값을 쓰고, 리포트에
  `"masked": false`를 남깁니다.

`--show-values`는 합성 데이터에만 쓰고, 공개 CI 로그에서는 쓰지 마세요.
