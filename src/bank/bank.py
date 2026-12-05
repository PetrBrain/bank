import hashlib
import hmac
import os
from datetime import datetime
from decimal import Decimal

from account.bank_account import BankAccount
from account.investment import InvestmentAccount
from account.premium import PremiumAccount
from account.savings import SavingsAccount
from client.client import Client
from errors import InvalidOperationError
from models.account_status import AccountStatus
from models.currency import Currency


class Bank:
    def __init__(
            self,
            clock=None,
    ):
        self.clients = {}
        self.accounts = {}
        self.suspicious_actions = []
        self._credentials = {}
        self._failed_attempts = {}
        self._clock = clock or datetime.now

    def _check_time(self):
        if self._clock().hour < 5:
            raise InvalidOperationError("operations are unavailable from 00:00 to 05:00")

    def _client(self, client_id):
        if client_id not in self.clients:
            raise InvalidOperationError("client not found")
        return self.clients[client_id]

    def _account(self, account_number):
        if account_number not in self.accounts:
            raise InvalidOperationError("account not found")
        return self.accounts[account_number]


    def add_client(self, client, password):
        self._check_time()
        if not isinstance(client, Client) or client.id in self.clients:
            raise InvalidOperationError("invalid or duplicate client")
        if not isinstance(password, str) or not password:
            raise InvalidOperationError("password must not be empty")
        salt = os.urandom(16)
        password_hash = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200000)
        self.clients[client.id] = client
        self._credentials[client.id] = (salt, password_hash)
        self._failed_attempts[client.id] = 0

    def authenticate_client(self, client_id, password):
        self._check_time()
        client = self._client(client_id)
        if client.status == "blocked":
            return False
        salt, expected = self._credentials[client_id]
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200000) if isinstance(password, str) else b""
        if hmac.compare_digest(actual, expected):
            self._failed_attempts[client_id] = 0
            return True
        self._failed_attempts[client_id] += 1
        self.suspicious_actions.append({"client_id": client_id, "action": "failed_login"})
        if self._failed_attempts[client_id] >= 3:
            client.status = "blocked"
        return False


    def open_account(self, client_id, currency, balance=0, *, account_type=BankAccount, **account_options):
        self._check_time()
        client = self._client(client_id)
        if client.status != "active":
            raise InvalidOperationError("client is not active")
        if account_type not in (BankAccount, SavingsAccount, PremiumAccount, InvestmentAccount):
            raise InvalidOperationError("invalid account type")
        account = account_type(client, balance, AccountStatus.ACTIVE, currency, **account_options)
        if account.acc in self.accounts:
            raise InvalidOperationError("duplicate account number")
        self.accounts[account.acc] = account
        client.account_numbers.append(account.acc)
        return account

    def close_account(self, account_number):
        self._check_time()
        account = self._account(account_number)
        if account.status == AccountStatus.CLOSED:
            raise InvalidOperationError("account is already closed")
        if account.get_account_info()["balance"] != 0:
            raise InvalidOperationError("account balance must be zero")
        account.status = AccountStatus.CLOSED


    def freeze_account(self, account_number):
        self._check_time()
        account = self._account(account_number)
        if account.status != AccountStatus.ACTIVE:
            raise InvalidOperationError("account is not active")
        account.status = AccountStatus.FROZEN

    def unfreeze_account(self, account_number):
        self._check_time()
        account = self._account(account_number)
        if account.status != AccountStatus.FROZEN:
            raise InvalidOperationError("account is not frozen")
        account.status = AccountStatus.ACTIVE

    def search_accounts(self, client_id=None, status=None, currency=None):
        return [account for account in self.accounts.values()
                if (client_id is None or account.owner.id == client_id)
                and (status is None or account.status == status)
                and (currency is None or account.currency == currency)]


    def deposit(self, account_number, amount):
        self._check_time()
        self._account(account_number).deposit(amount)

    def withdraw(self, account_number, amount):
        self._check_time()
        self._account(account_number).withdraw(amount)









    def get_total_balance(self, currency):
        if not isinstance(currency, Currency):
            raise InvalidOperationError("currency must be an instance of Currency")
        return sum((account.get_account_info()["balance"] for account in self.accounts.values()
                    if account.currency == currency), Decimal("0"))

    def get_clients_ranking(self, currency):
        if not isinstance(currency, Currency):
            raise InvalidOperationError("currency must be an instance of Currency")
        totals = {client_id: Decimal("0") for client_id in self.clients}
        for account in self.accounts.values():
            if account.currency == currency:
                totals[account.owner.id] += account.get_account_info()["balance"]
        return sorted(((self.clients[client_id], balance) for client_id, balance in totals.items()),
                      key=lambda item: item[1], reverse=True)