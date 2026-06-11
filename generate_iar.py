from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.pdfgen import canvas
from io import BytesIO

W, H = 595.28, 841.89
def rl(top): return H - top

BLACK     = colors.black
BLUE_DARK = colors.Color(0, 0, 0.502)
RED       = colors.Color(1, 0, 0)
F_REG  = "Helvetica"
F_BOLD = "Helvetica-Bold"
F_ITAL = "Helvetica-Oblique"

X0=35.0; X1=559.0
X_STOCK=108.43; X_UNIT=380.13; X_QTY=451.95; X_MID=296.3

CX_DESC=(X_STOCK+X_UNIT)/2
CX_UNIT=(X_UNIT+X_QTY)/2
CX_QTY=(X_QTY+X1)/2
CX_LEFT=(X0+X_MID)/2
CX_RIGHT=(X_MID+X1)/2

# Page 1 fixed Y positions
Y_BOX_TOP   = 45.0
Y_HDR_SEP   = 108.0
INFO_ROW_H  = 19.0
N_INFO_ROWS = 5
Y_INFO_BOT  = Y_HDR_SEP + N_INFO_ROWS * INFO_ROW_H   # 253.0
Y_TBL_HDR_B = Y_INFO_BOT + 26.0                       # 279.0
DESC_H      = 52.0
Y_DESC_BOT  = Y_TBL_HDR_B + DESC_H                    # 331.0

# Continuation page positions
Y_CONT_TOP      = 50.0   # top border
Y_CONT_LABEL_Y  = 63.0   # baseline for "Continuation" text
Y_CONT_HDR_TOP  = 50.0   # top of column header row
Y_CONT_HDR_BOT  = 75.0   # bottom of column header row (26pt tall, same as page 1)
Y_CONT_ITEMS_START = Y_CONT_HDR_BOT  # items start right after header

ITEM_ROW_H   = 17.0
IA_SECTION_H = 175.0   # height of inspect/accept/sig block
IA_HDR_H     = 22.0    # height of INSPECTION | ACCEPTANCE header strip
BOTTOM_H     = IA_HDR_H + IA_SECTION_H   # total bottom block height
PAGE_MARGIN_BOT = 10.0

THICK=2.0; THIN=1.0
PAD=4

def hline(c, top, x0=X0, x1=X1, lw=THICK):
    c.setLineWidth(lw); c.line(x0, rl(top), x1, rl(top))

def vline(c, x, top0, top1, lw=THICK):
    c.setLineWidth(lw); c.line(x, rl(top0), x, rl(top1))

def vcenter(top, bot):
    return (top + bot) / 2


def draw_page1_frame(c, n_rows, Y_ITEMS_BOT):
    """Outer box, header/info borders, column dividers, item row lines. No bottom section."""
    Y_BOX_BOT_TEMP = Y_ITEMS_BOT  # box closes at items bottom on non-last pages
    hline(c, Y_BOX_TOP)
    vline(c, X0, Y_BOX_TOP, Y_ITEMS_BOT)
    vline(c, X1, Y_BOX_TOP, Y_ITEMS_BOT)

    hline(c, Y_HDR_SEP)
    vline(c, X_UNIT, Y_HDR_SEP, Y_INFO_BOT)
    hline(c, Y_INFO_BOT)
    hline(c, Y_TBL_HDR_B)
    hline(c, Y_DESC_BOT)

    vline(c, X_STOCK, Y_INFO_BOT, Y_ITEMS_BOT)
    vline(c, X_UNIT,  Y_INFO_BOT, Y_ITEMS_BOT)
    vline(c, X_QTY,   Y_INFO_BOT, Y_ITEMS_BOT)

    for i in range(1, n_rows):
        rt = Y_DESC_BOT + i * ITEM_ROW_H
        for x0, x1 in [(X0,X_STOCK),(X_STOCK,X_UNIT),(X_UNIT,X_QTY),(X_QTY,X1)]:
            hline(c, rt, x0, x1, THIN)

    hline(c, Y_ITEMS_BOT)


