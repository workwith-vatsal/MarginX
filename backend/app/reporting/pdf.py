"""Three-page executive briefing, designed for A4 and local printing."""
from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase.pdfmetrics import stringWidth

NAVY, PURPLE, TEAL, INK, MUTED = "#19213B", "#6249D6", "#047D70", "#27324C", "#53627B"
TINT, PALE = "#EFECFF", "#F3F6FA"
W, H = A4
LEFT, RIGHT = 38, W - 38


def amount(value):
    return f"{value:,.2f}" if value is not None else "n/a"


def pct(value):
    return amount(value) + "%" if value is not None else "n/a"


def management_pdf(report):
    output = BytesIO()
    canvas = Canvas(output, pagesize=A4)
    canvas.setTitle("MarginX | Management review")
    canvas.setAuthor("MarginX")
    src, b, customers = report["source"], report["baseline"], report["customers"]

    def box(x, y, width, height, color, radius=0):
        canvas.setFillColor(color)
        canvas.roundRect(x, H-y-height, width, height, radius, stroke=0, fill=1)

    def text(x, y, value, size=10, color=INK, bold=False, width=515, right=False):
        font = "Helvetica-Bold" if bold else "Helvetica"
        label = str(value).replace("₹", "INR ").encode("cp1252", "replace").decode("cp1252")
        if stringWidth(label, font, size) > width:
            if right:
                size = max(6, size * width / stringWidth(label, font, size))
            if stringWidth(label, font, size) > width:
                while label and stringWidth(label+"...", font, size) > width:
                    label = label[:-1]
                label += "..."
        canvas.setFont(font, size)
        canvas.setFillColor(color)
        draw = canvas.drawRightString if right else canvas.drawString
        draw(x, H-y, label)

    def paragraph(y, message):
        for i, line in enumerate(simpleSplit(message, "Helvetica", 10, 514)[:3]):
            text(LEFT, y + i*14, line, color=MUTED)

    def page(n, title):
        box(0, 0, W, 5, PURPLE)
        text(LEFT, 35, "MarginX", 17, PURPLE, True)
        text(RIGHT, 34, f"{src['origin'].upper()} DATA   /   INR   /   {n:02d} OF 03",
             9, MUTED, True, right=True)
        text(LEFT, 79, title, 25, NAVY, True)
        text(LEFT, 101, f"{src['first_day']} to {src['last_day']}    |    {src['filters']}", 10, MUTED)
        box(LEFT, 795, RIGHT-LEFT, 1, "#D9DFEB")
        text(LEFT, 813, f"{src['dataset']}   /   {src['digest'][:12]}", 8, MUTED, width=260)
        text(RIGHT, 813, f"Snapshot cutoff {src['cutoff'][:10]}   /   Definitions 002", 8, MUTED, right=True)

    def section(y, label):
        text(LEFT, y, label, 13, NAVY, True)

    def cards(y, items):
        for i, (title, value) in enumerate(items):
            x = LEFT + i*176
            box(x, y, 167, 66, TINT if i == 0 else PALE, 7)
            text(x+11, y+21, title, 9, MUTED, True)
            text(x+11, y+48, value, 16, PURPLE if i == 0 else NAVY, True, 147)

    def table(y, headings, rows, ends, height=23):
        for index, row in enumerate([headings, *rows]):
            top = y+index*height
            box(LEFT, top, ends[-1]-LEFT, height, NAVY if not index else PALE if index%2 else "#FFFFFF")
            for j, label in enumerate(row):
                previous = LEFT if not j else ends[j-1]
                text(LEFT+8 if not j else ends[j]-8, top+height/2+3, label, 9,
                     "#FFFFFF" if not index else INK, not index or j == 0,
                     ends[j]-previous-15, j > 0)

    page(1, "Executive performance")
    cards(121, [("NET SALES", amount(b["net"])), ("CONTRIBUTION", amount(b["contribution"])),
                ("CONTRIBUTION MARGIN", pct(b["margin"]))])
    paragraph(211, f"{b['delivered']:,} of {b['orders']:,} orders reached customers. "
              f"{b['returned']:,} had returns and {b['failed_cod']:,} COD deliveries failed. "
              f"The review flags INR {amount(report['observed'])} in costs already included in contribution.")
    section(266, "From gross sales to contribution")
    bridge = [("Gross sales","gross"),("Less discounts","discounts"),("Less refunds","refunds"),
              ("Net sales","net"),("Less cost of goods","cogs"),("Gross profit","gross_profit"),
              ("Less shipping","freight"),("Less fulfilment","fulfilment"),("Less payment fees","fees"),
              ("Contribution profit","contribution")]
    table(280, ("Measure", "INR"), [(label, amount(b[key])) for label, key in bridge], [188, 306])
    text(319, 266, "Operating indicators", 13, NAVY, True)
    box(319, 280, RIGHT-319, 253, PALE, 6)
    for i, (title, value) in enumerate([
        ("Average order value", amount(b["aov"])), ("Return rate", pct(b["return_rate"])),
        ("COD failure rate", pct(b["cod_failure_rate"])), ("Repeat purchase rate", pct(customers["repeat_rate"])),
        ("Active buyers", f"{customers['buyers']:,}")]):
        y = 280 + i*51
        text(335, y+15, title, 10, MUTED)
        text(335, y+36, value, 15, NAVY, True, 213)
    section(569, "Monthly net sales")
    months = report["months"][-12:]
    peak = max(row["net"] for row in months) or 1
    step = 516 / len(months)
    for i, row in enumerate(months):
        x = LEFT + step*i
        bar = float(row["net"]/peak)*100
        box(x+4, 706-bar, step-8, bar, PURPLE if row["net"] == peak else "#BDB3F9", 2)
        text(x+4, 697-bar, f"{row['net']/100000:.1f}", 8, INK, True, step-6)
        text(x+4, 721, row["period"][2:].replace("-", "/"), 8, MUTED)
    paragraph(748, "Amounts in lakh INR, by order month (YY/MM). Last 12 observed months at most. "
              "Partial months are included. Refunds are attributed to the original order date.")
    canvas.showPage()

    page(2, "Cost review and priorities")
    cards(121, [("FLAGGED COSTS", amount(report["observed"])),
                ("AFFECTED ORDERS", f"{report['observed_orders']:,}"),
                ("FAILED COD COST", amount(b["failed_cod_cost"]))])
    observed = [r for r in report["issues"] if r["kind"] == "observed"]
    section(217, "Observed costs by component")
    table(230, ("Finding", "Orders", "Severity", "INR"),
          [(r["name"], f"{r['orders']:,}", r["severity"], amount(r["impact"])) for r in observed],
          [264, 335, 420, RIGHT])
    paragraph(389, "Each expense is attributed once. Orders can appear in several rows. Review thresholds "
              "per delivery are INR 100 freight, INR 24 handling and 2% of discounted merchandise for fees.")
    section(447, "Recommended actions")
    priorities = [r for r in observed if r["impact"]][:3]
    if not priorities:
        paragraph(475, "No observed costs exceeded the review rules in this selection.")
    for i, issue in enumerate(priorities):
        text(LEFT, 470+i*43, f"{i+1:02d}   {issue['name']}", 10, TEAL, True)
        text(LEFT, 485+i*43, issue["action"], 9.5)
    section(611, "Separate opportunities and comparisons")
    table(622, ("Finding", "Basis", "INR"), [(r["name"], r["kind"].title(), amount(r["impact"]))
          for r in report["issues"] if r["kind"] != "observed"], [280, 410, RIGHT], 20)
    paragraph(761, "Do not sum these comparisons. They overlap and do not establish achievable savings. "
              "The analytical workbook includes calculation evidence and proposed actions for all ten rules.")
    canvas.showPage()

    page(3, "Products, regions and buyers")
    for y, heading, key, field in [(133, "Products", "products", "product"),
                                    (341, "States", "regions", "state")]:
        section(y, heading + " by contribution")
        table(y+12, (heading, "Net sales", "Contribution", "Margin", "Returns"),
              [(r[field], amount(r["net"]), amount(r["contribution"]), pct(r["margin"]), pct(r["return_rate"]))
               for r in report[key][:5]], [194, 302, 410, 480, RIGHT])
        flags = [r[field] for r in report[key] if r["high_sales_low_margin"]]
        text(LEFT, y+168, "High sales with below-average margin: " + (", ".join(flags) or "none flagged"),
             9, TEAL, True)
    section(546, "Customer behaviour")
    paragraph(568, f"{customers['repeat_buyers']:,} of {customers['buyers']:,} buyers purchased more than once. "
              f"Average spend was INR {amount(customers['average_spend'])} across "
              f"{amount(customers['frequency'])} delivered orders per buyer. "
              "Customer history is limited to this snapshot.")
    section(633, "Reading the results")
    for i, line in enumerate(report["methods"][:5]):
        text(LEFT, 658+i*19, line, 9.4, MUTED)
    paragraph(762, "Rankings show up to five groups. Product order counts can overlap. "
              "The highest sales quartile is compared with the overall contribution margin.")
    canvas.showPage()
    canvas.save()
    return output.getvalue()
