import decimal

from account.bank_account import BankAccount
from errors import InsufficientFundsError, InvalidOperationError
from utils import _to_money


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
