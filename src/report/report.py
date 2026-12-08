from bank.bank import Bank


class ReportBuilder:
    def __init__(self, bank: Bank):
        self.bank = bank

    def client(self, id):

        for client_id, client in self.bank.clients.items():
            print(client_id)
            print(vars(client))
            print()
        # print(self.bank.clients['2515da79fcf848eab987c3e3efbd95d8'])


