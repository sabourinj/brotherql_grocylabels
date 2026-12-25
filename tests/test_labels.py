"""
Tests for the webhook fields and the label layout.

Run from the repository root:
    python -m unittest discover -s tests
They use QR codes, so they also run where libdmtx can't be loaded (a stub stands in for pylibdmtx there).
"""
import json
import os
import sys
import types
import unittest
from urllib.parse import urlencode

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

try:
    import pylibdmtx.pylibdmtx  # noqa: F401
except Exception:
    def _noDatamatrix(*args, **kwargs):
        raise RuntimeError("libdmtx isn't available here")
    _pkg = types.ModuleType("pylibdmtx")
    _sub = types.ModuleType("pylibdmtx.pylibdmtx")
    _sub.encode = _noDatamatrix
    _pkg.pylibdmtx = _sub
    sys.modules["pylibdmtx"] = _pkg
    sys.modules["pylibdmtx.pylibdmtx"] = _sub

os.environ["OPTIONS_FILE"] = os.path.join(os.path.dirname(os.path.abspath(__file__)), "no-options.json")
os.environ["LABEL_SIZE"] = "62x29"
os.environ["BARCODE_FORMAT"] = "QRCode"
os.environ["DUE_DATE_PREFIX"] = "Due:"

from PIL import Image, ImageChops  # noqa: E402
import app  # noqa: E402
from app import imaging  # noqa: E402


def paramsFor(**kwargs):
    with app.app.test_request_context("/print", **kwargs):
        return app.get_params()


class GetParamsTests(unittest.TestCase):
    def test_without_the_new_fields(self):
        params = paramsFor(method = "POST", json = {"product": "Milk", "grocycode": "grcy:p:1"})
        self.assertEqual(params["codeText"], "")
        self.assertEqual(params["lines"], [])

    def test_json(self):
        params = paramsFor(method = "POST", json = {"product": "Book", "grocycode": "BK-0042", "code_text": " BK-0042 ",
                                                    "lines": ["Ursula K. Le Guin", "", "Shelf 3", 1984, None]})
        self.assertEqual(params["codeText"], "BK-0042")
        self.assertEqual(params["lines"], ["Ursula K. Le Guin", "Shelf 3", "1984"])

    def test_json_single_string(self):
        params = paramsFor(method = "POST", json = {"product": "Book", "lines": "Le Guin\nShelf 3"})
        self.assertEqual(params["lines"], ["Le Guin", "Shelf 3"])

    def test_json_encoded_list_in_a_json_string(self):
        params = paramsFor(method = "POST", json = {"product": "Book", "lines": json.dumps(["a", "b"])})
        self.assertEqual(params["lines"], ["a", "b"])

    def test_form_repeated_keys(self):
        params = paramsFor(method = "POST", data = {"product": "Book", "code_text": "BK-0042", "lines": ["Le Guin", "Shelf 3"]})
        self.assertEqual(params["codeText"], "BK-0042")
        self.assertEqual(params["lines"], ["Le Guin", "Shelf 3"])

    def test_form_brackets(self):
        params = paramsFor(method = "POST", data = {"product": "Book", "lines[]": ["Le Guin", "Shelf 3"]})
        self.assertEqual(params["lines"], ["Le Guin", "Shelf 3"])

    def test_form_indexed_keys(self):
        # how basil-server (like grocy, after PHP's http_build_query) form-encodes a list, sent out of order here
        # and with lines[10] to check the order is numeric
        data = [("product", "Book"), ("lines[1]", "Shelf 3"), ("lines[10]", "Last"), ("lines[0]", "Le Guin"), ("lines[2]", "")]
        params = paramsFor(method = "POST", data = urlencode(data), content_type = "application/x-www-form-urlencoded")
        self.assertEqual(params["lines"], ["Le Guin", "Shelf 3", "Last"])

    def test_query_string_indexed_keys(self):
        params = paramsFor(method = "GET", query_string = [("product", "Book"), ("lines[0]", "a"), ("lines[1]", "b")])
        self.assertEqual(params["lines"], ["a", "b"])

    def test_form_json_string(self):
        params = paramsFor(method = "POST", data = {"product": "Book", "lines": json.dumps(["Le Guin", "Shelf 3"])})
        self.assertEqual(params["lines"], ["Le Guin", "Shelf 3"])

    def test_form_text_starting_with_a_bracket(self):
        params = paramsFor(method = "POST", data = {"product": "Book", "lines": "[signed] copy"})
        self.assertEqual(params["lines"], ["[signed] copy"])

    def test_query_string(self):
        params = paramsFor(method = "GET", query_string = [("product", "Book"), ("code_text", "BK-1"), ("lines", "a"), ("lines", "b")])
        self.assertEqual(params["codeText"], "BK-1")
        self.assertEqual(params["lines"], ["a", "b"])


