# 0.13.0

- A stock entry of a product counted by weight prints its weight under the name: a 19.2 oz Beef Tenderloin reads `19.2 oz (1.2 lb)`. Ounces, pounds, grams and kilograms are recognised by the stock unit's name, and the next unit up (or down, below 1) is shown alongside. It uses the stock entry's amount and the product details that Grocy and Basil Server already send. Turn it off with `print_weight`

# 0.12.0

- Two optional webhook fields: `code_text`, printed under the barcode (an item's own number, e.g. `BK-0042`), and
  `lines`, extra lines printed under the name in a smaller font, fitted to the label. Labels without them print as before
- Added tests (`python -m unittest discover -s tests`)

# 0.11.0

- Stock entries whose note is `Leftover` (as Basil's leftovers have) print `Leftover:` in place of `Purchased:` before the date. Change the word with `LEFTOVER_DATE_PREFIX`

# 0.10.0

- Dates are printed in bold, the prefixes before them stay regular. Turn it off with `BOLD_DATES=false` (add-on option `bold_dates`)

# 0.9.0

- Added `DATE_FORMAT` (add-on option `date_format`) to choose how dates are printed, e.g. `MM/DD/YYYY` or `Mon D, YYYY`

# 0.8.1

- Added `RIGHT_MARGIN` (default 24 dots, about 2mm) so the dates and name stay clear of the right edge of the label

# 0.8.0

- Added `DUE_DATE_PREFIX` to replace Grocy's `DD:` before the due date (add-on default `Due:`)
- If the due date text has no date in it, the stock entry's due date is used

# 0.7.0

- Purchased and opened dates are read from the `stock_entry` Grocy sends with stock label webhooks, so Grocy can call `/print` directly
- Requests can be sent as JSON (Grocy's `LABEL_PRINTER_HOOK_JSON`)
- Optional `GROCY_URL` / `GROCY_API_KEY` lookup so labels reprinted on opening get the opened date
- `battery`, `chore` and `recipe` names now work for GET requests too

# 0.6.0

- Added optional `purchased_date` and `opened_date` parameters, printed above the due date
- Added `PURCHASED_DATE_PREFIX` and `OPENED_DATE_PREFIX` settings
- Packaged as a Home Assistant add-on, settings can come from `/data/options.json`
- Docker image is now published to `ghcr.io/sabourinj/brotherql_grocylabels`
- Added `libusb` to the image for `usb://` printer paths
- Name text uses fewer lines on die-cut labels when it would otherwise overlap the dates
- Fixed `DUE_DATE_FONT` being read from `NAME_FONT`

# 0.5.0

- Updated python dependencies (Flask 3.1, Pillow 13, qrcode 8, gunicorn 26)
- Updated the docker base image to python 3.15-alpine, python 3.11 or newer is now required
- Updated GitHub workflow actions to current major versions

# 0.4.2

- add support for `62red` labels (and other red labels)

# 0.4.1

- publish main branch as latest docker image

# 0.4.0

- Added support for printing endless labels

# 0.3.0

- Added support for using QR codes instead of Datamatrix

# 0.2.0

- Scaling barcode by 2x or 4x space permitting
- Centered text