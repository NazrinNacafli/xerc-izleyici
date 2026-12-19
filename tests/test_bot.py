from datetime import datetime
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, call, patch

from bot import BAKU, handle_message, monthly_report, parse_expense, run, send_due_reports
from storage import Storage
from telegram_api import TelegramError


class BotTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "expenses.db"
        self.db = Storage(self.path)
        self.telegram = Mock()
        self.owner = 42

    def message(self, text, chat_id=42, sender=42, chat_type="private", message_id=17):
        day = datetime(2026, 12, 31, 23, 40, tzinfo=BAKU)
        return {"chat": {"type": chat_type, "id": chat_id}, "from": {"id": sender},
                "message_id": message_id, "text": text, "date": int(day.timestamp())}

    def test_amount_in_qepik_and_category(self):
        self.assertEqual(parse_expense("12,50 nəqliyyat avtobus kartı"),
                         (1250, "neqliyyat", "avtobus kartı"))
        self.assertEqual(parse_expense("1.2 market"), (120, "market", ""))
        for invalid in ("0 market", "-1 market", "1.234 market", "3 başqa", "3"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                parse_expense(invalid)

    def test_only_owner_private_messages_get_answers(self):
        for message in (
            self.message("/start", chat_id=99, sender=99),
            self.message("/start", sender=99),
            self.message("/start", chat_type="group"),
        ):
            handle_message(message, self.owner, self.db, self.telegram)
        self.telegram.send.assert_not_called()
        handle_message(self.message("/start"), self.owner, self.db, self.telegram)
        keyboard = self.telegram.send.call_args.kwargs["reply_markup"]["keyboard"]
        buttons = [button for row in keyboard for button in row]
        self.assertIn("🧾 Son xərclər", buttons)
        self.assertIn("💰 Büdcə", buttons)
        self.assertNotIn("📆 Bu həftə", buttons)

    def test_message_replay_does_not_duplicate_or_restore_expense(self):
        message = self.message("/xerc 12,50 market süd")
        handle_message(message, self.owner, self.db, self.telegram)
        restarted_db = Storage(self.path)
        handle_message(message, self.owner, restarted_db, self.telegram)
        self.assertEqual(restarted_db.today(self.owner, "2026-12-31"),
                         [(1, 1250, "market", "süd")])
        handle_message(self.message("/delete 1"), self.owner, restarted_db, self.telegram)
        handle_message(message, self.owner, restarted_db, self.telegram)
        self.assertEqual(restarted_db.today(self.owner, "2026-12-31"), [])

    def test_report_sums_and_isolates_months_and_chats(self):
        for chat, message, amount, category, day in (
            (42, 1, 1250, "market", "2026-12-31"),
            (42, 2, 100, "market", "2026-12-01"),
            (42, 3, 280, "neqliyyat", "2026-12-05"),
            (42, 4, 9990, "market", "2027-01-01"),
            (99, 1, 7000, "market", "2026-12-31"),
        ):
            self.db.add(chat, message, amount, category, "", day)
        report = monthly_report(self.db, self.owner, "2026-12")
        self.assertIn("Market — 13,50 ₼ (2 qeyd)", report)
        self.assertIn("Nəqliyyat — 2,80 ₼ (1 qeyd)", report)
        self.assertIn("Cəmi: 16,30 ₼", report)

    def test_recent_button_shows_ten_kept_expenses_in_order(self):
        for number in range(1, 13):
            self.db.add(self.owner, number, 100, "market", f"qeyd {number}",
                        f"2026-12-{number:02d}")
        self.db.delete(self.owner, 11)
        self.db.add(99, 1, 9999, "market", "başqa hesab", "2026-12-31")
        handle_message(self.message("🧾 Son xərclər"), self.owner, self.db, self.telegram)
        report = self.telegram.send.call_args.args[1].splitlines()
        self.assertEqual(len(report), 11)
        self.assertIn("2026-12-12 · #12", report[1])
        self.assertIn("2026-12-02 · #2", report[-1])
        self.assertNotIn("başqa hesab", "\n".join(report))

    @patch("bot.datetime", wraps=datetime)
    def test_budget_uses_current_month_and_survives_restart(self, clock):
        clock.now.return_value = datetime(2027, 1, 1, 13, tzinfo=BAKU)
        self.db.add(self.owner, 1, 1250, "market", "", "2027-01-01")
        self.db.add(self.owner, 2, 9999, "market", "", "2026-12-31")
        handle_message(self.message("/budget 200"), self.owner, self.db, self.telegram)
        self.assertIn("Limit: 200,00 ₼", self.telegram.send.call_args.args[1])
        self.assertIn("Qalan: 187,50 ₼", self.telegram.send.call_args.args[1])

        restarted = Storage(self.path)
        handle_message(self.message("💰 Büdcə"), self.owner, restarted, self.telegram)
        self.assertIn("Xərclənib: 12,50 ₼", self.telegram.send.call_args.args[1])
        handle_message(self.message("/budget 10"), self.owner, restarted, self.telegram)
        self.assertIn("Limitdən artıq: 2,50 ₼", self.telegram.send.call_args.args[1])
        handle_message(self.message("/budget -1"), self.owner, restarted, self.telegram)
        self.assertEqual(restarted.budget(self.owner, "2027-01"), 1000)
        self.assertIsNone(restarted.budget(self.owner, "2026-12"))

    def test_schedule_waits_until_nine_and_retries_before_marking(self):
        self.db.add(self.owner, 1, 200, "market", "", "2026-12-31")
        before = datetime(2027, 1, 1, 8, 59, tzinfo=BAKU)
        due = datetime(2027, 1, 1, 9, 0, tzinfo=BAKU)
        send_due_reports(self.db, self.telegram, self.owner, before)
        self.telegram.send.assert_not_called()

        self.telegram.send.side_effect = TelegramError("test failure")
        with self.assertRaises(TelegramError):
            send_due_reports(self.db, self.telegram, self.owner, due)
        self.telegram.send.reset_mock(side_effect=True)
        send_due_reports(self.db, self.telegram, self.owner, due)
        send_due_reports(Storage(self.path), self.telegram, self.owner, due)
        self.telegram.send.assert_called_once()
        self.assertIn("2026-12", self.telegram.send.call_args.args[1])

    def test_poll_recovers_and_processes_next_message(self):
        self.telegram.updates.side_effect = [
            TelegramError("test failure"),
            [{"update_id": 12, "message": self.message("/xerc bad market")},
             {"update_id": 13, "message": self.message("/xerc 2 market")}],
            KeyboardInterrupt,
        ]
        with patch("bot.time.sleep"), self.assertRaises(KeyboardInterrupt):
            run(self.telegram, self.db, self.owner)
        self.assertEqual(self.telegram.updates.call_args_list, [call(0), call(0), call(14)])
        self.assertIn("Məbləği", self.telegram.send.call_args_list[0].args[1])
        self.assertIn("2,00 ₼", self.telegram.send.call_args_list[1].args[1])


if __name__ == "__main__":
    unittest.main()
