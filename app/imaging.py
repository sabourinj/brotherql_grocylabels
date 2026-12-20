from pylibdmtx.pylibdmtx import encode
import qrcode
from PIL import Image, ImageColor, ImageFont, ImageDraw

def createDatamatrix(text: str):
    encoded = encode(text.encode('utf8'), "Ascii", "ShapeAuto")
    barcode = Image.frombytes('RGB', (encoded.width, encoded.height), encoded.pixels)
    return barcode

def createQRCode(text: str):
    return qrcode.make(text, box_size = 1)

def createBarcode(text: str, type: str):
    match type:
        case "QRCode":
            return createQRCode(text)
        case "DataMatrix":
            return createDatamatrix(text)
        case _:
            return createDatamatrix(text)

def createLabelImage(labelSize : tuple, endlessMargin : int, text : str, textFont : ImageFont, textFontSize : int, textMaxLines : int, barcode : Image, dates : list, dateFont : ImageFont, rightMargin : int = 0, boldDates : bool = False,
                     codeText : str = "", infoLines : list = None, infoFont : ImageFont = None):
    """
    Barcode on the left, the name top right, dates stacked in the bottom right corner.
    Optional: codeText is printed under the barcode (an item's own code, e.g. BK-0042),
    infoLines are printed under the name in infoFont (smaller than the name), shrunk or cut to fit.
    """
    (width, height) = labelSize
    codeText = (codeText or "").strip()
    infoLines = [line for line in (infoLines or []) if line]
    if infoLines and infoFont is None:
        infoFont = dateFont
    # default line spacing used by multiline_text, doesn't seem to have an effect if changed though but we need to take into account
    lineSpacing = 4
    # margin to use for label
    marginTop = 0
    marginBottom = 0

    # date lines are stacked in the bottom right corner, the last one sits at the very bottom
    # each is a (prefix, date) pair or plain text, the date part can be drawn bold
    dates = [d if isinstance(d, tuple) else (d, "") for d in dates]
    dates = [(p or "", v or "") for (p, v) in dates if p or v]
    # there's no bold font included, outlining the text in the same colour thickens it instead
    boldWidth = max(1, round(dateFont.size / 30)) if boldDates else 0
    # distance between the baselines of stacked date lines
    dateLinePitch = dateFont.size + lineSpacing
    # height taken by the date lines above the bottom one
    datesExtraHeight = dateLinePitch * (len(dates) - 1) if dates else 0

    # for endless labels with a height of zero
    if height == 0:
        # height should be text size + spacing x max lines + margin x 2
        height = (textFontSize + lineSpacing) * textMaxLines + endlessMargin * 2
        # negate the empty space above the text
        (_, tTop, _, _) = textFont.getbbox("testing")
        marginTop = endlessMargin - tTop
        # regular bottom margin
        marginBottom = endlessMargin
        # make space for the dates
        if dates:
            (_, _, _, ddBottom) = dateLineBox(dates[-1], dateFont, boldWidth)
            height += ddBottom + datesExtraHeight
        # and the info lines, at their full size
        if infoLines:
            height += infoLinePitch(infoFont, lineSpacing) * len(infoLines) + lineSpacing * 3

    # the code text sits under the barcode, so the barcode gets less height
    codeFont = None
    codeTextHeight = 0
    if codeText:
        codeFont = dateFont
        # the code's own gap below the barcode plus the text, at the dates' size (it may shrink to fit the width later)
        (_, cTop, _, cBottom) = codeFont.getbbox(codeText, stroke_width = boldWidth)
        codeTextHeight = CODE_TEXT_GAP + cBottom - cTop
    barcodeMaxHeight = height - codeTextHeight
    # with the new fields, keep at least half the width for the name and lines (tall endless labels would
    # otherwise grow the barcode past the label's width), without them the barcode scales as it always has
    barcodeMaxWidth = width / 2 if (codeText or infoLines) else float("inf")

    # increase the size of the barcode if space permits
    if (barcode.size[1] * 8) < barcodeMaxHeight and (barcode.size[0] * 8) <= barcodeMaxWidth:
        barcode = barcode.resize((barcode.size[0] * 8, barcode.size[1] * 8), Image.Resampling.NEAREST)
    if (barcode.size[1] * 6) < barcodeMaxHeight and (barcode.size[0] * 6) <= barcodeMaxWidth:
        barcode = barcode.resize((barcode.size[0] * 6, barcode.size[1] * 6), Image.Resampling.NEAREST)
    if (barcode.size[1] * 4) < barcodeMaxHeight and (barcode.size[0] * 4) <= barcodeMaxWidth:
        barcode = barcode.resize((barcode.size[0] * 4, barcode.size[1] * 4), Image.Resampling.NEAREST)
    if (barcode.size[1] * 2) < barcodeMaxHeight and (barcode.size[0] * 2) <= barcodeMaxWidth:
        barcode = barcode.resize((barcode.size[0] * 2, barcode.size[1] * 2), Image.Resampling.NEAREST)

    label = Image.new("RGB", (width, height), ImageColor.getrgb("#FFF"))
    draw = ImageDraw.Draw(label)
    black = ImageColor.getrgb("#000")
    if not codeText:
        # vertically align barcode (ignoring margin)
        barcode_padding = [0, (int)((label.size[1] / 2) - (barcode.size[1] / 2))]
        label.paste(barcode, barcode_padding)
    else:
        drawBarcodeWithCode(label, draw, barcode, codeText, codeFont, boldWidth, black)

    # work out where each date line goes, bottom line first, so the name can avoid them
    datePositions = []
    datesTop = label.size[1]
    if dates:
        (_, _, _, ddBottom) = dateLineBox(dates[-1], dateFont, boldWidth)
        bottomLineY = label.size[1] - ddBottom - marginBottom
        for i, line in enumerate(reversed(dates)):
            (_, ddTop, ddRight, _) = dateLineBox(line, dateFont, boldWidth)
            y = bottomLineY - i * dateLinePitch
            datePositions.append((line, [label.size[0] - rightMargin - ddRight, y]))
            datesTop = min(datesTop, y + ddTop)

    # keep text clear of the right edge, printers don't line up exactly with die-cut labels
    nameMaxWidth = width - barcode.size[0] - rightMargin
    def nameBottomFor(nameText):
        return draw.multiline_textbbox((0, marginTop), nameText, font = textFont, spacing = lineSpacing)[3]

    # use fewer name lines if the full amount would run into the dates
    nameLines = textMaxLines
    while True:
        (nameText, nameTextWidth) = wrapText(text, textFont, nameMaxWidth, nameLines)
        if not dates or nameLines <= 1:
            break
        if nameBottomFor(nameText) + lineSpacing <= datesTop:
            break
        nameLines -= 1

    # info lines go between the name and the dates
    infoLayout = None
    if infoLines:
        (nameText, nameTextWidth, infoLayout) = fitInfoLines(
            text, textFont, nameMaxWidth, nameLines, nameBottomFor, infoLines, infoFont,
            datesTop - lineSpacing if dates else label.size[1] - max(marginBottom, lineSpacing), lineSpacing)
    nameLeftMargin = (nameMaxWidth - nameTextWidth) / 2

    draw.multiline_text(
        [barcode.size[0] + nameLeftMargin, marginTop],
        nameText,
        fill = ImageColor.getrgb("#000"),
        font = textFont,
        align = "center",
        spacing = lineSpacing
    )

    if infoLayout:
        (font, top, shown) = infoLayout
        pitch = infoLinePitch(font, lineSpacing)
        (_, fontTop, _, _) = font.getbbox("Ag")
        for (i, line) in enumerate(shown):
            lineWidth = font.getlength(line)
            # centred under the name, the same way the name is centred
            x = barcode.size[0] + (nameMaxWidth - lineWidth) / 2
            draw.text([x, top - fontTop + i * pitch], line, fill = black, font = font)

    for ((prefix, value), (x, y)) in datePositions:
        prefixText = datePrefixText(prefix, value)
        if prefixText:
            draw.text([x, y], prefixText, fill = black, font = dateFont)
        if value:
            draw.text([x + dateFont.getlength(prefixText), y], value, fill = black, font = dateFont, stroke_width = boldWidth, stroke_fill = black)

    return label

