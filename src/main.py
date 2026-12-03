import decimal

from models import (
    Owner, BankAccount, SavingsAccount, PremiumAccount, InvestmentAccount,
    AccountStatus, Currency, AccountFrozenError, AccountClosedError, InvalidOperationError,
)


owner = Owner("Petr", "Man")

account = BankAccount(
    owner,
    10000,
    AccountStatus.ACTIVE,
    Currency.USD
)
print(account)

account.deposit(900)
account.withdraw(100)
print(account)

frozen = BankAccount(
    owner,
    500,
    AccountStatus.FROZEN,
    Currency.EUR
)

try:
    frozen.deposit(100)
except AccountFrozenError as error:
    print(error)

closed = BankAccount(owner, 500, AccountStatus.CLOSED, Currency.USD)
try:
    closed.withdraw(100)
except AccountClosedError as error:
    print(error)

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

print("\nPremium accounts:")
premium = PremiumAccount(owner, 10000, AccountStatus.ACTIVE, Currency.RUB)
print("After opening:", premium)
premium.deposit(2000)
premium.withdraw(12000)
print("After deposit and withdrawal with overdraft:", premium)

premium2 = PremiumAccount(owner, 20000, AccountStatus.ACTIVE, Currency.USD)
premium2.withdraw(3000)
print("Second premium account:", premium2)

print("\nInvestment accounts:")
growth_rates = {"stocks": 0.10, "bonds": 0.04, "etf": 0.07}
investment = InvestmentAccount(owner, 20000, AccountStatus.ACTIVE, Currency.RUB)
investment.invest("stocks", 5000)
investment.invest("bonds", 3000)
investment.invest("etf", 2000)
print(investment)
print("Expected yearly growth:", investment.project_yearly_growth(growth_rates))

investment2 = InvestmentAccount(owner, 15000, AccountStatus.ACTIVE, Currency.USD)
investment2.deposit(1000)
investment2.invest("stocks", 2000)
investment2.invest("stocks", 1000)
investment2.withdraw(2000)
print(investment2)
print("Expected yearly growth:", investment2.project_yearly_growth(growth_rates))