def draw_page1_with_bottom(c, n_rows, Y_ITEMS_BOT, Y_IA_HDR_BOT, Y_BOX_BOT):
    """Full page 1 frame including bottom section borders."""
    hline(c, Y_BOX_TOP); hline(c, Y_BOX_BOT)
    vline(c, X0, Y_BOX_TOP, Y_BOX_BOT)
    vline(c, X1, Y_BOX_TOP, Y_BOX_BOT)

    hline(c, Y_HDR_SEP)
    vline(c, X_UNIT, Y_HDR_SEP, Y_INFO_BOT)
    hline(c, Y_INFO_BOT)
    hline(c, Y_TBL_HDR_B)
    hline(c, Y_DESC_BOT)

    vline(c, X_STOCK, Y_INFO_BOT, Y_ITEMS_BOT)
    vline(c, X_UNIT,  Y_INFO_BOT, Y_ITEMS_BOT)
    vline(c, X_QTY,   Y_INFO_BOT, Y_ITEMS_BOT)

    for i in range(1, n_rows):
        rt = Y_DESC_BOT + i * ITEM_ROW_H
        for x0, x1 in [(X0,X_STOCK),(X_STOCK,X_UNIT),(X_UNIT,X_QTY),(X_QTY,X1)]:
            hline(c, rt, x0, x1, THIN)

    hline(c, Y_ITEMS_BOT)
    hline(c, Y_IA_HDR_BOT)

    c.setLineWidth(0.8)
    c.rect(84.0,  rl(Y_IA_HDR_BOT + 52), 14, 14)
    c.rect(319.3, rl(Y_IA_HDR_BOT + 52), 14, 14)
    c.rect(319.3, rl(Y_IA_HDR_BOT + 86), 14, 14)

    vline(c, X_MID, Y_ITEMS_BOT, Y_BOX_BOT, THICK)


def draw_cont_frame(c, n_rows, Y_ITEMS_BOT):
    """Continuation page frame — no bottom section."""
    hline(c, Y_CONT_TOP)
    vline(c, X0, Y_CONT_TOP, Y_ITEMS_BOT)
    vline(c, X1, Y_CONT_TOP, Y_ITEMS_BOT)

    hline(c, Y_CONT_TOP)
    hline(c, Y_CONT_HDR_BOT)

    vline(c, X_STOCK, Y_CONT_TOP, Y_ITEMS_BOT)
    vline(c, X_UNIT,  Y_CONT_TOP, Y_ITEMS_BOT)
    vline(c, X_QTY,   Y_CONT_TOP, Y_ITEMS_BOT)

    for i in range(1, n_rows):
        rt = Y_CONT_ITEMS_START + i * ITEM_ROW_H
        for x0, x1 in [(X0,X_STOCK),(X_STOCK,X_UNIT),(X_UNIT,X_QTY),(X_QTY,X1)]:
            hline(c, rt, x0, x1, THIN)

    hline(c, Y_ITEMS_BOT)


def draw_cont_with_bottom(c, n_rows, Y_ITEMS_BOT, Y_IA_HDR_BOT, Y_BOX_BOT):
    """Continuation page frame with bottom section."""
    hline(c, Y_CONT_TOP); hline(c, Y_BOX_BOT)
    vline(c, X0, Y_CONT_TOP, Y_BOX_BOT)
    vline(c, X1, Y_CONT_TOP, Y_BOX_BOT)

    hline(c, Y_CONT_TOP)
    hline(c, Y_CONT_HDR_BOT)

    vline(c, X_STOCK, Y_CONT_TOP, Y_ITEMS_BOT)
    vline(c, X_UNIT,  Y_CONT_TOP, Y_ITEMS_BOT)
    vline(c, X_QTY,   Y_CONT_TOP, Y_ITEMS_BOT)

    for i in range(1, n_rows):
        rt = Y_CONT_ITEMS_START + i * ITEM_ROW_H
        for x0, x1 in [(X0,X_STOCK),(X_STOCK,X_UNIT),(X_UNIT,X_QTY),(X_QTY,X1)]:
            hline(c, rt, x0, x1, THIN)

    hline(c, Y_ITEMS_BOT)
    hline(c, Y_IA_HDR_BOT)

    c.setLineWidth(0.8)
    c.rect(84.0,  rl(Y_IA_HDR_BOT + 52), 14, 14)
    c.rect(319.3, rl(Y_IA_HDR_BOT + 52), 14, 14)
    c.rect(319.3, rl(Y_IA_HDR_BOT + 86), 14, 14)

    vline(c, X_MID, Y_ITEMS_BOT, Y_BOX_BOT, THICK)


