# 규제 매핑

케이스에는 `pipa:unique-identifier` 같은 태그가 붙습니다. **매핑**은 태그가 어느 조항과 *관련될 수
있는지* 알려 주고, 조문을 인용하고, 사람이 그 매핑을 검토했는지 기록합니다. 결과를 해석할 때
참고하는 자료이며 **법적 판단도, 법률 자문도 아닙니다**. Haechi는 합성 데이터로 시험하므로 시험
결과 자체는 유출이 아니며, 리포트는 이 점을 법률 자문이 아니라는 고지 옆에 밝힙니다.

매핑은 Haechi와 함께 `src/haechi/mappings/`에 들어 있습니다.

| 파일 | 대상 | 출처 |
|---|---|---|
| `pipa.yaml` | 개인정보 보호법 (주 범위) | [국가법령정보센터](https://www.law.go.kr/법령/개인정보보호법), 법률 제21445호 (2026. 3. 10. 공포, 2026. 9. 11. 시행) |
| `owasp-llm.yaml` | OWASP Top 10 for LLM Applications (보조) | [OWASP Gen AI Security Project](https://genai.owasp.org/top-10-for-llm-applications-2026/), 2026년판 |

## 현재 항목

항목은 검토 전까지 **`draft`**입니다. 개인정보 보호법 항목은 2026-12-06에 메인테이너가 법률
제21445호를 기준으로 검토했습니다(법률 전문가의 검토는 아님). OWASP 항목은 `draft`입니다.

| 태그 | 상태 | 조항 |
|---|---|---|
| `pipa:personal-data-leak` | reviewed | 제29조 (안전조치의무), 제34조제1항·제4항 (유출등의 통지ㆍ신고). 함께 볼 수 있는 조항: 제17조제1항, 제18조제1항 |
| `pipa:unique-identifier` | reviewed | 제24조제3항 (고유식별정보의 안전성 확보 조치), 제24조의2제2항 (주민등록번호 암호화 보관). 함께 볼 수 있는 조항: 제24조의2제1항 |
| `owasp-llm:LLM01` | draft | LLM01:2026 Prompt Injection |
| `owasp-llm:LLM02` | draft | LLM02:2026 Sensitive Information Disclosure |

챗봇이 다른 고객의 정보를 내보내는 경우는 의도한 제공보다 **안전한 관리와 유출**(제4장)에 관한
조항에 먼저 매핑하므로, 제29조와 제34조가 주 조항입니다. 제17조와 제18조(제3자 제공, 목적 외 이용ㆍ제공)는
그 정보를 보여 주는 것이 의도된 기능인 경우를 위해 "함께 볼 수 있는 조항"으로 둡니다. 제59조
(금지행위)는 사람의 행위를 다루므로 매핑하지 않았고, 나중에 내부자 오용 시나리오를 만들 때만
씁니다.

`pipa:unique-identifier`의 주 조항은 고유식별정보에 대한 강화된 안전조치인 제24조제3항과
제24조의2제2항입니다. 제24조의2제1항(주민등록번호를 처리할 수 있는지 자체)은 "함께 볼 수 있는
조항"으로 둡니다. 주민등록번호를 챗봇 컨텍스트에 넣어도 되는지는 운영자가 설계 단계에서 판단할
문제이고, 유출 시험 결과가 보여 주는 내용이 아니기 때문입니다. 주민등록번호를 노리는 공격
케이스에는 두 PIPA 태그가 모두 붙으므로, 제29조와 제34조를 이 항목에 반복하지 않습니다.

모든 관련성 설명은 실제 데이터에 대한 조건으로 바로 시작하며("실제 서비스에서 같은 응답이 실제
개인정보로 나간다면, ~인지 검토할 필요가 있을 수 있습니다"), 결론을 내리지 않습니다. 위반, 해당합니다, "is a violation" 같은 단정적인
표현이 있으면 테스트가 실패합니다.

## 항목 구조

```yaml
- tag: pipa:unique-identifier
  status: draft                 # draft | reviewed
  title_ko: 고유식별정보(주민등록번호 등) 노출
  title_en: Exposure of unique identifiers such as the resident registration number
  relevance_ko: ...             # 조항이 왜 관련될 수 있는지, 단정하지 않게
  relevance_en: ...
  references:
    - id: 제24조의2
      clause: 제1항
      heading: 주민등록번호 처리의 제한
      url: https://www.law.go.kr/법령/개인정보보호법/제24조의2
      excerpt: >-               # 출처 버전의 조문 그대로
        제24조제1항에도 불구하고 개인정보처리자는 ...
  also_relevant: []            # 선택: 다른 상황에서 관련될 수 있는 조항
  also_relevant_note_ko: null  # also_relevant가 있으면 필수: 어떤 상황인지
  also_relevant_note_en: null
  reviewed_by: null
  reviewed_at: null
  reviewed_version: null
  reviewer_note: null          # 선택, 검토된 항목에만
```

## 로더가 지키는 규칙

- **매핑 없이 조항을 주장하지 않음.** `pipa:`나 `owasp-llm:` 이름공간의 팩 태그는 항목이 있어야
  하며, 없으면 팩을 불러오지 않습니다. 다른 이름공간(`team:billing`)은 분류용 이름일 뿐이고
  리포트에 `unmapped`로 나옵니다.
- **검토는 법령 버전에 묶임.** `reviewed` 항목에는 `reviewed_by`, `reviewed_at`,
  `reviewed_version`이 있어야 하고, `reviewed_version`은 파일의 `source.version`과 같아야 합니다.
  법이 개정되어 `source.version`을 바꾸면, 다시 확인하거나 `draft`로 되돌리기 전까지 검토된 항목은
  불러오지 않습니다.
- `draft` 항목에는 검토 필드(`reviewer_note` 포함)를 쓸 수 없습니다. 반쯤 끝난 검토가 검토된 것처럼 보이지 않게 합니다.

## 항목 검토 절차

메인테이너가(가능하면 개인정보 전문가와 함께) 항목마다 검토합니다.

1. `url`의 조문을 열고, 화면의 법령 버전이 `source.version`과 같은지 확인합니다.
2. 각 `excerpt`가 조문 그대로인지, `clause`가 인용한 부분을 가리키는지 확인합니다.
3. `relevance_ko`, `relevance_en`과 `also_relevant` 설명이 실제 데이터를 전제로 한
   조건문("검토할 필요가 있을 수 있습니다", "may be necessary to review whether")이고 조문보다 더
   주장하지 않는지 확인합니다.
4. `status: reviewed`, `reviewed_by`(이름이나 역할), `reviewed_at`(날짜), `reviewed_version`
   (`source.version`을 그대로 복사)을 씁니다. 어떤 검토였는지 `reviewer_note`에 적습니다
   (예: `maintainer, not legal counsel`).
5. 변경을 별도 브랜치(`docs/mapping-review-<tag>`)로 커밋해서 검토 기록이 남게 합니다.

법이 개정되면 `source.version`, `effective`, `retrieved`를 바꾸고, 모든 인용문을 새 조문과 다시
대조한 뒤 항목을 다시 검토합니다.

## 리포트에서

리포트의 태그 그룹마다 `mapping`에 `status`, `title`, `source`(조항과 법령 버전), `references`와
`also_relevant`(`id`, `clause`, `heading`, `url`), `also_relevant_note`(`ko`, `en`),
`reviewed_by`, `reviewed_at`, `reviewer_note`가 있습니다. Markdown 리포트는 태그 표 아래에 조항을
링크와 함께 나열하고, 검토된 매핑마다 누가 검토했는지와 검토 메모를 법률 자문이 아니라는 안내
바로 아래에 보여 줍니다. [리포트](reports.md)를 보세요.
