from client.client import Client


def demonstrate_client():
    clients = [
        Client("Petr", 25, 0, "Man", "Ivanovich", {"phone": "+70000000001"}),
        Client("Anna", 30, 0, "Smith", "Petrovna", {"email": "anna@example.com"}),
    ]

    print("Clients:")
    for client in clients:
        print(f"Name: {client.last_name} {client.name} {client.patronymic}")
        print(f"ID: {client.id}, age: {client.age}, status: {client.status}")
        print(f"Contacts: {client.contacts}, accounts: {client.account_numbers}")

    try:
        Client("Ivan", 17, 0, "Ivanov", "Ivanovich", {})
    except ValueError as error:
        print(error)