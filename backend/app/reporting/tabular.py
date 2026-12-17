"""Machine-readable and formatted snapshots with no executable cell content."""
import csv
from decimal import Decimal
from io import BytesIO, StringIO
from textwrap import wrap

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .model import tables

RATES = {"margin", "return_rate", "cod_failure_rate", "repeat_rate", "discount_rate",
         "delivery_failure_rate", "discount_dependency", "sales_growth"}


def safe(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def csv_data(headers, records):
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(headers)
    for row in records:
        writer.writerow(map(safe, row))
    return output.getvalue().encode("utf-8-sig")


def management_csv(report):
    def rows():
        for section, records in tables(report):
            for position, record in enumerate(records, 1):
                if "metric" in record:
                    yield section, position, record["metric"], record["value"]
                elif section == "Scope":
                    yield section, position, record["field"], record["value"]
                else:
                    for key, value in record.items():
                        yield section, position, key, value
    return csv_data(["section", "record", "field", "value"], rows())


def workbook(report):
    book = Workbook()
    book.remove(book.active)
    src = report["source"]
    for section, rows in tables(report):
        sheet = book.create_sheet(section)
        sheet.sheet_view.showGridLines = False
        columns = list(rows[0])
        end = get_column_letter(len(columns))
        for n, title in enumerate((f"MarginX   /   {section}",
                                   f"{src['origin']}   |   INR   |   {src['first_day']} to {src['last_day']}"), 1):
            sheet.merge_cells(start_row=n, start_column=1, end_row=n, end_column=min(5, len(columns)))
            cell = sheet.cell(n, 1, title)
            cell.fill = PatternFill("solid", fgColor="212641" if n == 1 else "EEEAFE")
            cell.font = Font(name="Calibri", size=16 if n == 1 else 11, bold=True,
                             color="FFFFFF" if n == 1 else "543AB3")
            cell.alignment = Alignment(indent=1, vertical="center")
            sheet.row_dimensions[n].height = 32 if n == 1 else 23
        sheet.append([k.replace("_", " ").title() for k in columns])
        sheet.row_dimensions[3].height = 23
        widths = []
        for j, key in enumerate(columns, 1):
            width = max(19, len(key)+5, min(65, max(len(str(r[key])) for r in rows)+4))
            if len(columns) <= 2:
                width = max(width, 36 if len(columns) == 2 else 110)
            widths.append(width)
            sheet.column_dimensions[get_column_letter(j)].width = width
            cell = sheet.cell(3, j)
            cell.fill = PatternFill("solid", fgColor="5945C9")
            cell.font = Font(name="Calibri", color="FFFFFF", bold=True)
            cell.alignment = Alignment(vertical="center", indent=1)
        for i, record in enumerate(rows, 4):
            height = 21
            for j, key in enumerate(columns, 1):
                value = safe(record[key])
                metric = record.get("metric", key)
                cell = sheet.cell(i, j)
                if key == "metric":
                    value = value.replace("_", " ").capitalize()
                    for code in ("cod", "cogs", "aov", "ltv"):
                        value = value.replace(code.capitalize(), code.upper()).replace(code, code.upper())
                if type(value) is int and key != "product_id":
                    cell.number_format = "#,##0"
                if isinstance(value, Decimal):
                    if metric in RATES:
                        value /= 100
                        cell.number_format = "0.00%;[Red](0.00%);0.00%"
                    else:
                        cell.number_format = '#,##0.00;[Red](#,##0.00);0.00'
                        if len(value.as_tuple().digits) > 15 and value == value.quantize(Decimal(".01")):
                            value = str(value)
                if isinstance(value, str):
                    height = max(height, 16 * len(wrap(value, int(widths[j-1]*.84))) + 6)
                cell.value = value
                important = metric in ("contribution", "net", "observed")
                cell.font = Font(name="Calibri", color="4430A5" if important else "25324A", bold=important)
                cell.fill = PatternFill("solid", fgColor="EEEAFE" if important else
                                        "F4F6FA" if i % 2 == 0 else "FFFFFF")
                cell.alignment = Alignment(vertical="center", wrap_text=True, indent=1)
            sheet.row_dimensions[i].height = min(409, height)
        sheet.auto_filter.ref = f"A3:{end}{sheet.max_row}"
        sheet.freeze_panes = "B4" if len(columns) > 1 else "A4"
    output = BytesIO()
    book.save(output)
    return output.getvalue()
