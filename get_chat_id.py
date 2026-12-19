"""Quraşdırma zamanı yalnız sahibin şəxsi Telegram ID-sini göstərir."""

import os
import secrets
import time

from telegram_api import Telegram, TelegramError


def main():
    token = os.environ.get("BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("Əvvəlcə .env faylında BOT_TOKEN yaz.")
    telegram = Telegram(token)
    phrase = f"/id {secrets.token_hex(3)}"
    print(f"Telegram-da öz botuna şəxsi söhbətdə bu mesajı göndər: {phrase}", flush=True)
    print("Bu əmr ID-ni terminalda göstərəcək. Botdan cavab gözləmə.", flush=True)
    offset = 0
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        try:
            updates = telegram.updates(offset, timeout=10)
        except TelegramError as error:
            raise SystemExit(str(error)) from None
        for update in updates:
            offset = update["update_id"] + 1
            message = update.get("message", {})
            chat = message.get("chat", {})
            if (chat.get("type") == "private" and message.get("text", "").strip() == phrase
                    and message.get("from", {}).get("id") == chat["id"]):
                print(f"ALLOWED_CHAT_ID={chat['id']}")
                return
    raise SystemExit("Vaxt bitdi. Əmri yenidən işə sal və yeni kodu göndər.")


if __name__ == "__main__":
    main()