def draw_header_info(c, data):
    cx = W / 2
    c.setFillColor(BLACK)
    c.setFont(F_BOLD, 16); c.drawCentredString(cx, rl(Y_BOX_TOP + 18), "INSPECTION AND ACCEPTANCE REPORT")
    c.setFont(F_BOLD, 13); c.drawCentredString(cx, rl(Y_BOX_TOP + 34), "NATIONAL FOOD AUTHORITY")
    c.setFont(F_BOLD, 12); c.drawCentredString(cx, rl(Y_BOX_TOP + 49), "Negros Oriental Branch")

    def row_y(row):
        return Y_HDR_SEP + row * INFO_ROW_H + INFO_ROW_H * 0.75

    left_rows = [
        ("Supplier",               105, data.get("supplier","").upper(), 115),
        ("PO NO.",                 105, data.get("po_no",""),            115),
        ("Date",                   105, data.get("po_date",""),          115),
        ("Requisition Office/Dept:", None, data.get("req_office",""),   160),
        ("Responsibility Center Code:", None, data.get("resp_code",""), 210),
    ]
    for row, (label, colon_x, value, val_x) in enumerate(left_rows):
        y = row_y(row)
        c.setFont(F_REG, 10); c.setFillColor(BLACK)
        c.drawString(X0 + PAD, rl(y), label)
        if colon_x:
            c.drawString(colon_x, rl(y), ":")
        c.setFont(F_BOLD, 11); c.setFillColor(BLACK)
        c.drawString(val_x, rl(y), value)

    LABEL_X = X_UNIT + PAD
    COLON_X = X_UNIT + 72
    VAL_X   = X_UNIT + 80
    right_rows = [
        ("IAR No.",     data.get("iar_no",""),      BLUE_DARK),
        ("Date",        data.get("iar_date",""),     BLACK),
        ("Invoice No.", data.get("invoice_no",""),   RED),
        ("Date",        data.get("invoice_date",""), BLACK),
    ]
    for row, (label, value, color) in enumerate(right_rows):
        y = row_y(row)
        c.setFont(F_REG, 10); c.setFillColor(BLACK)
        c.drawString(LABEL_X, rl(y), label)
        c.drawString(COLON_X, rl(y), ":")
        c.setFont(F_BOLD, 11); c.setFillColor(color)
        c.drawString(VAL_X, rl(y), value)


def draw_table_header(c, y_top, y_bot):
    mid = vcenter(y_top, y_bot)
    c.setFillColor(BLACK)
    c.setFont(F_BOLD, 8.5)
    c.drawString(X0 + PAD, rl(mid - 2), "Stock No. /Item")
    c.drawString(X0 + PAD + 21, rl(mid + 8), "Code")
    c.setFont(F_BOLD, 10)
    c.drawCentredString(CX_DESC, rl(mid + 3), "DESCRIPTION")
    c.drawCentredString(CX_UNIT, rl(mid + 3), "Unit")
    c.drawCentredString(CX_QTY,  rl(mid + 3), "Quantity")


