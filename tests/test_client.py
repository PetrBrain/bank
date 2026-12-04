import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from account.bank_account import BankAccount
from client.client import Client
from models.account_status import AccountStatus
from models.currency import Currency


class ClientTest(unittest.TestCase):
    def test_client_fields_and_independent_accounts(self):
        client = Client("Petr", 18, 100, "Man", "Ivanovich", {"phone": "123"})
        other = Client("Anna", 25, 0, "Smith", "", {})
        client.account_numbers.append("12345678")
        self.assertEqual((client.name, client.last_name, client.patronymic), ("Petr", "Man", "Ivanovich"))
        self.assertEqual(client.age, 18)
        self.assertEqual(client.balance, 100)
        self.assertEqual(client.contacts, {"phone": "123"})
        self.assertEqual(client.status, "active")
        self.assertNotEqual(client.id, other.id)
        self.assertEqual(other.account_numbers, [])

    def test_age_validation(self):
        for age in (17, -1, True, 18.5, "18"):
            with self.subTest(age=age), self.assertRaises(ValueError):
                Client("Petr", age, 0, "Man", "", {})

    def test_client_can_own_account(self):
        client = Client("Petr", 25, 0, "Man", "", {})
        account = BankAccount(client, 0, AccountStatus.ACTIVE, next(iter(Currency)))
        self.assertEqual(account.get_account_info()["owner"], "Petr Man")


if __name__ == "__main__":
    unittest.main()