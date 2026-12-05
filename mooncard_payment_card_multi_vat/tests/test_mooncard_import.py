# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

import base64

from odoo.modules.module import get_resource_path
from odoo.tests.common import TransactionCase, new_test_user


class TestMooncardMultiVatImport(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        lang = cls.env['res.lang'].with_context(active_test=False).search([('code', '=', "fr_FR")], limit=1)
        lang.write({"active": True})
        cls.env["account.account"].create(
            {
                "account_type": "expense",
                "name": "test expense 1",
                "code": "62510030",
            }
        )
        cls.env["account.account"].create(
            {
                "account_type": "expense",
                "name": "test expense 2",
                "code": "62510000",
            }
        )
        cls.env["account.account"].create(
            {
                "account_type": "expense",
                "name": "test expense 2",
                "code": "62510020",
            }
        )
        cls.accountant = new_test_user(
            cls.env,
            login="mooncard_accountant",
            groups="account.group_account_invoice",
        )

    def _import_sample(self):
        old_transactions = self.env["newgen.payment.card.transaction"].search([])
        file_path = get_resource_path(
            "mooncard_payment_card_multi_vat", "tests/", "statement_sample.csv"
        )
        data = open(file_path, "rb").read()
        data = base64.b64encode(data)
        wizard = (
            self.env["mooncard.csv.import"]
            .with_user(self.accountant)
            .create({"mooncard_file": data})
        )
        wizard.mooncard_import()
        transactions = self.env["newgen.payment.card.transaction"].search([])
        return transactions - old_transactions

    def test_import_multi_vat(self):
        new_transactions = self._import_sample()
        self.assertEqual(len(new_transactions), 6)
        transaction = new_transactions.filtered(
            lambda t: t.description == "Déplacement1"
        )
        self.assertEqual(len(transaction.vat_line_ids), 2)
        vat_20 = transaction.vat_line_ids.filtered(
            lambda li: li.expense_account_id.code == "62510000"
        )
        vat_10 = transaction.vat_line_ids.filtered(
            lambda li: li.expense_account_id.code == "62510020"
        )
        self.assertEqual(vat_20.vat_company_currency, -2.17)
        self.assertEqual(vat_20.subtotal_company_currency, -8.68)
        self.assertEqual(vat_20.vat_rate, 20.0)
        self.assertEqual(vat_10.vat_company_currency, -3.95)
        self.assertEqual(vat_10.subtotal_company_currency, -35.55)
        self.assertEqual(vat_10.vat_rate, 10.0)

    def test_import_rate_column_without_vat_merged_into_exempt(self):
        new_transactions = self._import_sample()
        transaction = new_transactions.filtered(
            lambda t: t.description == "Déplacement4"
        )
        vat_line = transaction.vat_line_ids
        self.assertEqual(len(vat_line), 1)
        self.assertEqual(vat_line.vat_rate, 0.0)
        self.assertEqual(vat_line.vat_company_currency, 0.0)
        self.assertEqual(vat_line.subtotal_company_currency, -25.0)
        self.assertEqual(vat_line.total_company_currency, -25.0)
        self.assertEqual(vat_line.expense_account_id.code, "62510030")

    def test_import_rate_column_without_vat_and_no_exempt_column(self):
        new_transactions = self._import_sample()
        transaction = new_transactions.filtered(
            lambda t: t.description == "Déplacement5"
        )
        vat_line = transaction.vat_line_ids
        self.assertEqual(len(vat_line), 1)
        self.assertEqual(vat_line.vat_rate, 0.0)
        self.assertEqual(vat_line.vat_company_currency, 0.0)
        self.assertEqual(vat_line.subtotal_company_currency, -30.0)
        self.assertEqual(vat_line.total_company_currency, -30.0)
        self.assertEqual(vat_line.expense_account_id.code, "62510020")
