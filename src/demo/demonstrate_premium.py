from account.premium import PremiumAccount
from models.account_status import AccountStatus
from models.currency import Currency


def demonstrate_premium(owner):
    print("\nPremium accounts:")
    premium = PremiumAccount(owner, 10000, AccountStatus.ACTIVE, Currency.RUB)
    print("After opening:", premium)
    premium.deposit(2000)
    premium.withdraw(12000)
    print("After deposit and withdrawal with overdraft:", premium)

    premium2 = PremiumAccount(owner, 20000, AccountStatus.ACTIVE, Currency.USD)
    premium2.withdraw(3000)
    print("Second premium account:", premium2)
