import decimal

from account.bank_account import BankAccount
from errors import InvalidOperationError
from utils import _to_money


class SavingsAccount(BankAccount):
    monthly_interest_rate: decimal.Decimal
    min_balance: decimal.Decimal

    def __init__(
            self, owner, balance,
            status, currency, monthly_interest_rate,
            min_balance, **kwargs
    ):
        super().__init__(owner, balance, status, currency, **kwargs)
        self.monthly_interest_rate = _to_money(
            monthly_interest_rate, "monthly interest rate must be a finite number"
        )
        if self.monthly_interest_rate < 0 or self.monthly_interest_rate > 1:
            raise InvalidOperationError("monthly interest rate must be between 0 and 1")
        self.min_balance = _to_money(min_balance, "min balance must be a finite number")
        if self.min_balance < 0:
            raise InvalidOperationError("min balance cannot be negative")

    def apply_monthly_interest(self):
        self._check_status()
        month_profit = self._balance * self.monthly_interest_rate
        month_profit = month_profit.quantize(decimal.Decimal("0.01"))
        self._apply_balance_change(month_profit, "monthly_interest")

    def withdraw(self, amount):
        amount = self._check_operation(amount)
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
