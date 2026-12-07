from demo.bank_demo import BankDemo


def main():
    demo = BankDemo()
    demo.fill()

    bank = demo.bank

    demo.print_all()

main()
