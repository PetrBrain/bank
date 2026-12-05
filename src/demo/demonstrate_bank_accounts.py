from decimal import Decimal

from account.investment import InvestmentAccount
from account.premium import PremiumAccount
from account.savings import SavingsAccount
from models.currency import Currency


def demonstrate_bank_accounts(bank, clients):
    print("Bank accounts:")
    ordinary = bank.open_account(clients[0].id, Currency.RUB, 10000)
    savings = bank.open_account(
        clients[0].id, Currency.RUB, 5000,
        account_type=SavingsAccount, monthly_interest_rate=Decimal("0.02"), min_balance=100,
    )
    premium = bank.open_account(
        clients[1].id, Currency.RUB, 2000,
        account_type=PremiumAccount, fee=200, overdraft=300,
    )
    investment = bank.open_account(
        clients[2].id, Currency.RUB, 3000, account_type=InvestmentAccount,
    )
    for account in (ordinary, savings, premium, investment):
        print(account)

    bank.deposit(ordinary.acc, 500)
    bank.withdraw(ordinary.acc, 100)
    print(f"After deposit and withdrawal: {ordinary}")
    savings.apply_monthly_interest()
    print(f"After monthly interest: {savings}")
    bank.withdraw(premium.acc, 1200)
    bank.withdraw(premium.acc, 500)
    bank.withdraw(premium.acc, 200)
    print(f"Premium account using overdraft: {premium}")
    investment.invest("stocks", 500)
    print(f"Investment portfolio: {investment.get_account_info()['invest_portf']}")

    empty = bank.open_account(clients[0].id, Currency.RUB)
    bank.close_account(empty.acc)
    print(f"Closed account: {empty}")
    return ordinary