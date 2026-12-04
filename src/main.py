from demo.demonstrate_bank_account import demonstrate_bank_account
from demo.demonstrate_client import demonstrate_client
from demo.demonstrate_investment import demonstrate_investment
from demo.demonstrate_premium import demonstrate_premium
from demo.demonstrate_savings import demonstrate_savings
from client.client import Client


def main():
    demonstrate_client()

    client = Client("Petr", 25, 0, "Man", "", {})
    demonstrate_bank_account(client)
    demonstrate_savings(client)
    demonstrate_premium(client)
    demonstrate_investment(client)


main()
