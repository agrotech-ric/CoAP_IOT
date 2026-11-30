# Chat assistant and plant journal

These integrations share the dashboard but use different backends.

## Sensor-aware chat

`POST /chat` requires JWT. The Flask handler loads the latest readings or daily averages for the selected historical date, then combines that context with `coap_iot/resources/system_prompt.txt`. `coap_iot/chat.py` calls Gemini through the Google SDK.

Set `GEMINI_API_KEY`, `GEMINI_MODEL` and `GEMINI_TIMEOUT_SECONDS` in private configuration. Defaults and limits are defined in the module. `SYSTEM_PROMPT_FILE` can override the packaged instruction file.

The server controls the leading system instruction, limits conversation history and returns sanitized provider errors. Browser-rendered Markdown is passed through the local DOMPurify copy; user messages and journal values are rendered as text. Model tool execution is not enabled.

`tests/test_gemini_chat.py` replaces the provider client. Routine tests do not call an external model or spend API quota.

## Plant journal and login

The journal uses `journal_form.html`, `journal_history.html` and `coap_iot/static/script.js`. The Flask `/api/*` proxy forwards requests to `UPSTREAM_API_URL`, which defaults to `http://127.0.0.1:8080`.

The separate MicroTrack Go/MongoDB service provides signup, login and plant operations. Flask and MicroTrack must use the same private `JWT_SECRET`. The proxy preserves authorization, bodies and query parameters; MicroTrack enforces user/admin permissions on its own routes.

[`deploy/microtrack/`](../../deploy/microtrack/README.md) contains an overlay of changed integration files. It is not a complete buildable service. Apply it to the full MicroTrack source tree and run its own Go checks there.

A read-only `GET /api/plants/` checks upstream connectivity and authentication. It does not verify every journal write or user-management operation.
