"""Compare actual Desktop query results to the seed 42 management CSV."""
from collections import defaultdict
import csv
from decimal import Decimal as D
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "data/PowerBI/checks"
FIELDS = dict(zip(
    ("Gross Sales|Discounts|Recognised Refunds|Net Sales|COGS|Gross Profit|Shipping|Fulfilment|"
     "Payment Fees|Contribution Profit|Contribution Margin|Total Orders|Delivered Orders|"
     "Average Order Value|Returned Orders|Return Rate|COD Attempts|COD Failures|COD Failure Rate|"
     "Failed COD Cost|Monthly Revenue Growth|Profitability by Product|Profitability by Region").split("|"),
    ("gross discounts refunds net cogs gross_profit freight fulfilment fees contribution margin orders "
     "delivered aov returned return_rate cod_attempts failed_cod cod_failure_rate failed_cod_cost "
     "sales_growth contribution contribution").split(), strict=True))
RATES = {"margin", "return_rate", "cod_failure_rate", "sales_growth"}


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def results(name):
    return read(FOLDER / (name + ".csv"))


def require(ok, label):
    if not ok:
        raise ValueError(label)


def verify():
    report = defaultdict(lambda: defaultdict(dict))
    for r in read(Path(sys.argv[1])):
        section = r["section"]
        index = "1" if section in ("Overview", "Scope") else r["record"]
        report[section][index][r["field"]] = r["value"]
    scope = report["Scope"]["1"]
    require(scope["filters"] == "All orders" and scope["digest"].startswith("dfe8528372be"), "Wrong baseline")
    source = (ROOT / "powerbi/Measures.dax").read_text(encoding="utf8").split("\n",1)[1]
    definitions = {k.strip():v.split() for k,v in
                   (b.split("=",1) for b in source.strip().split("\n\n"))}
    require(definitions == {r["Name"]: r["Expression"].split() for r in results("measures")}
            and definitions.keys() == FIELDS.keys(), "Desktop definitions differ from Measures.dax")
    links = results("relationships")
    require(len(links)==9 and all(r["IsActive"]=="True" and r["CrossFilteringBehavior"]=="1"
            and r["FromCardinality"]=="2" and r["ToCardinality"]=="1" for r in links), "Relationships")
    totals = results("totals")[0]
    require((totals["[Lines]"], totals["[Orders]"]) == ("15975","12000"), "Wrong model size")
    checks = []
    for name,section,dimension,key in [
            ("totals","Overview",None,None),
            ("months","Months","DimDate[year_month]","period"),
            ("products","Products","DimProduct[product_id]","product_id"),
            ("regions","Regions","DimLocation[state]","state")]:
        expected = {r.get(key,"All"):r for r in report[section].values()}
        actual = results(name)
        require(len(actual)==len(expected) and len(expected)>0,name)
        for row in actual:
            label = row.get(dimension,"All")
            baseline = expected.pop(label)
            for measure,metric in FIELDS.items():
                value,ref = row["["+measure+"]"],baseline.get(metric,"")
                if ref:
                    target = D(ref)/(100 if metric in RATES else 1)
                    tolerance = D("1e-12") if metric in RATES else D("1e-8") if metric=="aov" else D(0)
                    ok = bool(value) and abs(D(value)-target)<=tolerance
                else:
                    target = ""
                    ok = metric=="sales_growth" and not value
                require(ok, f"{name} {label} {measure}: {value!r} vs {target}")
                checks.append([name,label,measure,target,value])
    failed = results("failed")[0]
    for k,v in {"Total Orders":"822","Delivered Orders":"0","COD Failure Rate":"1",
                "Failed COD Cost":"149408","Contribution Profit":"-149408",
                "Average Order Value":"","Return Rate":"","Contribution Margin":""}.items():
        require(failed[f"[{k}]"] == v, "Failed COD: "+k)
    with (FOLDER/"parity.csv").open("w",encoding="utf8",newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["scope","group","measure","expected","desktop"])
        writer.writerows(checks)
    print(f"{len(definitions)} measures, {len(checks)} comparisons, 8 failed COD checks and 9 relationships passed")


if __name__ == "__main__":
    verify()
