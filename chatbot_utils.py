import requests
import os
from dotenv import load_dotenv


# --- НАСТРОЙКИ ---
# Задайте вашу системную инструкцию по умолчанию здесь
DEFAULT_SYSTEM_PROMPT = "Ты — полезный и дружелюбный ассистент. Отвечай кратко и по делу."
load_dotenv()
os.getenv("MISTRAL_TOKEN")
# Ваш API ключ
api_key = os.getenv("MISTRAL_TOKEN")

# URL API
api_url = "https://api.mistral.ai/v1/chat/completions"


# --- ОСНОВНАЯ ФУНКЦИЯ ---
def completeChat(prompt: str, history: list, model: str = "mistral-large-latest") -> str:

    """
    Выполняет один шаг диалога с Mistral AI.

    :param prompt: Новый промпт от пользователя.
    :param history: Список предыдущих сообщений (может включать системный промпт).
    :param model: Используемая модель.
    :return: Текстовый ответ ассистента (str).
    """
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    # Создаем полный список сообщений для отправки
    messages_to_send = list(history)
    messages_to_send.append({"role": "user", "content": prompt})

    payload = {
        "model": model,
        "messages": messages_to_send
    }

    try:
        response = requests.post(api_url, headers=headers, json=payload)
        response.raise_for_status()
        result = response.json()

        if result.get('choices'):
            assistant_response = result['choices'][0]['message']['content'].strip()
            return assistant_response
        else:
            return "Не удалось получить ответ."

    except requests.exceptions.RequestException as e:
        print(f"Ошибка API: {e}")
        return "Ошибка подключения к ИИ."
    except (KeyError, IndexError) as e:
        print(f"Ошибка обработки ответа: {e}")
        return "Неверный формат ответа от ИИ."