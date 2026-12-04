from account.investment import InvestmentAccount
from models.account_status import AccountStatus
from models.currency import Currency


def demonstrate_investment(owner):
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
