from demo.demonstrate_bank_account import demonstrate_bank_account
from demo.demonstrate_investment import demonstrate_investment
from demo.demonstrate_premium import demonstrate_premium
from demo.demonstrate_savings import demonstrate_savings
from models.owner import Owner


def main():
    owner = Owner("Petr", "Man")
    demonstrate_bank_account(owner)
    demonstrate_savings(owner)
    demonstrate_premium(owner)
    demonstrate_investment(owner)


main()
