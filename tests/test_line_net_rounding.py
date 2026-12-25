from odoo import Command
from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestLineNetRounding(AccountTestInvoicingCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.company_data["company"]
        cls.company.tax_calculation_rounding_method = "round_globally"
        cls.tax19 = cls.env["account.tax"].create(
            {"name": "19 % line net test", "amount": 19.0, "amount_type": "percent", "type_tax_use": "sale", "price_include_override": "tax_excluded"}
        )

    def _invoice(self, lines):
        return self.env["account.move"].create(
            {
                "move_type": "out_invoice",
                "partner_id": self.partner_a.id,
                "invoice_date": "2027-01-04",
                "invoice_line_ids": [
                    Command.create({"name": "line", "quantity": qty, "price_unit": price, "discount": discount, "tax_ids": [Command.set(self.tax19.ids)]})
                    for qty, price, discount in lines
                ],
            }
        )

    def _check(self, invoice, untaxed, tax):
        lines = invoice.invoice_line_ids.filtered(lambda line: line.display_type == "product")
        self.assertAlmostEqual(sum(lines.mapped("price_subtotal")), untaxed, 2)
        self.assertAlmostEqual(invoice.amount_untaxed, untaxed, 2)
        self.assertAlmostEqual(invoice.amount_tax, tax, 2)
        self.assertAlmostEqual(invoice.amount_total, untaxed + tax, 2)

    def test_quarter_hours(self):
        """3 x (0.25 x 80.50 = 20.125): lines 3 x 20.13 = 60.39; Odoo alone says 60.38."""
        self._check(self._invoice([(0.25, 80.5, 0.0)] * 3), 60.39, 11.47)

    def test_discount_line(self):
        """A discounted line: 20.125 + 999.688 + 580.00 -> lines 1599.82, VAT 303.97."""
        self._check(self._invoice([(0.25, 80.5, 0.0), (1.0, 1160.0, 13.82), (1.0, 580.0, 0.0)]), 1599.82, 303.97)

    def test_vat_once_per_document(self):
        """Line by line the VAT would be 6 x 45.13 + 22.56 = 293.34; 19 % of 1543.75 is 293.31."""
        self._check(self._invoice([(2.0, 118.75, 0.0)] * 6 + [(1.0, 118.75, 0.0)]), 1543.75, 293.31)

    def test_posting_keeps_amounts(self):
        invoice = self._invoice([(0.25, 80.5, 0.0)] * 3)
        invoice.action_post()
        self._check(invoice, 60.39, 11.47)
        receivable = invoice.line_ids.filtered(lambda line: line.account_id.account_type == "asset_receivable")
        self.assertAlmostEqual(sum(receivable.mapped("debit")), 71.86, 2)

    def test_round_per_line_untouched(self):
        self.company.tax_calculation_rounding_method = "round_per_line"
        self._check(self._invoice([(2.0, 118.75, 0.0)] * 6 + [(1.0, 118.75, 0.0)]), 1543.75, 293.34)