BOOK = {"product": "The Left Hand of Darkness", "grocycode": "BK-0042", "due_date": "DD: 2027-01-15"}
LINES = ["Ursula K. Le Guin", "Shelf 3, living room", "Hardcover first edition with a long description that won't fit"]
MANY_LINES = ["Garage, pegboard left", "Lent to: neighbour", "Battery: 2x 5Ah", "Bought at the hardware store",
              "Serial 123456789", "Warranty to 2029", "One more", "And another"]


def render(labelSize, **fields):
    data = dict(BOOK)
    data.update(fields)
    with app.app.test_request_context("/image", method = "POST", json = data):
        params = app.get_params()
    previous = app.label_spec.dots_printable
    try:
        app.label_spec = types.SimpleNamespace(dots_printable = labelSize)
        return app.createLabel(params)
    finally:
        app.label_spec = types.SimpleNamespace(dots_printable = previous)


def same(a, b):
    return a.size == b.size and ImageChops.difference(a.convert("RGB"), b.convert("RGB")).getbbox() is None


def inkBox(image, box):
    """Bounding box of the black pixels in part of the image, or None."""
    return image.crop(box).convert("L").point(lambda p: 255 if p < 128 else 0).getbbox()


SIZES = {"62x29": (696, 271), "52x29": (578, 271), "62": (696, 0)}


