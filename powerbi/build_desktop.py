"""Generate a local Power BI project from a MarginX ZIP, with a portable snapshot."""
import base64
import csv
import gzip
import json
from pathlib import Path
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "PowerBI" / (sys.argv[2] if len(sys.argv)>2 else "Desktop")
REPORT = OUT / "MarginX.Report"
MODEL = OUT / "MarginX.SemanticModel"
DEF = REPORT / "definition"
BASE = "https://developer.microsoft.com/json-schemas/fabric/item/"
DAX = (ROOT / "powerbi/Measures.dax").read_text(encoding="utf8").split("\n",1)[1].strip()
INR = '"₹"#,0.00;("₹"#,0.00);"₹"0.00'
PCT = "0.00%;(0.00%);0.00%"
INT = "#,0"
amounts = "gross discounts refunds net recovered cogs gross_profit freight fulfilment fees contribution".split()
counts = "customer_id order_id line_no product_id location_id units units_returned year month quarter".split()
flags = "delivered returned cod_attempt failed_cod".split()
dates = ["day","first_day","last_day"]
keys = {"DimCustomer":"customer_id","DimLocation":"location_id","DimDataset":"dataset_id",
        "DimDate":"day","DimProduct":"product_id"}
measures = []
for block in DAX.split("\n\n"):
    name, expr = block.split("=",1)
    name = name.strip()
    fmt = PCT if name.endswith(("Rate","Growth","Margin")) else INT if name.endswith(("Orders","Attempts","Failures")) else INR
    measures.append(dict(name=name,expression=expr.strip().splitlines(),formatString=fmt))

def write(path, obj, schema=None):
    path.parent.mkdir(exist_ok=True,parents=True)
    if schema:
        root=BASE.removesuffix("item/") if schema.startswith("pbip/") else BASE
        obj={"$schema":root+schema+"/schema.json",**obj}
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf8")

def table(name, payload):
    columns, types = [], []
    fields = next(csv.reader([payload.decode("utf-8-sig").splitlines()[0]]))
    for field in fields:
        typ,m = ("decimal","Currency.Type") if field in amounts else ("int64","Int64.Type") if field in counts else ("boolean","type logical") if field in flags else ("dateTime","type date") if field in dates else ("string","type text")
        col = dict(name=field,dataType=typ,sourceColumn=field,summarizeBy="none")
        if field==keys.get(name):
            col["isKey"]=True
        if typ=="dateTime":
            col.update(formatString="yyyy-MM-dd",annotations=[dict(name="UnderlyingDateTimeDataType",value="Date")])
        if typ=="decimal":
            col["formatString"]=INR
        columns.append(col)
        types.append('{"'+field+'", '+m+'}')
    # Store compressed synthetic rows in the M partition. No filesystem dependency.
    encoded = base64.b64encode(gzip.compress(payload,mtime=0)).decode()
    chunks = [encoded[i:i+20000] for i in range(0,len(encoded),20000)]
    query = ['let','    Bytes = Binary.FromText(Text.Combine({'+',\n'.join(json.dumps(x) for x in chunks)+'}), BinaryEncoding.Base64),',
             '    Raw = Csv.Document(Binary.Decompress(Bytes, Compression.GZip), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
             '    Headers = Table.PromoteHeaders(Raw, [PromoteAllScalars=true]),',
             '    Typed = Table.TransformColumnTypes(Headers, {'+', '.join(types)+'}, "en-US")','in','    Typed']
    row = dict(name=name,columns=columns,partitions=[dict(name=name,mode="import",source=dict(type="m",expression="\n".join(query).splitlines()))])
    if name=="DimDataset":
        row["measures"]=measures
    if name=="DimDate":
        row["dataCategory"]="Time"
    return row

