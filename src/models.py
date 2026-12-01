import decimal
import uuid
from abc import abstractmethod, ABC
from enum import Enum

class AccountStatus(Enum):
    ACTIVE = "active"
    FROZEN = "frozen"
    CLOSED = "closed"

class Currency(Enum):
    RUB = "RUB"
    USD = "USD"
    EUR = "EUR"
    KZT = "KZT"
    CNY = "CNY"

class Owner:
    name: str
    last_name: str
    def __init__(self, name, last_name):
        self.name = name
        self.last_name = last_name

class AbstractAccount(ABC):
    _balance: decimal.Decimal
    acc: str
    owner: Owner
    status: AccountStatus
    def __init__(self, owner, acc, balance, status):
        self.acc = acc
        self.owner = owner
        self._balance = balance
        self.status = status
    @abstractmethod
    def deposit(self, amount):
        pass
    @abstractmethod
    def withdraw(self, amount):
        pass
    @abstractmethod
    def get_account_info(self):
        pass

class AccountFrozenError (Exception):
    pass
class AccountClosedError(Exception):
    pass
class InvalidOperationError(Exception):
    pass
class InsufficientFundsError (Exception):
    pass



class BankAccount(AbstractAccount):
    currency: Currency
    def __init__(self, owner, balance, status, currency, acc=None):

        if not isinstance(owner, Owner): raise InvalidOperationError("owner must be an instance of Owner")
        if balance < 0: raise InvalidOperationError("balance cannot be negative")
        if not isinstance(currency, Currency): raise InvalidOperationError("currency must be an instance of Currency")
        if acc is not None and not isinstance(acc, str): raise InvalidOperationError("acc must be an instance of str")
        if not isinstance(status, AccountStatus): raise InvalidOperationError("status must be an instance of AccountStatus")

        if acc is None:
            acc = uuid.uuid4().hex[:8]

        super().__init__(owner,acc,balance,status)
        self.currency = currency

    def _check_operation(self, amount):
        if self.status == AccountStatus.FROZEN:
            raise AccountFrozenError("Account is frozen")
        if self.status == AccountStatus.CLOSED:
            raise AccountClosedError("Account is closed")
        if amount <= 0:
            raise InvalidOperationError("amount cannot be negative")

    def deposit(self, amount):
        self._check_operation(amount)
        self._balance += amount

    def withdraw(self, amount):
        self._check_operation(amount)
        if amount > self._balance:
            raise InsufficientFundsError("Insufficient funds")
        self._balance -= amount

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