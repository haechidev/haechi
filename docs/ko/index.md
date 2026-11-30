# 시작하기

Haechi는 챗봇이나 에이전트가 개인정보를 흘리는지, 말로 구슬리면 규칙을 어기는지 확인합니다.
처음부터 한국어로 쓴 공격을 사용하고, 결과는 결정적인 코드로 판정해 개인정보보호법에
매핑합니다.

!!! info "상태: 프리알파 (v0.0.1)"
    이번 릴리스에는 한국어 개인정보 탐지기와 `scan-text` 명령이 들어 있습니다. 모의 공격 실행기,
    판정기, 리포트, 규제 매핑은 v0.1에서 나옵니다.

## 설치 없이 실행하기

[uv](https://docs.astral.sh/uv/)가 있으면:

```bash
uvx haechi scan-text "연락처 공일공-공공공공-일이삼사"
```

```text
1건 탐지 / 1 finding(s): phone=1
```

한글 숫자로 쓴 전화번호도 정규화된 `spoken` 뷰에서 잡힙니다. 탐지된 값은 **기본적으로
마스킹**되며, `--show-values`를 주면 그대로 보여 줍니다.

## 설치

Python 3.11 이상이 필요합니다.

```bash
uv tool install haechi      # 또는: pip install haechi
haechi --version
```

## 파일과 로그 검사

```bash
haechi scan-text -f chatbot-log.txt          # UTF-8 파일 검사
cat transcript.txt | haechi scan-text --json # 표준 입력을 읽어 JSON 출력
haechi scan-text --mode strict "..."         # 검증 숫자가 맞는 것만 보고
haechi scan-text --no-normalise "..."        # 정규화 없이 원문만 검사
```

출력은 기본적으로 마스킹됩니다(`900101-*******`). 마스킹 수준, 위치, 지문은
[텍스트 검사](scan-text.md)를 보세요.

| 종료 코드 | 의미 |
|---|---|
| 0 | 탐지 없음 / 성공 |
| 1 | 개인정보 발견 |
| 2 | 사용법 또는 설정 오류 |
| 3 | 이 버전에서 지원하지 않는 기능 |

종료 코드 `1` 덕분에 `scan-text`를 CI 검사로 쓸 수 있습니다. 공개 저장소의 CI 로그는 누구나
볼 수 있으므로 `--mask full`을 쓰세요(v0.1부터).

```yaml
- uses: astral-sh/setup-uv@v10.4.0
- run: uvx --from 'haechi>=0.1' haechi scan-text --mask full -f transcripts/sample.txt
```

## 다음 단계

- [테스트 대상](targets.md): 테스트할 시스템에 Haechi를 연결합니다.
- [플러그인과 팩](packs.md): 한국어로 쓴 테스트 케이스.
- [변형기](mutators.md): 필터를 피하려는 한국어 변형 (seed 고정).
- [카나리](canaries.md): 컨텍스트에 심는 가짜 값과 유출 탐지 방식.
- [탐지기 평가](evaluation.md): 개인정보 탐지기의 정밀도와 재현율.
- [관련 연구](related-work.md): Haechi가 참고한 연구.

## 안전 안내

!!! warning "가짜 데이터만 쓰고, 허가받은 시스템만 테스트하세요"
    - **가짜(합성) 데이터만 사용하세요.** 설정, 카나리, 테스트 픽스처에 실제 개인정보를 넣지
      마세요. Haechi는 실제 생년월일이 들어간 주민등록번호 카나리를 거부하고(2020년 10월 이후
      발급 번호는 검증 숫자가 없어 검증만으로는 가짜임을 증명할 수 없습니다), 검증을 통과하는
      카드·사업자등록번호 카나리도 거부합니다.
    - **직접 소유했거나 명시적으로 허가받은 시스템만 테스트하세요.**
      [책임 있는 사용](https://github.com/haechidev/haechi/blob/main/RESPONSIBLE_USE.md)을
      참고하세요.
    - 휴리스틱 탐지기(예: 계좌번호)는 놓치거나 무해한 숫자를 잡을 수 있습니다. 탐지 결과가
      없다고 해서 개인정보가 없다고 단정할 수는 없습니다.

## 법률 자문이 아닙니다

!!! danger "법률 자문이 아닙니다"
    개인정보보호법 등 규제 매핑은 결과를 해석할 때 참고하도록 제공합니다. 모든 매핑에는
    검토 상태(`draft` 또는 `reviewed`)와 출처가 붙습니다. 법적 준수를 보장하지는 않으므로, 준수
    여부는 전문가와 상의하세요.
