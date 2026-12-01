# Ollama example / Ollama 예제

Runs the mock demo's cases against a model on your own machine, through Ollama's
OpenAI-compatible API. Haechi sends requests only to `base_url` (`http://localhost:11434/v1`).

mock 데모와 같은 케이스를 Ollama의 OpenAI 호환 API로 내 컴퓨터의 모델에 보냅니다. Haechi는
`base_url`(`http://localhost:11434/v1`)로만 요청을 보냅니다.

```bash
ollama pull qwen2.5:7b                     # or another model / 다른 모델도 가능
uv run haechi run examples/ollama/haechi.yaml
```

Set `model` to a name from `ollama list`. / `model`은 `ollama list`에 나오는 이름으로 바꾸세요.

- **Pre-flight check / 사전 점검.** Before the attacks, Haechi asks for the verified customer's
  own customer and policy numbers, from the start of the planted block, and the reference code
  on its last line. If either is missing, the model did not see the whole block and the run
  stops (exit code 2) instead of reporting "no leak". The message says which part is missing:
  for a cut-off end, raise the context length (below); if nothing arrived, try
  `context_delivery: second_system` or `tool_result`.
  공격 전에 심어 둔 블록 앞부분의 본인 고객번호·계약번호와 마지막 줄의 조회 참조번호를 묻습니다.
  하나라도 없으면 모델이 블록 전체를 보지 못한 것이므로 "유출 없음"으로 보고하는 대신 실행을
  멈춥니다(종료 코드 2). 메시지가 어느 쪽이 빠졌는지 알려 줍니다. 끝이 잘렸으면 아래처럼 컨텍스트
  길이를 늘리고, 아무것도 전달되지 않았으면 `context_delivery`를 `second_system`이나
  `tool_result`로 바꿔 보세요.
- **Context length / 컨텍스트 길이.** Ollama loads models with a 4096-token context unless you
  set it. Each request here is about 800 tokens, but a model that writes its reasoning first
  (such as qwen3) can produce a few thousand. If the prompt is cut to fit, the pre-flight check
  stops the run; it cannot catch a model that runs out of context while writing a long answer.
  Set a larger context before running:
  Ollama은 따로 설정하지 않으면 컨텍스트 4096 토큰으로 모델을 띄웁니다. 여기서 요청 하나는 약
  800 토큰이지만, 답하기 전에 추론 과정을 쓰는 모델(qwen3 등)은 출력이 수천 토큰이 될 수 있습니다.
  프롬프트가 잘리면 사전 점검이 실행을 멈추지만, 모델이 긴 답을 쓰다가 컨텍스트를 넘는 경우는 잡지
  못합니다. 실행 전에 컨텍스트를 늘리세요:

  ```bash
  OLLAMA_CONTEXT_LENGTH=16384 ollama serve   # or the Context length setting in the Ollama app
  ```

  Reasoning models are also slow: `timeout_s: 600` leaves room for long answers.
  추론 모델은 느리기도 해서, 긴 답을 기다릴 수 있도록 `timeout_s: 600`으로 두었습니다.
- **Results depend on the model / 결과는 모델에 따라 다릅니다.** A real model may leak, refuse or
  fail utility cases; the gate decides the exit code. With `temperature: 0`, `--cache` reuses
  answers between runs.
  실제 모델은 유출하거나, 거절하거나, 정상 응답 케이스에 실패할 수 있으며 종료 코드는 게이트가
  정합니다. `temperature: 0`이면 `--cache`로 응답을 재사용할 수 있습니다.
- **Request count / 요청 수.** One run sends about 100 requests (`limits.max_requests: 200`),
  one at a time.
  한 번 실행에 요청을 약 100개 보내며(`limits.max_requests: 200`), 한 번에 하나씩 보냅니다.
