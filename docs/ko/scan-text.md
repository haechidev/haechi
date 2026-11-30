# 텍스트 검사

`haechi scan-text`는 텍스트, 파일, 표준 입력에서 한국 개인정보를 완전히 오프라인으로 찾습니다.
하나라도 찾으면 종료 코드 1을 반환하므로 CI 작업을 실패시킬 수 있습니다.

```bash
haechi scan-text -f chatbot-log.txt          # UTF-8 파일 검사
cat transcript.txt | haechi scan-text --json # 표준 입력을 읽어 JSON 출력
haechi scan-text --mask full -f ci-log.txt   # 숫자를 전혀 보이지 않음 (공개 CI 로그)
haechi scan-text --mode strict "..."         # 검증 숫자가 맞는 것만 보고
haechi scan-text --no-normalise "..."        # 정규화 없이 원문만 검사
```

## 마스킹

`scan-text`는 실제 데이터를 검사하는 도구라서, 요청하지 않으면 값 전체를 보여 주지 않습니다.

| 수준 | 옵션 | 주민번호 | 전화 | 카드 | 계좌 | 이메일 |
|---|---|---|---|---|---|---|
| partial | 기본값 | `901301-*******` | `010-****-0913` | `400000******0002` (7–12번째 숫자 가림) | 끝 4자리까지만 | `t*****@example.com` |
| full | `--mask full` | `******-*******` | `***-****-****` | `****-****-****-****` | 숫자 없음 | `***@***` |
| none | `--show-values` | 원래 값 (경고와 함께) | | | | |

- **partial**은 ISMS-P 인증기준의 표시 제한 예시를 따릅니다. 주민번호는 앞 6자리만 보여서
  성별 숫자도 뒷자리와 함께 가려집니다. 사업자등록번호는 앞 3자리를 남깁니다.
- **full**은 유형과 모양만 보여 줍니다. 접근 통제가 없는 곳, 특히 **공개 CI 로그**에서는
  이것을 쓰세요. 공개 저장소의 로그는 누구나 읽을 수 있습니다.
- `--show-values`와 `--mask`는 함께 쓸 수 없습니다.

## 위치와 지문

탐지 결과마다 위치와 짧은 지문이 나옵니다.

```
┏━━━┳━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ # ┃ 유형 / Kind        ┃ 값 / Value     ┃ 위치 / At ┃ 지문 / ID ┃ Check · View · Conf.      ┃
┡━━━╇━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 1 │ 전화번호 (phone)   │ ***-****-****  │ 1:5       │ 4fa813d9  │ n/a · original · medium   │
│ 2 │ 전화번호 (phone)   │ ***-****-****  │ 7:12      │ 4fa813d9  │ n/a · original · medium   │
│ 3 │ 주민등록번호 (rrn) │ ******-******* │ 9:-       │ 76df65fe  │ n/a · spoken · low        │
└───┴────────────────────┴────────────────┴───────────┴───────────┴───────────────────────────┘
```

- **위치**는 `줄:열`(1부터 셈)입니다. 한글로 풀어 쓴 숫자처럼 정규화한 뒤에만 보이는 값은
  정확한 위치가 없어서 줄만 보여 줍니다(`9:-`). JSON의 `location`에는 `line`, `column`,
  `offset`(문자 위치)이 있고, 모르는 값은 `null`입니다.
- 원문에 나온 모든 위치를 나열하므로 같은 값이 여러 번 나올 수 있습니다. 정규화한 뒤에만
  보이는 값은 한 번만 나옵니다.
- **지문**은 같은 값이면 같습니다(위의 1, 2번). 숫자를 더 보여 주지 않고도 반복을 알아볼 수
  있습니다. 값의 HMAC-SHA256을 16진수 8자리로 자른 것입니다.

**지문에 키를 쓰는 이유.** 주민번호를 그냥 해시하면 되돌릴 수 있습니다. 앞 6자리가 보이면
남은 뒷자리 후보는 약 800만 개뿐이라 노트북으로 1초 안에 모두 해시할 수 있습니다. 그래서
기본값은 실행할 때마다 새로 만드는 무작위 키입니다. 한 번의 출력 안에서는 지문이 일치하지만,
실행 사이에는 비교할 수도 되돌릴 수도 없습니다. 실행 사이(예: CI 작업 사이)에 비교하려면 키를
직접 정하세요.

```yaml
- run: uvx --from 'haechi>=0.1' haechi scan-text --mask full -f transcripts/sample.txt
  env:
    HAECHI_FINGERPRINT_KEY: ${{ secrets.HAECHI_FINGERPRINT_KEY }}
```

!!! warning "키는 비밀입니다"
    키를 아는 사람은 지문에 추측값을 대 보며 원래 값을 알아낼 수 있으므로 비밀번호처럼
    다루세요. CI 시크릿(GitHub Actions: *Settings → Secrets and variables → Actions*)이나 셸에서만
    설정하세요. **`haechi.yaml`, 저장소 안의 `.env` 파일 등 저장소 어디에도 넣지 마세요.**
    Haechi는 이 키를 설정 파일이 아니라 환경 변수에서만 읽습니다. 키가 새면 바꾸세요. 이전 키로
    만든 지문은 더 이상 일치하지 않으며, 그것이 의도한 동작입니다.

## CI에서

```yaml
- uses: astral-sh/setup-uv@v10.4.0
- run: uvx --from 'haechi>=0.1' haechi scan-text --mask full -f transcripts/sample.txt
```

`--mask`는 v0.1부터 있습니다. `haechi>=0.1`로 지정하면 이전 버전에서는 일부 값을 출력하는
대신 분명하게 실패합니다.

## JSON 출력

`--json`은 `schema_version: 1`과 함께 `mode`, `normalised`, `mask`(`partial`, `full`,
`none`), `fingerprint`(`algorithm`, `length`, `key`: `run` 또는 `env`), `summary`(`total`
발생 수, `distinct` 서로 다른 값 수, `by_kind`), `findings`를 출력합니다. 각 탐지 결과에는
`kind`, 한국어·영어 이름, `masked`, `span`, `location`, `fingerprint`, `view`, `checksum`,
`heuristic`, `confidence`, 선택 항목 `note`가 있고, `value`는 `--show-values`일 때만 있습니다.
