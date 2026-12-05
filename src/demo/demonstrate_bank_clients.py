from client.client import Client


def demonstrate_bank_clients(bank):
    print("Bank clients:")
    clients = [
        Client("Petr", 25, "Man", "Ivanovich", {"phone": "+70000000001"}),
        Client("Anna", 30, "Smith", "Petrovna", {"email": "anna@example.com"}),
        Client("Ivan", 40, "Ivanov", "Petrovich", {}),
    ]
    for client in clients:
        bank.add_client(client, "secret")
        print(f"{client.last_name} {client.name}: {client.id}, age: {client.age}")

    try:
        Client("Alex", 17, "Ivanov", "Ivanovich", {})
    except ValueError as error:
        print(f"Underage client rejected: {error}")
    return clients