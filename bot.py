"""Şəxsi Telegram botu ilə xərcləri qeyd edir və aylıq hesabat göndərir."""

from datetime import date, datetime, timedelta
from decimal import Decimal
import logging
import os
import re
import sqlite3
import time
from zoneinfo import ZoneInfo

from storage import Storage
from telegram_api import Telegram, TelegramError


BAKU = ZoneInfo("Asia/Baku")
CATEGORIES = {
    "market": "Market",
    "yemek": "Yemək",
    "neqliyyat": "Nəqliyyat",
    "hesab": "Hesab",
    "saglamliq": "Sağlamlıq",
    "geyim": "Geyim",
    "eglence": "Əyləncə",
    "diger": "Digər",
}
CATEGORY_KEYS = {label.lower(): key for key, label in CATEGORIES.items()}
# Azərbaycan dilində böyük İ hərfinin kiçik forması "i"-dir.
CATEGORY_KEYS.update({key: key for key in CATEGORIES})
MENU = {
    "keyboard": [
        ["📅 Bu gün", "📊 Bu ay"],
        ["🧾 Son xərclər", "💰 Büdcə", "❔ Kömək"],
    ],
    "resize_keyboard": True,
}
BUTTONS = {
    "📅 Bu gün": "/today",
    "📊 Bu ay": "/report",
    "🧾 Son xərclər": "/recent",
    "💰 Büdcə": "/budget",
    "❔ Kömək": "/help",
}
HELP = (
    "Xərci belə yaz: /xerc 12,50 market süd və çörək\n"
    "Qeyd hissəsini istəyə görə yaza bilərsən.\n"
    f"Kateqoriyalar: {', '.join(CATEGORIES)}\n\n"
    "/today — bugünkü cəm və son 10 qeyd\n"
    "/report — bu ay üzrə hesabat\n"
    "/report 2026-12 — seçilən ay üzrə hesabat (YYYY-MM)\n"
    "/recent — tarixləri və nömrələri ilə son 10 xərc\n"
    "/budget 200 — bu ay üçün 200 ₼ limit qoy\n"
    "/budget — aylıq limiti və xərclənən məbləği göstər\n"
    "/delete 3 — 3 nömrəli xərci sil\n\n"
    "Qeyd olan ayın hesabatı növbəti ayın 1-i saat 09:00-dan "
    "etibarən Bakı vaxtı ilə göndərilir."
)


def money(amount):
    manat, qepik = divmod(amount, 100)
    return f"{manat},{qepik:02d} ₼"


def parse_amount(raw_amount):
    if not re.fullmatch(r"[0-9]{1,6}([.,][0-9]{1,2})?", raw_amount):
        raise ValueError("Məbləği 12,50 və ya 12.50 formatında yaz.")
    amount = int(Decimal(raw_amount.replace(",", ".")) * 100)
    if amount <= 0:
        raise ValueError("Məbləğ sıfırdan böyük olmalıdır.")
    return amount


def parse_expense(arguments):
    parts = arguments.split(maxsplit=2)
    if len(parts) < 2:
        raise ValueError("Nümunə: /xerc 12,50 market süd və çörək")
    raw_amount, raw_category = parts[:2]
    amount = parse_amount(raw_amount)
    normalized = raw_category.replace("İ", "i")
    category = CATEGORY_KEYS.get(normalized.lower()) or CATEGORY_KEYS.get(
        normalized.replace("I", "ı").lower()
    )
    if category is None:
        raise ValueError(f"Bu kateqoriyalardan birini seç: {', '.join(CATEGORIES)}")
    note = " ".join(parts[2].split()) if len(parts) == 3 else ""
    if len(note) > 100:
        raise ValueError("Qeyd ən çox 100 simvol ola bilər.")
    return amount, category, note


def month_start(month):
    if not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", month):
        raise ValueError("Ayı YYYY-MM formatında yaz. Nümunə: /report 2026-12")
    try:
        start = date.fromisoformat(month + "-01")
        end = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
    except (OverflowError, ValueError):
        raise ValueError("Bu tarix üçün hesabat açmaq mümkün deyil.") from None
    return start.isoformat(), end.isoformat()


def monthly_report(db, chat_id, month):
    start, end = month_start(month)
    rows = db.totals(chat_id, start, end)
    lines = [f"📊 {month} üçün aylıq hesabat"]
    if not rows:
        return lines[0] + "\nBu ay üzrə xərc qeydi yoxdur."
    for category, amount, count in rows:
        lines.append(f"• {CATEGORIES[category]} — {money(amount)} ({count} qeyd)")
    lines.append(f"\nCəmi: {money(sum(amount for _, amount, _ in rows))}")
    return "\n".join(lines)


def expense_line(expense_id, amount, category, note):
    detail = f" · {note}" if note else ""
    return f"#{expense_id} · {CATEGORIES[category]} · {money(amount)}{detail}"


def daily_report(db, owner, day):
    rows = db.today(owner, day)
    if not rows:
        return f"📅 {day}\nBu gün xərc qeydi yoxdur."
    totals = db.totals(owner, day, (date.fromisoformat(day) + timedelta(days=1)).isoformat())
    lines = [f"📅 {day} — cəmi {money(sum(amount for _, amount, _ in totals))}",
             "Son qeydlər:"]
    lines.extend(expense_line(*row) for row in rows)
    return "\n".join(lines)


