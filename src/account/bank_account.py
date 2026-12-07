import decimal
import uuid

from account.abstract_account import AbstractAccount
from client.client import Client
from models.account_status import AccountStatus
from models.currency import Currency
from errors import (
    AccountClosedError,
    AccountFrozenError,
    InsufficientFundsError,
    InvalidOperationError,
)
from operating_hours import check_operating_hours
from utils import _to_money


class BankAccount(AbstractAccount):

    currency: Currency
    wd_limit: decimal.Decimal
    d_limit: decimal.Decimal

    def __init__(
            self,
            owner,
            balance,
            status,
            currency,
            acc=None,
            wd_limit= decimal.Decimal("0.5") ,
            d_limit= 100000,
            clock=None,
    ):
        if not isinstance(owner, Client): raise InvalidOperationError("owner must be an instance of Client")
        balance = _to_money(balance, "balance must be a finite number")
        if balance < 0: raise InvalidOperationError("balance cannot be negative")
        if not isinstance(currency, Currency): raise InvalidOperationError("currency must be an instance of Currency")
        if acc is not None and not isinstance(acc, str): raise InvalidOperationError("acc must be an instance of str")
        if not isinstance(status, AccountStatus): raise InvalidOperationError("status must be an instance of AccountStatus")
        if acc is None:
            acc = uuid.uuid4().hex[:8]

        self.wd_limit = wd_limit
        self.d_limit = d_limit
        self._clock = clock

        super().__init__(owner,acc,balance,status)
        self.currency = currency
    def _check_status(self):
        if self._clock is not None:
            check_operating_hours(self._clock())
        if self.status == AccountStatus.FROZEN:
            raise AccountFrozenError("Account is frozen")
        if self.status == AccountStatus.CLOSED:
            raise AccountClosedError("Account is closed")
    def _check_operation(self, amount):
        self._check_status()
        amount = _to_money(amount, "amount must be a finite number")
        if amount <= 0:
            raise InvalidOperationError("amount cannot be negative")
        return amount
    def validate_deposit(self, amount):
        amount = self._check_operation(amount)
        if amount > self.d_limit:
            raise InvalidOperationError("amount cannot be greater than the limit")
        return amount
    def deposit(self, amount):
        self._balance += self.validate_deposit(amount)
    def withdraw(self, amount):
        amount = self._check_operation(amount)
        if amount > (self._balance * self.wd_limit).quantize(decimal.Decimal("0.01")):
            raise InvalidOperationError("amount cannot be greater than the limit")
        if amount > self._balance:
            raise InsufficientFundsError("Insufficient funds")
        self._balance -= amount
    def cancel_withdrawal(self, amount):
        amount = _to_money(amount, "amount must be a finite number")
        if amount <= 0:
            raise InvalidOperationError("amount cannot be negative")
        self._balance += amount
    def get_account_info(self):
        return {
            "acc": self.acc,
            "owner": f"{self.owner.name} {self.owner.last_name}",
            "currency": self.currency.value,
            "balance": self._balance,
            "status": self.status.value
        }
    def __str__(self):
        info = self.get_account_info()
        return (
            f"type: {self.__class__.__name__}, "
            f"client: {info['owner']}, "
            f"number: {info['acc'][-4:]}, "
            f"status: {info['status']}, "
            f"balance: {info['balance']} {info['currency']}"
        )
