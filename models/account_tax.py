from odoo import api, models
from odoo.tools import float_compare, float_round

# What a line came to before this module rounded it, in the currency of the document.
UNROUNDED = "line_net_unrounded_total_excluded_currency"


class AccountTax(models.Model):
    _inherit = "account.tax"

    @api.model
    def _add_tax_details_in_base_line(self, base_line, company, rounding_method=None):
        """Round the amount of every line to the currency before the document adds the lines up.

        Odoo's "Round per Tax" (round_globally) adds up the unrounded line amounts
        (0.25 x 80.50 = 20.125) and rounds the sum. The printed lines are rounded one
        by one (20.13), so the net amount of a document can end up one cent below the
        sum of its lines. EN 16931 (rules BR-CO-10, BR-CO-17) and the systems of the
        customers calculate in this order instead:

            1. line net amount = quantity x price - discount, rounded to the cent
            2. document net amount = sum of the line net amounts
            3. VAT = document net amount x rate, rounded to the cent once

        Step 1 is done here: the unrounded amounts of the line are scaled so that its
        base is the rounded line amount. The tax of the line stays unrounded (rate x
        rounded base), Odoo then rounds the sum per tax as before (step 3).

        Left as Odoo calculates it: "Round per Line", taxes included in the price,
        taxes that are not a percentage, and the special computation modes.
        """
        res = super()._add_tax_details_in_base_line(base_line, company, rounding_method=rounding_method)
        method = rounding_method or company.tax_calculation_rounding_method
        if method != "round_globally" or base_line.get("special_mode"):
            return res
        taxes = base_line["tax_ids"].flatten_taxes_hierarchy()
        if any(tax.price_include or tax.amount_type != "percent" for tax in taxes):
            return res
        details = base_line["tax_details"]
        raw = details["raw_total_excluded_currency"]
        rounded = base_line["currency_id"].round(raw)
        if not raw or float_compare(raw, rounded, precision_digits=9) == 0:
            return res
        details[UNROUNDED] = raw
        factor = rounded / raw
        for key in ("raw_total_excluded_currency", "raw_total_excluded", "raw_total_included_currency", "raw_total_included"):
            details[key] *= factor
        details["raw_total_excluded_currency"] = rounded
        for tax_data in details["taxes_data"]:
            for key in ("raw_tax_amount_currency", "raw_tax_amount", "raw_base_amount_currency", "raw_base_amount", "tax_amount", "base_amount"):
                if tax_data.get(key):
                    tax_data[key] *= factor
        return res

    # ------------------------------------------------------------------
    # The gross amount and the price of a rounded line
    # ------------------------------------------------------------------
    # Odoo works the amount of a line before its discount, and from it the price of one unit, out
    # backwards from the unrounded amount of the line: 20.125 / 0.25 = 80.50. The exports of
    # invoices and orders (ZUGFeRD / Factur-X, XRechnung, Peppol BIS 3) write that price. From the
    # rounded amount it comes out beside the price entered: 20.13 / 0.25 = 80.52. So the unrounded
    # amount is kept for a line this module rounded, and the two helpers below start from it.

    @api.model
    def _line_net_unrounded_gross_total(self, base_line, in_foreign_currency=True, account_discount_base_lines=False):
        """The amount of ``base_line`` before its discount, worked out from its unrounded amount.
        None where Odoo's own way applies: a line this module did not round, amounts in the
        currency of the company, a discount of 100 %, global discounts taken into account."""
        if not in_foreign_currency or account_discount_base_lines:
            return None
        unrounded = base_line["tax_details"].get(UNROUNDED)
        discount_factor = 1 - (base_line["discount"] or 0.0) / 100.0
        if unrounded is None or not discount_factor:
            return None
        return unrounded / discount_factor

    @api.model
    def _get_gross_total_without_tax(self, base_line, company, in_foreign_currency=True, account_discount_base_lines=False, precision_digits=None):
        gross = super()._get_gross_total_without_tax(
            base_line,
            company,
            in_foreign_currency=in_foreign_currency,
            account_discount_base_lines=account_discount_base_lines,
            precision_digits=precision_digits,
        )
        unrounded = self._line_net_unrounded_gross_total(base_line, in_foreign_currency, account_discount_base_lines)
        if unrounded is None:
            return gross
        return unrounded if precision_digits is None else float_round(unrounded, precision_digits=precision_digits)

    @api.model
    def _add_and_round_raw_gross_total_excluded_and_discount(
        self,
        base_lines,
        company,
        precision_digits=6,
        apply_strict_tolerance=False,
        in_foreign_currency=True,
        account_discount_base_lines=False,
    ):
        """For a line this module rounded: the gross amount and the price of one unit from the
        unrounded amount of the line, and as its discount what lies between the gross amount,
        rounded to the cent, and the amount of the line. A line of 1 x 10.25 less 10 % is 9.23;
        its gross amount is 10.25 and its discount 1.02."""
        res = super()._add_and_round_raw_gross_total_excluded_and_discount(
            base_lines,
            company,
            precision_digits=precision_digits,
            apply_strict_tolerance=apply_strict_tolerance,
            in_foreign_currency=in_foreign_currency,
            account_discount_base_lines=account_discount_base_lines,
        )
        if apply_strict_tolerance:
            return res
        for base_line in base_lines or []:
            gross = self._line_net_unrounded_gross_total(base_line, in_foreign_currency, account_discount_base_lines)
            if gross is None:
                continue
            details = base_line["tax_details"]
            details["raw_gross_total_excluded_currency"] = float_round(gross, precision_digits=precision_digits)
            details["raw_gross_price_unit_currency"] = self._get_price_unit_without_tax(
                base_line=base_line,
                company=company,
                raw_gross_total_excluded=gross,
                in_foreign_currency=True,
                precision_digits=precision_digits,
            )
            details["raw_discount_amount_currency"] = float_round(
                base_line["currency_id"].round(gross) - details["raw_total_excluded_currency"],
                precision_digits=precision_digits,
            )
        return res
