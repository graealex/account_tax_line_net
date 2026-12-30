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

    def _gross(self, lines):
        """What Odoo's exports of invoices and orders take the price of a line from: per line the
        price of one unit, the gross amount, the discount and the amount of the line."""
        tax = self.env["account.tax"]
        base_lines, _tax_lines = self._invoice(lines)._get_rounded_base_and_tax_lines()
        tax._add_and_round_raw_gross_total_excluded_and_discount(base_lines, self.company)
        tax._round_raw_gross_total_excluded_and_discount(base_lines, self.company)
        result = []
        for base_line in base_lines:
            details = base_line["tax_details"]
            result.append(
                (
                    round(details["raw_gross_price_unit_currency"], 6),
                    round(details["gross_total_excluded_currency"], 2),
                    round(details["discount_amount_currency"], 2),
                    round(details["total_excluded_currency"], 2),
                    round(tax._get_gross_total_without_tax(base_line, self.company), 6),
                )
            )
        return result

    def test_price_of_a_rounded_line_is_the_price_entered(self):
        """0.25 x 80.50 = 20.125 is 20.13 on the line. The price stays 80.50; worked out from the
        rounded amount it would be 80.52."""
        quarter, discounted, single, whole = self._gross([(0.25, 80.5, 0.0), (1.0, 1160.0, 13.82), (1.0, 10.25, 10.0), (2.0, 118.75, 0.0)])
        self.assertEqual(quarter, (80.5, 20.13, 0.0, 20.13, 20.125))
        # 1160.00 less 13.82 % is 999.688, on the line 999.69: gross 1160.00, discount 160.31
        self.assertEqual(discounted, (1160.0, 1160.0, 160.31, 999.69, 1160.0))
        # 10.25 less 10 % is 9.225, on the line 9.23: gross 10.25, discount 1.02
        self.assertEqual(single, (10.25, 10.25, 1.02, 9.23, 10.25))
        # a line that needs no rounding is as Odoo has it
        self.assertEqual(whole, (118.75, 237.5, 0.0, 237.5, 237.5))
