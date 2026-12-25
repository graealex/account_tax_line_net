from odoo import api, models
from odoo.tools import float_compare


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
        factor = rounded / raw
        for key in ("raw_total_excluded_currency", "raw_total_excluded", "raw_total_included_currency", "raw_total_included"):
            details[key] *= factor
        details["raw_total_excluded_currency"] = rounded
        for tax_data in details["taxes_data"]:
            for key in ("raw_tax_amount_currency", "raw_tax_amount", "raw_base_amount_currency", "raw_base_amount", "tax_amount", "base_amount"):
                if tax_data.get(key):
                    tax_data[key] *= factor
        return res
