from __future__ import annotations

import logging
import os

from google import genai
from google.genai import types

from coap_iot.config import load_runtime_env

load_runtime_env()

logger = logging.getLogger(__name__)
DEFAULT_MODEL = os.getenv('GEMINI_MODEL', 'gemini-3.5-flash-lite')
GEMINI_TIMEOUT_SECONDS = float(os.getenv('GEMINI_TIMEOUT_SECONDS', '120'))
MAX_MESSAGE_CHARS = 16000


class ChatServiceError(RuntimeError):
    """A safe client-facing error; never includes provider payloads or credentials."""

    def __init__(self, message: str, status_code: int = 503):
        super().__init__(message)
        self.status_code = status_code


def _interaction_messages(prompt: str, history: list) -> tuple[str, list[dict]]:
    system_instruction = ''
    turns = []
    for index, item in enumerate(history):
        if not isinstance(item, dict) or not isinstance(item.get('content'), str):
            continue
        role, text = item.get('role'), item['content']
        # Only the server's leading system message is an instruction.
        if index == 0 and role == 'system':
            system_instruction = text
        elif role in ('user', 'assistant') and text.strip():
            turns.append({
                'type': 'user_input' if role == 'user' else 'model_output',
                'content': [{'type': 'text', 'text': text[:MAX_MESSAGE_CHARS]}],
            })
    turns = turns[-10:]
    turns.append({'type': 'user_input', 'content': [{'type': 'text', 'text': prompt}]})
    return system_instruction, turns


def _provider_error(exc: Exception) -> ChatServiceError:
    status = getattr(exc, 'status_code', getattr(exc, 'code', None))
    name = type(exc).__name__
    # Raw exceptions may contain credentials or request bodies. Log only metadata.
    logger.warning('Gemini request failed: type=%s status=%s', name, status)
    if status == 429:
        return ChatServiceError('Лимит запросов Gemini исчерпан. Попробуйте позже.', 429)
    if status in (401, 403):
        return ChatServiceError('Сервис Gemini временно недоступен из-за настроек доступа.')
    if status == 404:
        return ChatServiceError('Выбранная модель Gemini временно недоступна.')
    if isinstance(exc, TimeoutError) or name in ('APITimeoutError', 'ReadTimeout', 'ConnectTimeout'):
        return ChatServiceError('Gemini не успел ответить. Попробуйте ещё раз.', 504)
    return ChatServiceError('Gemini временно недоступен. Попробуйте ещё раз.')


def completeChat(prompt: str, history: list, model: str | None = None) -> str:
    """Call Gemini Developer API directly, retaining the dashboard's chat contract."""
    key = os.getenv('GEMINI_API_KEY', '').strip()
    if not key:
        raise ChatServiceError('Сервис Gemini пока не настроен.')
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > MAX_MESSAGE_CHARS:
        raise ChatServiceError(f'Сообщение должно содержать от 1 до {MAX_MESSAGE_CHARS} символов.', 400)
    instruction, turns = _interaction_messages(prompt, history if isinstance(history, list) else [])
    try:
        with genai.Client(
            api_key=key,
            http_options=types.HttpOptions(
                timeout=int(GEMINI_TIMEOUT_SECONDS * 1000),
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        ) as client:
            interaction = client.interactions.create(
                model=model or DEFAULT_MODEL,
                system_instruction=instruction,
                input=turns,
                store=False,
                generation_config={'max_output_tokens': 2048, 'thinking_summaries': 'none'},
                timeout=GEMINI_TIMEOUT_SECONDS,
            )
            reply = interaction.output_text
            status = interaction.status
    except Exception as exc:
        raise _provider_error(exc) from None
    if status not in ('completed', 'incomplete') or not isinstance(reply, str) or not reply.strip():
        raise ChatServiceError('Gemini не вернул текстовый ответ. Попробуйте переформулировать вопрос.', 502)
    return reply.strip()
