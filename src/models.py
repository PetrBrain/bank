import decimal
import uuid
from abc import abstractmethod, ABC
from enum import Enum

from utils import _to_money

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

class AccountFrozenError (Exception):
    pass
class AccountClosedError(Exception):
    pass
class InvalidOperationError(Exception):
    pass
class InsufficientFundsError (Exception):
    pass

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
            d_limit= 100000
    ):
        if not isinstance(owner, Owner): raise InvalidOperationError("owner must be an instance of Owner")
        balance = _to_money(balance, "balance must be a finite number")
        if balance < 0: raise InvalidOperationError("balance cannot be negative")
        if not isinstance(currency, Currency): raise InvalidOperationError("currency must be an instance of Currency")
        if acc is not None and not isinstance(acc, str): raise InvalidOperationError("acc must be an instance of str")
        if not isinstance(status, AccountStatus): raise InvalidOperationError("status must be an instance of AccountStatus")
        if acc is None:
            acc = uuid.uuid4().hex[:8]

        self.wd_limit = wd_limit
        self.d_limit = d_limit

        super().__init__(owner,acc,balance,status)
        self.currency = currency
    def _check_operation(self, amount):
        if self.status == AccountStatus.FROZEN:
            raise AccountFrozenError("Account is frozen")
        if self.status == AccountStatus.CLOSED:
            raise AccountClosedError("Account is closed")
        amount = _to_money(amount, "amount must be a finite number")
        if amount <= 0:
            raise InvalidOperationError("amount cannot be negative")
        return amount
    def deposit(self, amount):
        amount = self._check_operation(amount)
        if amount > self.d_limit:
            raise InvalidOperationError("amount cannot be greater than the limit")
        self._balance += amount
    def withdraw(self, amount):
        amount = self._check_operation(amount)
        if amount > (self._balance * self.wd_limit).quantize(decimal.Decimal("0.01")):
            raise InvalidOperationError("amount cannot be greater than the limit")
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


class SavingsAccount(BankAccount):
    monthly_interest_rate: decimal.Decimal
    min_balance: decimal.Decimal

    def __init__(
            self, owner, balance,
            status, currency, monthly_interest_rate,
            min_balance, acc=None
    ):
        super().__init__(owner, balance, status, currency, acc)
        self.monthly_interest_rate = monthly_interest_rate
        self.min_balance = min_balance

    def apply_monthly_interest(self):
        month_profit = self._balance * self.monthly_interest_rate
        month_profit = month_profit.quantize(decimal.Decimal("0.01"))
        self._balance += month_profit

    def withdraw(self, amount):
        if self._balance - amount < self.min_balance:
            raise InvalidOperationError("Balance would fall below min balance")
        super().withdraw(amount)

    def get_account_info(self):
        info = super().get_account_info()
        info["min_balance"] = self.min_balance
        info["monthly_interest_rate"] = self.monthly_interest_rate
        return info

    def __str__(self):
        str_info = super().__str__()
        str_info += f", min_balance: {self.min_balance}, monthly_interest_rate: {self.monthly_interest_rate}"
        return str_info


class PremiumAccount(BankAccount):
    fee: decimal.Decimal
    incrsd_wd_limit: decimal.Decimal
    incrsd_d_limit: decimal.Decimal
    overdraft: decimal.Decimal

    def __init__(
            self, *args,
            fee=1000, incrsd_wd_limit=decimal.Decimal("0.1"), incrsd_d_limit=50000,
            overdraft=50000,
            **kwargs
    ):
        super().__init__(*args, **kwargs)
        self.fee = _to_money(fee, "fee must be a finite number")
        if self.fee < 0: raise InvalidOperationError("fee cannot be negative")
        if self._balance < self.fee: raise InsufficientFundsError("Insufficient balance to open account")
        self._balance -= self.fee
        self.incrsd_wd_limit = incrsd_wd_limit
        self.incrsd_d_limit = incrsd_d_limit
        self.overdraft = overdraft
        self.wd_limit += self.incrsd_wd_limit
        self.d_limit += self.incrsd_d_limit

    def withdraw(self, amount):
        amount = self._check_operation(amount)
        available = self._balance + self.overdraft
        if amount > (available * self.wd_limit).quantize(decimal.Decimal("0.01")):
            raise InvalidOperationError("amount cannot be greater than the limit")
        if amount > available:
            raise InsufficientFundsError("Insufficient funds")
        self._balance -= amount

    def get_account_info(self):
        info = super().get_account_info()
        info.update({
            "fee": self.fee,
            "incrsd_wd_limit": self.incrsd_wd_limit,
            "incrsd_d_limit": self.incrsd_d_limit,
            "overdraft": self.overdraft
        })
        return info

    def __str__(self):
        return (f"{super().__str__()}, fee: {self.fee}, "
                f"incrsd_wd_limit: {self.incrsd_wd_limit}, "
                f"incrsd_d_limit: {self.incrsd_d_limit}, overdraft: {self.overdraft}")


class InvestmentAccount(BankAccount):
    ALLOWED_ASSETS = ("stocks", "bonds", "etf")
    invest_portf: dict

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.invest_portf = {}

    def invest(self, asset_type, amount):

        if asset_type not in self.ALLOWED_ASSETS:
            raise InvalidOperationError("invalid asset type")
        amount = self._check_operation(amount)
        if amount > self._balance:
            raise InsufficientFundsError("Insufficient funds")

        self._balance -= amount
        self.invest_portf[asset_type] = self.invest_portf.get(asset_type, decimal.Decimal("0")) + amount

    def project_yearly_growth(self, growth_rates):
        growth = decimal.Decimal("0")
        for asset_type, amount in self.invest_portf.items():
            growth += amount * decimal.Decimal(str(growth_rates[asset_type]))
        return growth

    def withdraw(self, amount):
        return super().withdraw(amount)

    def get_account_info(self):
        info = super().get_account_info()
        info.update({"invest_portf": self.invest_portf})
        return info

    def __str__(self):
        return f"{super().__str__()}, invest_portf: {self.invest_portf}"