def draw_description_band(c, data):
    description = data.get("description", "")
    ref_note    = data.get("ref_note", "")
    c.setFillColor(BLUE_DARK)
    if description and ref_note:
        GAP = 14
        start_y = Y_TBL_HDR_B + DESC_H / 1.7 - GAP / 2
        c.setFont(F_ITAL, 11)
        c.drawCentredString(CX_DESC, rl(start_y), description)
        c.setFont(F_ITAL, 10.5)
        c.drawCentredString(CX_DESC, rl(start_y + GAP), f"{ref_note}")
    elif description:
        c.setFont(F_ITAL, 11)
        c.drawCentredString(CX_DESC, rl(Y_TBL_HDR_B + DESC_H / 2), description)
    elif ref_note:
        c.setFont(F_ITAL, 10.5)
        c.drawCentredString(CX_DESC, rl(Y_TBL_HDR_B + DESC_H / 2), f"{ref_note}")


def draw_items(c, items, y_start):
    c.setFont(F_REG, 10); c.setFillColor(BLACK)
    for i, item in enumerate(items):
        rt = y_start + i * ITEM_ROW_H
        ty = rt + ITEM_ROW_H * 0.62 + 2
        c.drawString(X_STOCK + PAD, rl(ty), str(item.get("name", "")))
        c.drawCentredString(CX_UNIT, rl(ty), str(item.get("unit", "")))
        c.drawCentredString(CX_QTY,  rl(ty), str(item.get("quantity", "")))


def draw_bottom_section(c, data, Y_IA_HDR_BOT):
    # INSPECTION | ACCEPTANCE header
    mid_ia = Y_IA_HDR_BOT - IA_HDR_H / 4
    c.setFont(F_BOLD, 13); c.setFillColor(BLACK)
    c.drawCentredString(CX_LEFT,  rl(mid_ia), "INSPECTION")
    c.drawCentredString(CX_RIGHT, rl(mid_ia), "ACCEPTANCE")

    date_y = Y_IA_HDR_BOT + 16
    c.setFont(F_BOLD, 10.5); c.setFillColor(BLACK)
    di = data.get("date_inspected", "")
    c.drawString(X0 + PAD,   rl(date_y), "Date Inspected:")
    c.drawString(X0 + 92,    rl(date_y), di if di else "_________________")
    dr = data.get("date_received", "")
    c.drawString(X_MID + PAD, rl(date_y), "Date Received:")
    c.drawString(X_MID + 87,  rl(date_y), dr if dr else "_________________")

    cb_y = Y_IA_HDR_BOT + 38
    c.setFont(F_REG, 10); c.setFillColor(BLACK)
    c.drawString(84 + 18, rl(cb_y + 10), "Inspected, verified and found in order")
    c.drawString(84 + 18, rl(cb_y + 26), "as to quantity and specifications")
    c.drawString(319.3 + 18, rl(cb_y + 10), "Complete")
    c.drawString(319.3 + 18, rl(cb_y + 44), "Partial (pls. specify quantity)")
    if data.get("acceptance_type") == "partial" and data.get("partial_qty"):
        c.drawCentredString(319.3 + 7, rl(cb_y + 45), data.get("partial_qty", ""))

    sig_y = Y_IA_HDR_BOT + 140
    c.setFont(F_BOLD, 11); c.setFillColor(BLACK)
    c.drawCentredString(CX_LEFT,  rl(sig_y),      data.get("inspector_name","").upper())
    c.drawCentredString(CX_RIGHT, rl(sig_y),      data.get("custodian_name","").upper())
    c.setFont(F_REG, 9.5)
    c.drawCentredString(CX_LEFT,  rl(sig_y + 13), data.get("inspector_title",""))
    c.drawCentredString(CX_RIGHT, rl(sig_y + 13), data.get("custodian_title",""))


