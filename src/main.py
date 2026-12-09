from demo.bank_demo import BankDemo
from report.report import ReportBuilder


def main():
    demo = BankDemo()
    demo.fill()

    bank = demo.bank

    # demo.print_all()
    reportBuilder = ReportBuilder(bank)


    client_report = reportBuilder.client_report('83c0978dbcac4cbb97c78467f202cb41')

    print(reportBuilder.to_text(client_report))


main()
