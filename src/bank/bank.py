import hashlib
import hmac
import os
from datetime import datetime
from decimal import Decimal
from functools import wraps
from inspect import signature

from account.bank_account import BankAccount
from account.investment import InvestmentAccount
from account.premium import PremiumAccount
from account.savings import SavingsAccount
from bank.bank_action import BankAction
from client.client import Client
from errors import InvalidOperationError
from models.account_status import AccountStatus
from models.audit_level import AuditLevel
from models.currency import Currency
from operating_hours import check_operating_hours


def bank_operation(method):
    @wraps(method)
    def wrapper(self, *args, **kwargs):
        timestamp = self._clock()
        arguments = signature(method).bind_partial(self, *args, **kwargs).arguments
        client = arguments.get("client")
        client_id = client.id if isinstance(client, Client) else arguments.get("client_id")
        action = BankAction(method.__name__, timestamp, client_id, arguments.get("account_number"))
        self.actions.append(action)
        try:
            self._check_time(timestamp)
            previous_attempts = None
            if method.__name__ == "authenticate_client" and client_id is not None:
                previous_attempts = self._failed_attempts.get(client_id, 0)
            result = method(self, *args, **kwargs)
        except Exception as error:
            self._audit_action(action, AuditLevel.ERROR, str(error), error_type=type(error).__name__)
            raise
        action.success = result if method.__name__ == "authenticate_client" else True
        if method.__name__ == "open_account":
            action.account_number = result.acc
        if method.__name__ == "authenticate_client" and previous_attempts == 2:
            if self._failed_attempts[client_id] == 3:
                action.set_suspicious(True)
        if action.suspicious:
            self._audit_action(action, AuditLevel.CRITICAL, "suspicious action")
        elif not action.success:
            self._audit_action(action, AuditLevel.WARNING, "action failed")
        else:
            self._audit_action(action, AuditLevel.INFO, "action completed")
        return result
    return wrapper


class Bank:
    def __init__(
            self,
            clock=None,
            audit_log=None,
    ):
        self.clients = {}
        self.accounts = {}
        self.transactions = []
        self.actions = []
        self._balance_history = []
        self._credentials = {}
        self._failed_attempts = {}
        self._clock = clock or datetime.now
        self.audit_log = audit_log

    def _audit_action(self, action, level, message, **details):
        if self.audit_log is None:
            return
        self.audit_log.log(level, action.action, message, client_id=action.client_id,
                           account_number=action.account_number,
                           details={"success": action.success, "suspicious": action.suspicious, **details})

    def _check_time(self, timestamp):
        check_operating_hours(timestamp)

    def _client(self, client_id):
        if client_id not in self.clients:
            raise InvalidOperationError("client not found")
        return self.clients[client_id]

    def _account(self, account_number):
        if account_number not in self.accounts:
            raise InvalidOperationError("account not found")
        return self.accounts[account_number]


    @bank_operation
    def add_client(self, client, password):
        if not isinstance(client, Client) or client.id in self.clients:
            raise InvalidOperationError("invalid or duplicate client")
        if not isinstance(password, str) or not password:
            raise InvalidOperationError("password must not be empty")
        salt = os.urandom(16)
        password_hash = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200000)
        self.clients[client.id] = client
        self._credentials[client.id] = (salt, password_hash)
        self._failed_attempts[client.id] = 0

    @bank_operation
    def authenticate_client(self, client_id, password):
        client = self._client(client_id)
        if client.status == "blocked":
            return False
        salt, expected = self._credentials[client_id]
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200000) if isinstance(password, str) else b""
        if hmac.compare_digest(actual, expected):
            self._failed_attempts[client_id] = 0
            return True
        self._failed_attempts[client_id] += 1
        if self._failed_attempts[client_id] >= 3:
            client.status = "blocked"
        return False


    @bank_operation
    def open_account(self, client_id, currency, balance=0, *, account_type=BankAccount, **account_options):
        client = self._client(client_id)
        if client.status != "active":
            raise InvalidOperationError("client is not active")
        if account_type not in (BankAccount, SavingsAccount, PremiumAccount, InvestmentAccount):
            raise InvalidOperationError("invalid account type")
        account = account_type(client, balance, AccountStatus.ACTIVE, currency,
                               clock=self._clock, **account_options)
        if account.acc in self.accounts:
            raise InvalidOperationError("duplicate account number")
        self.accounts[account.acc] = account
        client.account_numbers.append(account.acc)
        self._balance_history.extend(account.balance_history)
        account.set_balance_listener(self._balance_history.append)
        return account

    @bank_operation
    def close_account(self, account_number):
        account = self._account(account_number)
        if account.status == AccountStatus.CLOSED:
            raise InvalidOperationError("account is already closed")
        if account.total_balance != 0:
            raise InvalidOperationError("account balance must be zero")
        account.status = AccountStatus.CLOSED


    @bank_operation
    def freeze_account(self, account_number):
        account = self._account(account_number)
        if account.status != AccountStatus.ACTIVE:
            raise InvalidOperationError("account is not active")
        account.status = AccountStatus.FROZEN

    @bank_operation
    def unfreeze_account(self, account_number):
        account = self._account(account_number)
        if account.status != AccountStatus.FROZEN:
            raise InvalidOperationError("account is not frozen")
        account.status = AccountStatus.ACTIVE

    @bank_operation
    def search_accounts(self, client_id=None, status=None, currency=None):
        return [account for account in self.accounts.values()
                if (client_id is None or account.owner.id == client_id)
                and (status is None or account.status == status)
                and (currency is None or account.currency == currency)]


    @property
    def balance_history(self):
        return tuple(self._balance_history)

    def get_balance_history(self, client_id=None, account_number=None, currency=None):
        if currency is not None and not isinstance(currency, Currency):
            raise InvalidOperationError("currency must be an instance of Currency")
        return [
            record for record in self._balance_history
            if (client_id is None or record.client_id == client_id)
            and (account_number is None or record.account_number == account_number)
            and (currency is None or record.currency == currency)
        ]

    @bank_operation
    def get_total_balance(self, currency):
        return self.calculate_total_balance(currency)

    @bank_operation
    def get_clients_ranking(self, currency):
        return self.calculate_clients_ranking(currency)

    def calculate_total_balance(self, currency):
        if not isinstance(currency, Currency):
            raise InvalidOperationError("currency must be an instance of Currency")
        return sum((account.total_balance for account in self.accounts.values()
                    if account.currency == currency), Decimal("0"))

    def calculate_clients_ranking(self, currency):
        if not isinstance(currency, Currency):
            raise InvalidOperationError("currency must be an instance of Currency")
        totals = {client_id: Decimal("0") for client_id in self.clients}
        for account in self.accounts.values():
            if account.currency == currency:
                totals[account.owner.id] += account.total_balance
        return sorted(((self.clients[client_id], balance) for client_id, balance in totals.items()),
                      key=lambda item: item[1], reverse=True)