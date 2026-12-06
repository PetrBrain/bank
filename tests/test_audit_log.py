import json
import sys
import tempfile
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from audit.audit_log import AuditLog
from models.audit_level import AuditLevel
from models.risk_level import RiskLevel


class AuditLogTest(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 1, 1, 12)
        self.log = AuditLog(clock=lambda: self.now)

    def test_entries_are_kept_in_memory(self):
        entry = self.log.log(AuditLevel.INFO, "login", "ok", client_id="c1", details={"success": True})
        self.assertEqual(self.log.entries, (entry,))
        self.assertEqual(len(self.log), 1)
        self.assertEqual(entry.timestamp, self.now)
        self.assertEqual(entry.details, {"success": True})

    def test_entries_are_appended_to_file_as_json_lines(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "audit.jsonl"
            log = AuditLog(path, clock=lambda: self.now)
            log.log(AuditLevel.CRITICAL, "risk_assessment", "блокировка", transaction_id="t1",
                    details={"amount": Decimal("10.50"), "risk_level": RiskLevel.HIGH})
            log.log(AuditLevel.INFO, "login", "ok")
            lines = path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 2)
        record = json.loads(lines[0])
        self.assertEqual(record["timestamp"], "2026-01-01T12:00:00")
        self.assertEqual(record["level"], "critical")
        self.assertEqual(record["message"], "блокировка")
        self.assertEqual(record["transaction_id"], "t1")
        self.assertEqual(record["details"], {"amount": "10.50", "risk_level": "high"})

    def test_failed_file_write_does_not_add_entry(self):
        with tempfile.TemporaryDirectory() as directory:
            log = AuditLog(directory)
            with self.assertRaises(OSError):
                log.log(AuditLevel.INFO, "login", "ok")
        self.assertEqual(len(log), 0)

    def test_filtering(self):
        self.log.log(AuditLevel.INFO, "login", "ok", client_id="c1")
        self.now = datetime(2026, 1, 1, 13)
        self.log.log(AuditLevel.WARNING, "login", "failed", client_id="c2", account_number="a1")
        self.now = datetime(2026, 1, 1, 14)
        self.log.log(AuditLevel.ERROR, "transfer", "rejected", client_id="c1", transaction_id="t1")
        self.log.log(AuditLevel.CRITICAL, "transfer", "blocked", client_id="c2")
        messages = lambda entries: [entry.message for entry in entries]
        self.assertEqual(messages(self.log.filter(level=AuditLevel.WARNING)), ["failed"])
        self.assertEqual(messages(self.log.filter(min_level=AuditLevel.ERROR)), ["rejected", "blocked"])
        self.assertEqual(messages(self.log.filter(event="login")), ["ok", "failed"])
        self.assertEqual(messages(self.log.filter(client_id="c1")), ["ok", "rejected"])
        self.assertEqual(messages(self.log.filter(account_number="a1")), ["failed"])
        self.assertEqual(messages(self.log.filter(transaction_id="t1")), ["rejected"])
        self.assertEqual(messages(self.log.filter(since=datetime(2026, 1, 1, 13),
                                                  until=datetime(2026, 1, 1, 13))), ["failed"])
        self.assertEqual(messages(self.log.filter(event="transfer", client_id="c2")), ["blocked"])

    def test_invalid_arguments(self):
        for arguments in (("info", "login", "ok"), (AuditLevel.INFO, "", "ok"), (AuditLevel.INFO, "login", None)):
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                self.log.log(*arguments)
        with self.assertRaises(ValueError):
            self.log.log(AuditLevel.INFO, "login", "ok", details=["bad"])
        with self.assertRaises(ValueError):
            self.log.filter(min_level="error")
        self.assertEqual(len(self.log), 0)


if __name__ == "__main__":
    unittest.main()
