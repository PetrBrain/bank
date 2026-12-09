import decimal

from account.bank_account import BankAccount
from errors import InsufficientFundsError, InvalidOperationError


class InvestmentAccount(BankAccount):
    ALLOWED_ASSETS = ("stocks", "bonds", "etf")
    invest_portf: dict

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.invest_portf = {}

    @property
    def total_balance(self):
        return super().total_balance + sum(self.invest_portf.values(), decimal.Decimal("0"))

    def invest(self, asset_type, amount):

        if asset_type not in self.ALLOWED_ASSETS:
            raise InvalidOperationError("invalid asset type")
        amount = self._check_operation(amount)
        if amount > self._balance:
            raise InsufficientFundsError("Insufficient funds")

        self._apply_balance_change(-amount, "invest")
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