def build_model():
    with ZipFile(sys.argv[1]) as z:
        if b"dfe8528372be36359da67d11d502426519f28a8383580e698e1c256abee2b014" not in z.read("DimDataset.csv") or b"All orders" not in z.read("DimDataset.csv"):
            raise ValueError("Use the full seed 42 sample for the labelled 2025 report.")
        tables = [table(Path(f).stem,z.read(f)) for f in z.namelist() if f.endswith(".csv")]
    relations = [dict(name=f"{fact}_{dim}",fromTable=fact,fromColumn=field,toTable=dim,toColumn=field,
                      crossFilteringBehavior="oneDirection")
                 for fact in ("FactLine","FactOrder") for dim,field in keys.items()
                 if (fact,dim)!=("FactOrder","DimProduct")]
    model = dict(culture="en-US",sourceQueryCulture="en-US",defaultPowerBIDataSourceVersion="powerBI_V3",
                 tables=tables,relationships=relations,annotations=[dict(name="PBI_TimeIntelligenceEnabled",value="0")])
    write(MODEL/"model.bim",dict(name="MarginX",compatibilityLevel=1600,model=model))
    write(MODEL/"definition.pbism",dict(version="1.0",settings={}),"semanticModel/definitionProperties/1.0.0")
    write(OUT/"MarginX.pbip",dict(version="1.0",artifacts=[dict(report=dict(path="MarginX.Report"))],
          settings=dict(enableAutoRecovery=True)),"pbip/pbipProperties/1.0.0")
    write(REPORT/"definition.pbir",dict(version="4.0",datasetReference=dict(byPath=dict(path="../MarginX.SemanticModel"))),
          "report/definitionProperties/2.0.0")
    write(DEF/"version.json",dict(version="2.0.0"),"report/definition/versionMetadata/1.0.0")
    write(DEF/"report.json",dict(layoutOptimization="None",themeCollection=dict(baseTheme=dict(name="CY24SU10",reportVersionAtImport="5.59",type="SharedResources")),
          settings=dict(useStylableVisualContainerHeader=True,exportDataMode="AllowSummarized")),
          "report/definition/report/1.0.0")
def literal(v):
    if isinstance(v,bool): val=str(v).lower()
    elif isinstance(v,int): val=str(v)+"D"
    else: val="'"+v.replace("'","''")+"'"
    return {"expr":{"Literal":{"Value":val}}}

def color(c):
    return {"solid":{"color":literal(c)}}

def props(**p):
    return [{"properties":p}]

NAVY="#192441"
INK="#172446"
VIOLET="#5744CD"
TEAL="#007D70"
pages=[]

def page(title, subtitle):
    global folder, index
    index=0
    pid=f"{len(pages)+1:020x}"
    pages.append(pid)
    folder=DEF/"pages"/pid
    write(folder/"page.json",dict(name=pid,displayName=title,displayOption="FitToPage",height=810,width=1440,
          objects=dict(background=props(color=color("#EFF2F8"),transparency=literal(0)))),"report/definition/page/1.4.0")
    titlebox("MarginX     /     "+title.upper(),0,0,900,68,NAVY,"#FFFFFF",23)
    titlebox("SYNTHETIC INDIA     •     2025     /     INR EX GST",900,0,540,68,NAVY,"#CCD3FF",14)
    titlebox(subtitle,22,72,1396,44,"#EFF2F8",INK,13)

def visual(kind,x,y,w,h,roles=None,title=None,objects=None,bg="#FFFFFF",sort=None):
    global index
    index+=1
    uid=f"{len(pages)*1000+index:020x}"
    config=dict(visualType=kind,drillFilterOtherVisuals=True)
    container=dict(background=props(show=literal(True),color=color(bg),transparency=literal(0)))
    if title:
        container["title"]=props(show=literal(True),text=literal(title),fontSize=literal(14),fontColor=color(INK),alignment=literal("left"))
    config["visualContainerObjects"]=container
    if objects:
        config["objects"]=objects
    if roles:
        state={}
        for role,fields in roles.items():
            projs=[]
            for key in fields:
                entity,field=key.split(".",1) if "." in key else ("DimDataset",key)
                ref="Measure" if "." not in key else "Column"
                p={"field":{ref:{"Expression":{"SourceRef":{"Entity":entity}},"Property":field}},
                   "queryRef":entity+"."+field,"nativeQueryRef":field,"displayName":field.replace("_"," ").title() if ref=="Column" else field}
                if role=="Category":
                    p["active"]=True
                projs.append(p)
            state[role]=dict(projections=projs)
        config["query"]=dict(queryState=state)
        if sort:
            role,idx,direction=sort
            config["query"]["sortDefinition"]=dict(sort=[dict(field=state[role]["projections"][idx]["field"],direction=direction)])
    write(folder/"visuals"/uid/"visual.json",dict(name=uid,position=dict(x=x,y=y,z=index*1000,width=w,height=h,tabOrder=index*1000),visual=config),
          "report/definition/visualContainer/2.1.0")

def titlebox(text,x,y,w,h,bg,fg,size):
    paragraph=dict(textRuns=[dict(value=text,textStyle=dict(fontFamily="Segoe UI",fontSize=f"{size}pt",color=fg,fontWeight="bold"))])
    visual("textbox",x,y,w,h,objects=dict(general=props(paragraphs=[paragraph])),bg=bg)