def datePrefixText(prefix : str, value : str):
    return prefix + " " if prefix and value else prefix

def dateLineBox(line : tuple, font : ImageFont, boldWidth : int):
    """Bounding box of a (prefix, date) line drawn from the origin, the date part can be outlined to make it bold."""
    (prefix, value) = line
    prefixText = datePrefixText(prefix, value)
    boxes = []
    if prefixText:
        boxes.append(font.getbbox(prefixText))
    if value:
        offset = font.getlength(prefixText)
        (left, top, right, bottom) = font.getbbox(value, stroke_width = boldWidth)
        boxes.append((left + offset, top, right + offset, bottom))
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))

def wrapText(text : str, font : ImageFont, maxWidth : int, maxLines : int):
    parts = text.split(" ")
    parts.reverse()
    lines = []
    longestLine = 0

    # break words that are too long for a single line
    trimmedParts = []
    for part in parts:
        if font.getlength(part) >= maxWidth:
            # just chop in half, nothing fancy
            midpoint = int(len(part) / 2);
            trimmedParts.append(part[midpoint:])
            trimmedParts.append(part[0:midpoint] + '-')
        else:
            trimmedParts.append(part)

    parts = trimmedParts
    
    # create lines from input
    while len(parts) > 0:
        nextLine = []
        
        # create this line adding words while the next word fits
        while len(parts) > 0:
            nextPart = parts.pop()

            if font.getlength(' '.join(nextLine) + ' ' + nextPart) < maxWidth:
                nextLine.append(nextPart)
            else:
                # didn't fit so put it back on the stack
                parts.append(nextPart)
                break
        
        # finished with the line
        if len(nextLine) > 0:
            lines.append(' '.join(nextLine))
            lineLength = font.getlength(' '.join(nextLine))
            if lineLength > longestLine:
                longestLine = lineLength
    
    if len(lines) > maxLines:
        lines = lines[0:maxLines]
        lines[-1] += '...'
        lineLength = font.getlength(lines[-1])
        if lineLength > longestLine:
            longestLine = lineLength

    return ('\n'.join(lines), longestLine)

