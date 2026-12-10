from demo.bank_demo import BankDemo
from report.report import ReportBuilder


def main():
    demo = BankDemo()
    demo.fill()

    bank = demo.bank

    # demo.print_all()
    reportBuilder = ReportBuilder(bank)


    # client_report = reportBuilder.client_report('83c0978dbcac4cbb97c78467f202cb41')
    # bank_report = reportBuilder.bank_report ()
    risk_report = reportBuilder.risk_report()

    # print(reportBuilder.to_text(client_report))
    # print(reportBuilder.to_text(bank_report))
    print(reportBuilder.to_text(risk_report))

    reportBuilder.export_to_json(risk_report, 'risk_report')
    reportBuilder.export_to_csv(risk_report, 'risk_report')
    reportBuilder.save_charts(risk_report, 'risk_report')
main()