class LayoutTests(unittest.TestCase):
    def setUp(self):
        self._spec = app.label_spec

    def tearDown(self):
        app.label_spec = self._spec

    def test_empty_fields_change_nothing(self):
        for (name, size) in SIZES.items():
            with self.subTest(name):
                self.assertTrue(same(render(size), render(size, code_text = "", lines = [])))

    def test_label_keeps_its_size(self):
        for name in ["62x29", "52x29"]:
            with self.subTest(name):
                self.assertEqual(render(SIZES[name], code_text = "BK-0042", lines = MANY_LINES).size, SIZES[name])

    def test_due_date_stays_at_the_bottom(self):
        # the date lines are drawn in the bottom right corner, whatever else is on the label
        for name in ["62x29", "52x29"]:
            with self.subTest(name):
                (width, height) = SIZES[name]
                plain = render(SIZES[name])
                # from the top of the due date line down, in the right half
                dueTop = height - 40 + inkBox(plain, (width // 2, height - 40, width, height))[1]
                corner = (width // 2, dueTop, width, height)
                for lines in [LINES, MANY_LINES]:
                    full = render(SIZES[name], code_text = "BK-0042", lines = lines)
                    self.assertTrue(same(plain.crop(corner), full.crop(corner)))

    def test_lines_are_printed_between_the_name_and_the_dates(self):
        (width, height) = SIZES["62x29"]
        plain = render(SIZES["62x29"])
        full = render(SIZES["62x29"], lines = LINES)
        diff = ImageChops.difference(plain.convert("RGB"), full.convert("RGB")).getbbox()
        self.assertIsNotNone(diff)
        # nothing changed in the barcode column or the date lines
        self.assertGreaterEqual(diff[0], 160)
        self.assertLess(diff[3], height - 35)

    def test_code_text_is_printed_under_the_barcode(self):
        (width, height) = SIZES["62x29"]
        full = render(SIZES["62x29"], code_text = "BK-0042")
        plain = render(SIZES["62x29"])
        diff = ImageChops.difference(plain.convert("RGB"), full.convert("RGB")).getbbox()
        # only the barcode column changes, the name and dates stay put
        self.assertLess(diff[2], 230)
        # text below the code: ink in the bottom rows of the barcode column
        self.assertIsNotNone(inkBox(full, (0, height - 40, 200, height)))

    def test_endless_label_grows_for_lines(self):
        plain = render(SIZES["62"])
        full = render(SIZES["62"], code_text = "BK-0042", lines = MANY_LINES)
        self.assertEqual(full.size[0], plain.size[0])
        self.assertGreater(full.size[1], plain.size[1])

    def test_long_code_text_fits(self):
        image = render(SIZES["52x29"], code_text = "PANTRY-JAR-0001234567890")
        self.assertEqual(image.size, SIZES["52x29"])


class FitTextTests(unittest.TestCase):
    def test_short_text_is_unchanged(self):
        self.assertEqual(imaging.fitText("Shelf 3", app.infoFont, 500), "Shelf 3")

    def test_long_text_is_cut_with_an_ellipsis(self):
        text = imaging.fitText("Hardcover first edition with a long description", app.infoFont, 200)
        self.assertTrue(text.endswith(imaging.ELLIPSIS))
        self.assertLessEqual(app.infoFont.getlength(text), 200)

    def test_fit_info_lines_shrinks_then_drops(self):
        draw = imaging.ImageDraw.Draw(Image.new("RGB", (600, 271)))
        bottom = lambda nameText: draw.multiline_textbbox((0, 0), nameText, font = app.nameFont, spacing = 4)[3]
        (_, _, (font, _, shown)) = imaging.fitInfoLines("Name", app.nameFont, 500, 4, bottom, MANY_LINES, app.infoFont, 200, 4)
        self.assertEqual(font.size, imaging.MIN_FONT_SIZE)
        self.assertLess(len(shown), len(MANY_LINES))
        self.assertTrue(shown[-1].endswith(imaging.ELLIPSIS))


if __name__ == "__main__":
    unittest.main()


class WeightTests(unittest.TestCase):
    """A stock entry of a product counted by weight (Grocy's or Basil's stock label webhook) prints its weight."""

    def test_weight_lines(self):
        cases = [
            (19.2, ["Ounce", "Ounces"], "19.2 oz (1.2 lb)"),
            ("8", ["Ounce", ""], "8 oz"),
            (1.2, ["Pound", "Pounds"], "1.2 lb"),
            (0.5, ["lb", ""], "0.5 lb (8 oz)"),
            (1500, ["Gram", "Grams"], "1500 g (1.5 kg)"),
            (0.25, ["Kilogram", ""], "0.25 kg (250 g)"),
            (2, ["", "OZ"], "2 oz"),
        ]
        for (amount, names, expected) in cases:
            with self.subTest(expected):
                self.assertEqual(app.grocy.weightLine(amount, names), expected)

    def test_not_a_weight(self):
        for (amount, names) in [(1, ["Item", "Items"]), (2, ["Quart", ""]), (None, ["Ounce", ""]), ("", ["Ounce", ""]),
                                (0, ["Ounce", ""]), ("abc", ["Pound", ""]), (3, [])]:
            with self.subTest(str(amount) + str(names)):
                self.assertEqual(app.grocy.weightLine(amount, names), "")

    def test_unit_from_json(self):
        params = paramsFor(method = "POST", json = {"product": "Beef Tenderloin", "grocycode": "grcy:p:5:abc",
            "stock_entry": {"amount": 19.2}, "details": {"quantity_unit_stock": {"name": "Ounce", "name_plural": "Ounces"}}})
        self.assertEqual(params["stockUnit"], ["Ounce", "Ounces"])
        self.assertEqual(app.grocy.weightLine(params["stockEntry"]["amount"], params["stockUnit"]), "19.2 oz (1.2 lb)")

    def test_unit_from_form(self):
        params = paramsFor(method = "POST", data = {"product": "Beef Tenderloin", "grocycode": "grcy:p:5:abc",
            "stock_entry[amount]": "19.2", "details[quantity_unit_stock][name]": "Ounce"})
        self.assertEqual(params["stockUnit"], ["Ounce", ""])
        self.assertEqual(params["stockEntry"]["amount"], "19.2")

    def test_no_details(self):
        self.assertEqual(paramsFor(method = "POST", json = {"product": "Milk"})["stockUnit"], ["", ""])

    def test_the_weight_is_printed(self):
        with app.app.test_request_context("/print", method = "POST", json = {"product": "Beef Tenderloin",
                "grocycode": "grcy:p:5:abc", "due_date": "DD: 2027-03-01", "stock_entry": {"amount": 19.2},
                "details": {"quantity_unit_stock": {"name": "Ounce"}}}):
            params = app.get_params()
        weighed = app.createLabel(params)
        params["stockUnit"] = ["Item", ""]
        counted = app.createLabel(params)
        self.assertFalse(same(weighed, counted))
        app.PRINT_WEIGHT = False
        try:
            params["stockUnit"] = ["Ounce", ""]
            self.assertTrue(same(app.createLabel(params), counted))
        finally:
            app.PRINT_WEIGHT = True
