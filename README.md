# VAT per Document on Rounded Line Amounts (account_tax_line_net)

Odoo 20, company setting "Tax Calculation Rounding Method" = "Round per Tax".

Odoo adds up the unrounded amounts of the lines and rounds the sum. A line of 0.25 x 80.50 = 20.125 prints as 20.13, so the
net amount of a document can be one cent lower than the sum of its printed lines. Such an e-invoice breaks EN 16931
(BR-CO-10: net amount = sum of the line net amounts), and customers who recalculate come to other totals.

With this module every line amount is rounded to the cent first, the lines are added up, and the VAT is calculated once per
document and tax on that sum. Nothing to configure. "Round per Line", taxes included in the price and non-percentage taxes are
left as Odoo calculates them. Existing documents keep their stored amounts until their lines are recalculated.

Tests: `odoo-bin -d <test database> -i account_tax_line_net --test-tags /account_tax_line_net --stop-after-init`

Licence: LGPL-3, see `LICENSE`.