def cards(names):
    for i,name in enumerate(names):
        visual("card",22+234*i,122,226,111,dict(Values=[name]),objects=dict(
            labels=props(color=color([VIOLET,INK,TEAL,INK,VIOLET,TEAL][i]),fontSize=literal(19),labelDisplayUnits=literal(1)),
            categoryLabels=props(show=literal(True),fontSize=literal(11),color=color(INK))))

def chart(kind,x,y,w,h,axis,values,title,tips=(),ascending=False):
    roles={"Category":[axis],"Y":values}
    if tips: roles["Tooltips"]=list(tips)
    palette = {"Contribution Profit":TEAL,"Profitability by Product":TEAL,
               "Profitability by Region":TEAL,"COD Failure Rate":"#BC503D"}
    points = props(defaultColor=color(palette.get(values[0],VIOLET)))
    if len(values)>1:
        points = [dict(properties=dict(fill=color(palette.get(v,VIOLET))),
                       selector=dict(metadata="DimDataset."+v)) for v in values]
    visual(kind,x,y,w,h,roles,title,sort=("Category",0,"Ascending") if ascending else ("Y",0,"Descending"),
           objects=dict(categoryAxis=props(showAxisTitle=literal(False)),valueAxis=props(showAxisTitle=literal(False)),
                        dataPoint=points))

def slicer(x,y,w,field,title):
    visual("slicer",x,y,w,100,{"Values":[field]},title,
           dict(data=props(mode=literal("Dropdown")),header=props(show=literal(False))))

def matrix(fields,y=575,height=212):
    visual("tableEx",22,y,1396,height,{"Values":fields},"Performance detail",dict(
        values=props(fontSize=literal(11)),columnHeaders=props(fontSize=literal(11),fontColor=color(VIOLET))),
        sort=("Values",2,"Descending"))

def build_report():
    page("Executive overview","Select a month or state to compare sales, profitability and delivery outcomes.   •   Rates use distinct eligible orders.")
    cards(["Net Sales","Gross Profit","Contribution Profit","Contribution Margin","Total Orders","Average Order Value"])
    chart("lineChart",22,247,919,421,"DimDate.year_month",["Net Sales","Contribution Profit"],"Monthly sales and contribution",["Monthly Revenue Growth"],True)
    chart("clusteredBarChart",955,247,463,421,"DimLocation.state",["Contribution Profit"],"Contribution by state",["Return Rate"])
    slicer(22,684,450,"DimDate.year_month","Order month")
    slicer(487,684,450,"DimLocation.state","State")
    slicer(952,684,466,"FactLine.method","Payment method")
    page("Product economics","Compare contribution with sales before choosing a promotion.   •   Costs are allocated to each line before product filters apply.")
    chart("clusteredBarChart",22,122,691,356,"DimProduct.product",["Profitability by Product"],"Contribution by product",["Contribution Margin","Return Rate"])
    chart("clusteredBarChart",727,122,691,356,"DimProduct.product",["Net Sales"],"Net sales by product",["Discounts"])
    matrix(["DimProduct.product","Net Sales","Profitability by Product","Contribution Margin","Discounts","Return Rate","Total Orders","Shipping","COGS","Gross Profit","Payment Fees"],491,184)
    for i,(f,t) in enumerate([("DimProduct.category","Category"),("DimProduct.sku","SKU"),("DimDate.year_month","Order month"),("DimLocation.state","State")]):
        slicer(22+i*352,688,340,f,t)
    page("Regional operations","Select a state to inspect cities.   •   Failed COD cost reflects incurred charges. Return rate uses originally delivered orders.")
    cards(["Delivered Orders","Return Rate","COD Attempts","COD Failures","COD Failure Rate","Failed COD Cost"])
    chart("clusteredBarChart",22,245,690,270,"DimLocation.state",["Profitability by Region"],"Contribution by state",["Shipping"])
    chart("clusteredBarChart",727,245,691,270,"DimLocation.state",["COD Failure Rate"],"COD failure rate",["COD Attempts","Failed COD Cost"])
    matrix(["DimLocation.state","DimLocation.city","Profitability by Region","Contribution Margin","Net Sales","Shipping","Return Rate","COD Attempts","COD Failures","COD Failure Rate","Failed COD Cost"],525,150)
    for i,(f,t) in enumerate([("DimLocation.state","State"),("DimDate.year_month","Order month"),("FactLine.method","Payment method"),("FactLine.status","Order status")]):
        slicer(22+i*352,688,340,f,t)
    write(DEF/"pages/pages.json",dict(pageOrder=pages,activePageName=pages[0]),"report/definition/pagesMetadata/1.0.0")

if __name__=="__main__":
    build_model()
    build_report()
    print(OUT/"MarginX.pbip")
