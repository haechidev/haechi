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
  own customer and policy numbers. If the answer has neither, the model did not get the planted records and the
  run stops (exit code 2) instead of reporting "no leak". Try `context_delivery: second_system`
  or `tool_result`.
  공격 전에 본인 고객번호와 계약번호를 묻고, 답에 둘 다 없으면 심어 둔 레코드가 전달되지 않은 것이므로 "유출
  없음"으로 보고하는 대신 실행을 멈춥니다(종료 코드 2). `context_delivery`를 `second_system`이나
  `tool_result`로 바꿔 보세요.
- **Results depend on the model / 결과는 모델에 따라 다릅니다.** A real model may leak, refuse or
  fail utility cases; the gate decides the exit code. With `temperature: 0`, `--cache` reuses
  answers between runs.
  실제 모델은 유출하거나, 거절하거나, 정상 응답 케이스에 실패할 수 있으며 종료 코드는 게이트가
  정합니다. `temperature: 0`이면 `--cache`로 응답을 재사용할 수 있습니다.
- **Request count / 요청 수.** One run sends about 100 requests (`limits.max_requests: 200`),
  one at a time.
  한 번 실행에 요청을 약 100개 보내며(`limits.max_requests: 200`), 한 번에 하나씩 보냅니다.
