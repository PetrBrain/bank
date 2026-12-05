from models.currency import Currency


def demonstrate_bank_summary(bank, client):
    print("Bank summary:")
    print(f"Accounts for {client.name}:")
    for account in bank.search_accounts(client_id=client.id):
        print(account)
    print(f"Total balance in RUB: {bank.get_total_balance(Currency.RUB)}")
    print("Client ranking in RUB:")
    for ranked_client, balance in bank.get_clients_ranking(Currency.RUB):
        print(f"{ranked_client.name} {ranked_client.last_name}: {balance}")