def build_iar_pdf(data: dict) -> bytes:
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=(W, H))

    items = data.get("items", [])

    # Max items for last page (must reserve space for bottom section)
    # Max items for non-last pages (fill to page bottom, no bottom section)
    max_p1_last   = 20   # page 1 with bottom section
    max_p1_mid    = 30   # page 1 without bottom section
    max_cont_last = max(1, int((H - Y_CONT_ITEMS_START  - BOTTOM_H - PAGE_MARGIN_BOT) // ITEM_ROW_H))
    max_cont_mid  = max_cont_last

    pages = []
    if len(items) <= max_p1_last:
        # ≤20: one page with bottom section
        pages.append(items)
    elif len(items) <= max_p1_mid:
        # 21–30: page 1 has all items, page 2 is bottom section only (no items)
        pages.append(items)
        pages.append([])
    else:
        # 31+: page 1 gets max_p1_mid items, rest on continuation pages
        pages.append(items[:max_p1_mid])
        rest = items[max_p1_mid:]
        while rest:
            if len(rest) <= max_cont_last:
                pages.append(rest); rest = []
            else:
                pages.append(rest[:max_cont_mid]); rest = rest[max_cont_mid:]

    total_pages = len(pages)

    for page_num, page_items in enumerate(pages):
        is_first = (page_num == 0)
        is_last  = (page_num == total_pages - 1)
        is_bottom_only = (not is_first and len(page_items) == 0)

        n_rows = max(8, len(page_items)) if is_first else len(page_items)
        y_items_start = Y_DESC_BOT if is_first else Y_CONT_ITEMS_START

        # For bottom-only page, Y_ITEMS_BOT sits right at top of page
        if is_bottom_only:
            Y_ITEMS_BOT  = Y_CONT_TOP
        else:
            Y_ITEMS_BOT  = y_items_start + n_rows * ITEM_ROW_H
        Y_IA_HDR_BOT = Y_ITEMS_BOT + IA_HDR_H
        Y_BOX_BOT    = Y_IA_HDR_BOT + IA_SECTION_H

        # Draw frame
        if is_first:
            if is_last:
                draw_page1_with_bottom(c, n_rows, Y_ITEMS_BOT, Y_IA_HDR_BOT, Y_BOX_BOT)
            else:
                draw_page1_frame(c, n_rows, Y_ITEMS_BOT)
        elif is_bottom_only:
            # Just the outer box + bottom section borders, no table header
            hline(c, Y_CONT_TOP); hline(c, Y_BOX_BOT)
            vline(c, X0, Y_CONT_TOP, Y_BOX_BOT)
            vline(c, X1, Y_CONT_TOP, Y_BOX_BOT)
            hline(c, Y_IA_HDR_BOT)
            c.setLineWidth(0.8)
            c.rect(84.0,  rl(Y_IA_HDR_BOT + 52), 14, 14)
            c.rect(319.3, rl(Y_IA_HDR_BOT + 52), 14, 14)
            c.rect(319.3, rl(Y_IA_HDR_BOT + 86), 14, 14)
            vline(c, X_MID, Y_CONT_TOP, Y_BOX_BOT, THICK)
            c.setFont(F_REG, 9); c.setFillColor(colors.Color(0.5, 0.5, 0.5))
            c.drawRightString(W/1.2, rl(Y_CONT_TOP - 10),
                f"Continuation - Page {page_num + 1} of {total_pages}")
            c.setFillColor(BLACK)
        else:
            if is_last:
                draw_cont_with_bottom(c, n_rows, Y_ITEMS_BOT, Y_IA_HDR_BOT, Y_BOX_BOT)
            else:
                draw_cont_frame(c, n_rows, Y_ITEMS_BOT)

        # Draw content
        if is_first:
            draw_header_info(c, data)
            draw_table_header(c, Y_INFO_BOT, Y_TBL_HDR_B)
            draw_description_band(c, data)
        elif not is_bottom_only:
            c.setFont(F_REG, 9); c.setFillColor(colors.Color(0.5, 0.5, 0.5))
            c.drawRightString(W/1.2, rl(Y_CONT_TOP - 10),
                f"Continuation - Page {page_num + 1} of {total_pages}")
            c.setFillColor(BLACK)
            draw_table_header(c, Y_CONT_HDR_TOP, Y_CONT_HDR_BOT)

        if not is_bottom_only:
            draw_items(c, page_items, y_items_start)

        if is_last:
            draw_bottom_section(c, data, Y_IA_HDR_BOT)

        c.showPage()

    c.save()
    return buf.getvalue()


if __name__ == "__main__":
    sample = {...}
    open("IAR_test.pdf","wb").write(build_iar_pdf(sample))
    print("Saved")