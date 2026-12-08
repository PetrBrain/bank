from demo.bank_demo import BankDemo
from report.report import ReportBuilder


def main():
    demo = BankDemo()
    demo.fill()

    bank = demo.bank

    # demo.print_all()
    reportBuilder = ReportBuilder(bank)

    reportBuilder.client('c2223e579e0e4c6182a491bb01f96940')



main()
