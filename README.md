# VAT per Document on Rounded Line Amounts (account_tax_line_net)

Odoo 20, company setting "Tax Calculation Rounding Method" = "Round per Tax".

Odoo adds up the unrounded amounts of the lines and rounds the sum. A line of 0.25 x 80.50 = 20.125 prints as 20.13, so the
net amount of a document can be one cent lower than the sum of its printed lines. Such an e-invoice breaks EN 16931
(BR-CO-10: net amount = sum of the line net amounts), and customers who recalculate come to other totals.

With this module every line amount is rounded to the cent first, the lines are added up, and the VAT is calculated once per
document and tax on that sum. Nothing to configure. "Round per Line", taxes included in the price and non-percentage taxes are
left as Odoo calculates them. Existing documents keep their stored amounts until their lines are recalculated.

The data Odoo writes into invoices and orders (ZUGFeRD / Factur-X, XRechnung, Peppol BIS 3) takes the price of one unit
from the amount of the line. From the rounded amount it would come out beside the price entered: 20.13 / 0.25 = 80.52.
Since 20.0.1.1.0 the module lets Odoo work the price out from the unrounded amount of the line, so that it stays 80.50,
and gives a rounded line with a discount the discount that lies between its gross amount and its amount (1 x 10.25
less 10 % is 9.23: gross 10.25, discount 1.02).

Tests: `odoo-bin -d <test database> -i account_tax_line_net --test-tags /account_tax_line_net --stop-after-init`

Licence: LGPL-3, see `LICENSE`.