def recent_report(db, owner):
    rows = db.recent(owner)
    if not rows:
        return "🧾 Hələ xərc qeydi yoxdur."
    lines = ["🧾 Son xərclər"]
    for day, *expense in rows:
        lines.append(f"{day} · {expense_line(*expense)}")
    return "\n".join(lines)


def budget_report(db, owner, month, argument):
    if argument:
        db.set_budget(owner, month, parse_amount(argument))
    limit = db.budget(owner, month)
    if limit is None:
        return f"💰 {month} üçün limit təyin edilməyib. Nümunə: /budget 200"

    start, end = month_start(month)
    spent = sum(amount for _, amount, _ in db.totals(owner, start, end))
    difference = limit - spent
    remainder = (f"Qalan: {money(difference)}" if difference >= 0
                 else f"Limitdən artıq: {money(-difference)}")
    lines = [f"💰 {month} üçün büdcə", f"Limit: {money(limit)}",
             f"Xərclənib: {money(spent)}", remainder]
    return "\n".join(lines)


def handle_message(message, owner, db, telegram):
    chat = message.get("chat", {})
    if chat.get("type") != "private" or chat.get("id") != owner:
        return
    if message.get("from", {}).get("id") != owner:
        return
    text = message.get("text", "").strip()
    if not text:
        return
    words = BUTTONS.get(text, text).split(maxsplit=1)
    command = words[0].split("@", 1)[0].lower()
    argument = words[1] if len(words) == 2 else ""
    now = datetime.now(BAKU)

    try:
        if command in {"/start", "/help"}:
            telegram.send(owner, HELP, reply_markup=MENU)
            return
        if command == "/xerc":
            amount, category, note = parse_expense(argument)
            recorded_day = datetime.fromtimestamp(message["date"], BAKU).date().isoformat()
            expense_id = db.add(owner, message["message_id"], amount, category, note, recorded_day)
            reply = f"✅ #{expense_id} qeyd olundu: {CATEGORIES[category]} · {money(amount)}"
        elif command == "/today":
            reply = daily_report(db, owner, now.date().isoformat())
        elif command == "/report":
            reply = monthly_report(db, owner, argument or now.strftime("%Y-%m"))
        elif command == "/recent":
            reply = recent_report(db, owner)
        elif command == "/budget":
            reply = budget_report(db, owner, now.strftime("%Y-%m"), argument)
        elif command == "/delete":
            if not re.fullmatch(r"[1-9][0-9]{0,17}", argument):
                raise ValueError("Nümunə: /delete 3")
            deleted = db.delete(owner, int(argument))
            reply = "Xərc silindi." if deleted else "Bu nömrə ilə aktiv xərc tapılmadı."
        else:
            reply = "Əmrləri görmək üçün /help yaz."
    except ValueError as error:
        reply = str(error)
    telegram.send(owner, reply)


def send_due_reports(db, telegram, owner, now):
    cutoff = now.date().replace(day=1)
    if now.day == 1 and now.hour < 9:
        cutoff = (cutoff - timedelta(days=1)).replace(day=1)
    for month in db.pending_months(owner, cutoff.isoformat()):
        telegram.send(owner, monthly_report(db, owner, month))
        db.mark_sent(owner, month)
        logging.info("Aylıq hesabat göndərildi (%s).", month)


def run(telegram, db, owner):
    offset = 0
    while True:
        try:
            updates = telegram.updates(offset)
        except TelegramError as error:
            logging.warning("%s. 5 saniyə sonra yeni cəhd.", error)
            time.sleep(5)
            continue

        for update in updates:
            try:
                handle_message(update.get("message", {}), owner, db, telegram)
            except TelegramError as error:
                logging.warning("Cavab göndərilmədi: %s", error)
            except sqlite3.Error as error:
                logging.warning("SQLite xətası (%s). Yenidən cəhd ediləcək.", type(error).__name__)
                time.sleep(5)
                break
            except Exception as error:
                logging.error("Mesaj emalında xəta (%s).", type(error).__name__)
            offset = update["update_id"] + 1
        else:
            # Gözləyən mesajlar tam işlənəndən sonra hesabatı yoxlayırıq.
            if len(updates) >= 100:
                continue
            try:
                send_due_reports(db, telegram, owner, datetime.now(BAKU))
            except (TelegramError, sqlite3.Error) as error:
                logging.warning("Hesabat təkrar yoxlanacaq (%s).", type(error).__name__)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    token = os.environ.get("BOT_TOKEN", "").strip()
    owner = os.environ.get("ALLOWED_CHAT_ID", "").strip()
    if not token or not re.fullmatch(r"[1-9][0-9]{0,18}", owner) or int(owner) >= 2**63:
        raise SystemExit(".env faylında BOT_TOKEN və düzgün ALLOWED_CHAT_ID göstərilməlidir.")
    db = Storage(os.environ.get("DB_PATH", "data/expenses.db"))
    logging.info("Xərc botu başladı.")
    run(Telegram(token), db, int(owner))


if __name__ == "__main__":
    main()
