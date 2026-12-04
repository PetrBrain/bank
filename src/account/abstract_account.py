import decimal
from abc import ABC, abstractmethod

from models.account_status import AccountStatus
from models.owner import Owner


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