# space between the barcode and the code text under it
CODE_TEXT_GAP = 6
# smallest size the code text and info lines are shrunk to before they're cut short
MIN_FONT_SIZE = 18
ELLIPSIS = "\u2026"

def fitText(text : str, font : ImageFont, maxWidth : float):
    """The text, cut short with an ellipsis if it's wider than maxWidth."""
    if font.getlength(text) <= maxWidth:
        return text
    while text and font.getlength(text.rstrip() + ELLIPSIS) > maxWidth:
        text = text[:-1]
    return text.rstrip() + ELLIPSIS

def shrinkFont(text : str, font : ImageFont, maxWidth : float, strokeWidth : int = 0):
    """The font, made smaller (down to MIN_FONT_SIZE) until the text fits maxWidth."""
    size = font.size
    while size > MIN_FONT_SIZE and font.getbbox(text, stroke_width = strokeWidth)[2] > maxWidth:
        size -= 1
        font = font.font_variant(size = size)
    return font

def drawBarcodeWithCode(label : Image, draw : ImageDraw, barcode : Image, codeText : str, codeFont : ImageFont, boldWidth : int, colour):
    """Paste the barcode with codeText centred under it, the pair centred vertically on the label."""
    # the symbol without its quiet zone, the text goes right under it
    symbol = barcode.convert("L").point(lambda p: 255 if p < 128 else 0).getbbox() or (0, 0, barcode.size[0], barcode.size[1])
    (symbolLeft, symbolTop, symbolRight, symbolBottom) = symbol
    font = shrinkFont(codeText, codeFont, barcode.size[0], boldWidth)
    codeText = fitText(codeText, font, barcode.size[0] - 2 * boldWidth)
    (textLeft, textTop, textRight, textBottom) = font.getbbox(codeText, stroke_width = boldWidth)

    blockHeight = (symbolBottom - symbolTop) + CODE_TEXT_GAP + (textBottom - textTop)
    blockTop = max(0, int((label.size[1] - blockHeight) / 2))
    barcodeY = blockTop - symbolTop
    label.paste(barcode, [0, barcodeY])

    centre = (symbolLeft + symbolRight) / 2
    x = max(0, centre - (textRight + textLeft) / 2)
    y = barcodeY + symbolBottom + CODE_TEXT_GAP - textTop
    draw.text([x, y], codeText, fill = colour, font = font, stroke_width = boldWidth, stroke_fill = colour)

def infoLinePitch(font : ImageFont, lineSpacing : int):
    """Distance between the tops of stacked info lines."""
    return font.size + lineSpacing

def fitInfoLines(text : str, textFont : ImageFont, nameMaxWidth : int, nameLines : int, nameBottomFor,
                 infoLines : list, infoFont : ImageFont, bottom : int, lineSpacing : int):
    """
    Fit the info lines between the name and bottom (the top of the dates).
    Shrinks the info font first, then gives the name fewer lines (down to two), and if they still don't
    all fit shows as many as fit at the smallest size, the last one ending in an ellipsis.
    The name only gets fewer than two lines if not even one info line fits.
    Returns (nameText, nameTextWidth, (font, top, lines to draw)).
    """
    sizes = list(range(infoFont.size, MIN_FONT_SIZE - 1, -2)) or [infoFont.size]
    fonts = [infoFont] + [infoFont.font_variant(size = s) for s in sizes[1:]]

    def tryFit(lines, font):
        (nameText, nameTextWidth) = wrapText(text, textFont, nameMaxWidth, lines)
        top = nameBottomFor(nameText) + lineSpacing * 2 if text else nameBottomFor(nameText)
        (_, fontTop, _, fontBottom) = font.getbbox("Ag")
        available = bottom - top
        lineHeight = fontBottom - fontTop
        count = 0 if available < lineHeight else 1 + int((available - lineHeight) // infoLinePitch(font, lineSpacing))
        return (nameText, nameTextWidth, top, count)

    def layout(font, top, lines):
        return (font, top, [fitText(line, font, nameMaxWidth) for line in lines])

    # the name is what identifies the item: the info lines shrink first, and the name keeps two lines
    keepNameLines = min(nameLines, 2)
    for lines in range(nameLines, keepNameLines - 1, -1):
        for font in fonts:
            (nameText, nameTextWidth, top, count) = tryFit(lines, font)
            if count >= len(infoLines):
                return (nameText, nameTextWidth, layout(font, top, infoLines))

    # not all of them fit, show what does at the smallest size, the name only gives up more lines if none fit
    font = fonts[-1]
    for lines in range(keepNameLines, 0, -1):
        (nameText, nameTextWidth, top, count) = tryFit(lines, font)
        if count > 0 or lines == 1:
            break
    if count <= 0:
        return (nameText, nameTextWidth, None)
    shown = infoLines[:count]
    # mark that there's more
    shown[-1] = fitText(shown[-1] + " " + ELLIPSIS, font, nameMaxWidth)
    return (nameText, nameTextWidth, layout(font, top, shown))
