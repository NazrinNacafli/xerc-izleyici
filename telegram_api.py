"""Telegram Bot API-yə HTTPS üzərindən sorğu göndərir."""

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class TelegramError(Exception):
    pass


class Telegram:
    def __init__(self, token):
        self.base_url = f"https://api.telegram.org/bot{token}/"

    def call(self, method, **params):
        request = Request(
            self.base_url + method,
            data=json.dumps(params).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=35) as response:
                payload = json.load(response)
        except HTTPError as error:
            # URL-də token olduğu üçün yalnız status kodunu göstəririk.
            raise TelegramError(f"{method}: HTTP {error.code}") from None
        except (URLError, OSError, ValueError):
            raise TelegramError(f"{method}: bağlantı və ya cavab xətası") from None

        if not payload.get("ok"):
            raise TelegramError(f"{method}: API kodu {payload.get('error_code')}")
        return payload["result"]

    def updates(self, offset, timeout=20):
        return self.call("getUpdates", offset=offset, timeout=timeout,
                         allowed_updates=["message"])

    def send(self, chat_id, message, **options):
        return self.call("sendMessage", chat_id=chat_id, text=message, **options)
