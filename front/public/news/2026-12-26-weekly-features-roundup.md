# This week in Satisfecho: merged guest bills, signup welcome mail, and QR menu links

Shipping since the last weekly digest (CHANGELOG 2.3.145 through 2.3.154) tightened guest bills, welcomed new restaurants, and made the public menu start from a QR or pasted link.

## Merge identical items on guest bills

Settings, Printing can group the same product, price, and notes into one printed row with summed quantity. The option is on by default. Kitchen tickets and order totals stay unmerged, so the pass still sees each original line.

Invoice email and customer-portal invoice HTML now keep both customization and modifiers, matching printed receipts. Same-price items with different modifiers stay on separate rows. Identical notes still merge when the Printing option is on.

## Welcome mail for new restaurants

Verified restaurant owners get a once-only congratulations mail two days after signup. Platform operators can edit per-language templates, delay, and CC at `/platform/signup-congrats`. Demo tenant 1, unverified owners, and restaurants that joined before this feature are skipped.

Platform activation mail also gained a staff-login milestone: operators can get a once-per-restaurant email when staff have successfully logged in on 3 distinct Europe/Madrid days. Existing first-* milestone emails stay the same. The master activation switch remains off by default.

## Guest menu starts from the QR or pasted link

Printed table names on the public landing no longer open a table menu. Guests scan the table QR or paste the menu link. Landing **Try demo: Take Away** still opens the demo table, and now prefers an active demo Take Away table when an inactive duplicate exists.

On a narrow phone screen, the **For guests** paste field is full width and **Go** sits below as a compact button, so placeholders such as `Paste QR menu link` stay readable. Desktop keeps the field and **Go** on one row. Operator handbook screenshots and copy now show that guest form.

## Also shipped in the same window

- Restaurant signup validates the optional phone before creating the restaurant, and writes the tenant plus owner together, so a bad phone no longer leaves a restaurant with no owner mailbox
- Platform tenant detail notes that Business email is the optional restaurant profile; signup uses the owner mailbox
- Setup rejects turning off staff OTP or customer MFA when the second factor is already on; first-time enrollment still works
- First-touch signup attribution keeps a path-only landing value, with query strings and guest capability segments removed
- Platform All tenants **Client logins** stacks the login count above the muted last-login date

All of the above is drawn from real CHANGELOG entries - no filler, no customer names.
