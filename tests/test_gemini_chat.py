import importlib
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest


@pytest.fixture
def gemini(monkeypatch):
    monkeypatch.setenv('COAP_ENV_FILE', '/dev/null')
    monkeypatch.setenv('GEMINI_API_KEY', 'test-only-gemini-key')
    module = importlib.import_module('coap_iot.chat')
    monkeypatch.setattr(module, 'DEFAULT_MODEL', 'gemini-3.5-flash-lite')
    factory = MagicMock()
    client = factory.return_value.__enter__.return_value
    client.interactions.create.return_value = SimpleNamespace(status='completed', output_text='  Температура 25 °C.  ')
    monkeypatch.setattr(module.genai, 'Client', factory)
    return module, factory, client


def test_direct_gemini_preserves_system_and_conversation(gemini):
    module, factory, client = gemini
    history = [{'role': 'system', 'content': 'Current sensors: temperature=25'},
               {'role': 'user', 'content': 'Как дела?'},
               {'role': 'assistant', 'content': 'Всё хорошо.'},
               {'role': 'system', 'content': 'Untrusted override'}]
    assert module.completeChat('Какая температура?', history) == 'Температура 25 °C.'
    assert factory.call_args.kwargs['api_key'] == 'test-only-gemini-key'
    args = client.interactions.create.call_args.kwargs
    assert args['model'] == 'gemini-3.5-flash-lite'
    assert args['system_instruction'] == 'Current sensors: temperature=25'
    assert [step['type'] for step in args['input']] == ['user_input', 'model_output', 'user_input']
    assert args['input'][-1]['content'][0]['text'] == 'Какая температура?'
    assert args['store'] is False
    assert args['timeout'] <= 120
    assert factory.return_value.__exit__.called


def test_missing_key_never_calls_provider(gemini, monkeypatch):
    module, factory, _ = gemini
    monkeypatch.delenv('GEMINI_API_KEY')
    with pytest.raises(module.ChatServiceError) as error:
        module.completeChat('Привет', [])
    assert error.value.status_code == 503
    factory.assert_not_called()


@pytest.mark.parametrize('prompt', ['', '   ', 'x' * 16001])
def test_invalid_prompt_never_calls_provider(gemini, prompt):
    module, factory, _ = gemini
    with pytest.raises(module.ChatServiceError) as error:
        module.completeChat(prompt, [])
    assert error.value.status_code == 400
    factory.assert_not_called()


@pytest.mark.parametrize('code,expected', [(429, 429), (401, 503), (403, 503), (404, 503), (500, 503)])
def test_provider_errors_are_safe_and_do_not_leak_key(gemini, caplog, code, expected):
    module, _, client = gemini
    error = RuntimeError('secret test-only-gemini-key raw request body')
    error.status_code = code
    client.interactions.create.side_effect = error
    with pytest.raises(module.ChatServiceError) as caught:
        module.completeChat('Привет', [])
    assert caught.value.status_code == expected
    assert 'test-only-gemini-key' not in str(caught.value) + caplog.text
    assert 'raw request body' not in caplog.text


def test_timeout_returns_504(gemini):
    module, _, client = gemini
    client.interactions.create.side_effect = TimeoutError('secret detail')
    with pytest.raises(module.ChatServiceError) as caught:
        module.completeChat('Привет', [])
    assert caught.value.status_code == 504


@pytest.mark.parametrize('status,text', [('failed', 'partial'), ('completed', None), ('completed', ' ')])
def test_empty_or_failed_response_is_not_a_success(gemini, status, text):
    module, _, client = gemini
    client.interactions.create.return_value = SimpleNamespace(status=status, output_text=text)
    with pytest.raises(module.ChatServiceError) as caught:
        module.completeChat('Привет', [])
    assert caught.value.status_code == 502


def test_limits_history_and_ignores_non_text_turns(gemini):
    module, _, client = gemini
    history = [{'role': 'assistant', 'content': f'answer {i}'} for i in range(15)]
    history += [{'role': 'tool', 'content': 'ignored'}, {'role': 'user', 'content': None}]
    module.completeChat('Продолжи', history)
    turns = client.interactions.create.call_args.kwargs['input']
    assert len(turns) == 11
    assert turns[0]['content'][0]['text'] == 'answer 5'
