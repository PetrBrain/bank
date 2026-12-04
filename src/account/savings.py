import decimal

from account.bank_account import BankAccount
from errors import InvalidOperationError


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
