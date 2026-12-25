import json
from urllib.parse import quote
from urllib.request import Request, urlopen

def text(value) -> str:
    """Webhook values can be strings, numbers or null (JSON), normalise to a string."""
    return "" if value is None else str(value).strip()

def stockEntryFromRequest(source) -> dict:
    """
    Grocy includes the stock entry in stock label webhooks: as a nested object when
    LABEL_PRINTER_HOOK_JSON is true, or as stock_entry[field] keys when sent as a form.
    """
    entry = source.get("stock_entry")
    if isinstance(entry, dict):
        return entry
    prefix = "stock_entry["
    return {key[len(prefix):-1]: value for (key, value) in source.items() if key.startswith(prefix) and key.endswith("]")}

def stockUnitFromRequest(source) -> list:
    """
    The names of the product's stock unit (name and plural), from the product details Grocy and Basil send with
    stock labels: details.quantity_unit_stock as JSON, or details[quantity_unit_stock][name] keys in a form.
    """
    details = source.get("details")
    unit = details.get("quantity_unit_stock") if isinstance(details, dict) else None
    if isinstance(unit, dict):
        return [text(unit.get("name")), text(unit.get("name_plural"))]
    prefix = "details[quantity_unit_stock]["
    return [text(source.get(prefix + "name]")), text(source.get(prefix + "name_plural]"))]

# Weight units by any of their names, as (abbreviation, grams in one)
WEIGHT_UNITS = {}
for (names, short, grams) in [
    (["ounce", "ounces", "oz"], "oz", 28.349523125),
    (["pound", "pounds", "lb", "lbs"], "lb", 453.59237),
    (["gram", "grams", "g"], "g", 1),
    (["kilogram", "kilograms", "kg"], "kg", 1000),
]:
    for name in names:
        WEIGHT_UNITS[name] = (short, grams)

def _number(value: float) -> str:
    return ("%.2f" % value).rstrip("0").rstrip(".")

def weightLine(amount, unitNames: list) -> str:
    """
    "19.2 oz (1.2 lb)" for a stock entry of a product counted by weight, with the next bigger unit alongside
    (ounces from 16 oz show pounds, grams from 1000 g show kilograms, and pounds and kilograms show ounces and
    grams below 1). "" when the unit isn't a weight or there's no amount.
    """
    unit = next((WEIGHT_UNITS[n.lower()] for n in unitNames if n and n.lower() in WEIGHT_UNITS), None)
    try:
        amount = float(text(amount))
    except ValueError:
        return ""
    if not unit or amount <= 0:
        return ""
    (short, grams) = unit
    line = _number(amount) + " " + short
    other = {"oz": ("lb", amount >= 16), "g": ("kg", amount >= 1000), "lb": ("oz", amount < 1), "kg": ("g", amount < 1)}[short]
    if other[1]:
        otherGrams = WEIGHT_UNITS[other[0]][1]
        line += " (" + _number(amount * grams / otherGrams) + " " + other[0] + ")"
    return line

def stockIdFromGrocycode(grocycode: str):
    """Stock entry grocycodes look like grcy:p:<product id>:<stock id>, returns (product id, stock id) or None."""
    parts = grocycode.split(":")
    if len(parts) == 4 and parts[0] == "grcy" and parts[1] == "p" and parts[2] and parts[3]:
        return (parts[2], parts[3])
    return None

def canLookup(stockEntry: dict, grocycode: str) -> bool:
    return bool(text(stockEntry.get("id")) or stockIdFromGrocycode(grocycode))

def _get(baseUrl: str, apiKey: str, apiPath: str, timeout: float):
    req = Request(baseUrl.rstrip("/") + "/api/" + apiPath, headers = {"GROCY-API-KEY": apiKey, "Accept": "application/json"})
    with urlopen(req, timeout = timeout) as response:
        return json.load(response)

def fetchStockEntry(baseUrl: str, apiKey: str, stockEntry: dict, grocycode: str, timeout: float = 5):
    """
    Read the stock entry fresh from the Grocy API.
    Uses the entry id from the webhook when there is one, which is exact even when Grocy has split an
    entry on opening (the original id is the opened part), otherwise the stock id from the grocycode.
    Returns None if there's nothing to look up.
    """
    entryId = text(stockEntry.get("id"))
    if entryId:
        return _get(baseUrl, apiKey, "stock/entry/" + quote(entryId), timeout)

    ids = stockIdFromGrocycode(grocycode)
    if ids:
        (productId, stockId) = ids
        entries = _get(baseUrl, apiKey, "stock/products/" + quote(productId) + "/entries", timeout)
        matches = [e for e in entries if text(e.get("stock_id")) == stockId]
        # a transfer can leave several entries with the same stock id, prefer an opened one
        matches.sort(key = lambda e: text(e.get("open")) == "1", reverse = True)
        return matches[0] if matches else None

    return None
