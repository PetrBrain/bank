import decimal

from account.savings import SavingsAccount
from models.account_status import AccountStatus
from models.currency import Currency
from errors import InvalidOperationError


def demonstrate_savings(owner):
    print("\nSavings accounts:")
    savings = SavingsAccount(
        owner, 10000, AccountStatus.ACTIVE, Currency.USD,
        decimal.Decimal("0.01"), decimal.Decimal("1000")
    )
    print("After opening:", savings)
    savings.apply_monthly_interest()
    savings.withdraw(1000)
    print("After interest and withdrawal:", savings)

    savings2 = SavingsAccount(
        owner, 10000, AccountStatus.ACTIVE, Currency.EUR,
        decimal.Decimal("0.01"), decimal.Decimal("8000")
    )
    try:
        savings2.withdraw(2001)
    except InvalidOperationError as error:
        print(error)
    print("Second savings account:", savings2)
