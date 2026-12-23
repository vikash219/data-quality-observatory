"""Profile official retail data; evaluate controlled mutations separately."""
import sys,hashlib,zipfile,urllib.request,io,json,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd,numpy as np
from engine import DEFAULT_RULES,masks,evaluate,volume_anomalies,volume_series
URL="https://archive.ics.uci.edu/static/public/352/online+retail.zip"
SHA="f5385cbb54bbebf7196389109c6b0621faab0c304e3702548165e71c84aede8b"
def acquire(path):
    if path and Path(path).exists():raw=Path(path).read_bytes()
    else:
        with urllib.request.urlopen(URL,timeout=120) as r:raw=r.read()
    assert hashlib.sha256(raw).hexdigest()==SHA,"Unexpected source bytes"
    with zipfile.ZipFile(io.BytesIO(raw)) as z:return pd.read_excel(io.BytesIO(z.read("Online Retail.xlsx")),engine="openpyxl")
def main(path,out):
    t=time.perf_counter();df=acquire(path);assert len(df)==541909
    df["InvoiceNo"]=df.InvoiceNo.astype("string");df["StockCode"]=df.StockCode.astype("string")
    raw=evaluate(df);monthly=[]
    for month,d in df.groupby(df.InvoiceDate.dt.to_period("M")):
        a=evaluate(d);monthly.append({"month":str(month),"rows":len(d),"score":a["score"],"flagged_rows":a["flagged_rows"]})
    # Controlled mutation study: choose rows that pass all configured checks, then
    # explicitly inject a single known defect per disjoint row. No labels claimed for raw data.
    mm=masks(df,DEFAULT_RULES);clean=~pd.DataFrame(mm).any(axis=1)
    sample=df.loc[clean].sample(n=5000,random_state=42).copy().reset_index(drop=True)
    # Ensure mutation baseline is clean including exact row duplicates.
    assert not pd.DataFrame(masks(sample,DEFAULT_RULES)).any().any()
    changes=[("invoice_present","InvoiceNo",pd.NA),("customer_present","CustomerID",np.nan),("description_present","Description",None),("stock_present","StockCode",pd.NA),("country_present","Country",None),("invoice_format","InvoiceNo","BAD"),("nonnegative_price","UnitPrice",-9.0),("quantity_nonzero","Quantity",0),("valid_date","InvoiceDate",pd.NaT),("sale_quantity_sign","Quantity",-4)]
    cases=[]
    for j,(rule,col,value) in enumerate(changes):
        idx=list(range(j*100,(j+1)*100));sample.loc[idx,col]=value;cases.append((rule,idx))
    # Append 100 exact duplicates of unmodified rows. Those new row IDs are positives.
    sample=pd.concat([sample,sample.iloc[4000:4100]],ignore_index=True);cases.append(("duplicate_row",list(range(5000,5100))))
    mm=masks(sample,DEFAULT_RULES);per=[]
    for rule,ids in cases:
        predicted=set(np.flatnonzero(mm[rule].to_numpy()));gold=set(ids);tp=len(predicted&gold)
        per.append({"rule":rule,"injected":len(gold),"detected":tp,"precision":tp/len(predicted) if predicted else 0,"recall":tp/len(gold),"extra_flags":len(predicted-gold)})
    injected=set().union(*(set(ids) for _,ids in cases));anyflag=set(np.flatnonzero(pd.DataFrame(mm).any(axis=1).to_numpy()));tp=len(injected&anyflag)
    controlled={"rows":len(sample),"injected":len(injected),"true_positive":tp,"false_positive":len(anyflag-injected),"false_negative":len(injected-anyflag),"precision":tp/len(anyflag),"recall":tp/len(injected),"per_rule":per}
    volumes=volume_anomalies(df.InvoiceDate)
    # Causal robust volume detector on real days; synthetic spike/drop test only.
    daily=df.InvoiceDate.dt.floor("D").value_counts().sort_index();daily=daily.reindex(pd.date_range(daily.index.min(),daily.index.max()),fill_value=0)
    # no tuning against real anomaly labels; fixed perturbation at separated dates
    altered=daily.copy();locations=[45,90,135,180,225,270,315,350]
    for j,i in enumerate(locations):altered.iloc[i]=int(max(1,daily.iloc[max(0,i-14):i].median())*(8 if j%2==0 else 0))
    flags={r["date"]:r["flag"] for r in volume_series(altered)}
    detection=sum(flags.get(altered.index[i].strftime("%Y-%m-%d"),False) for i in locations)
    report={"dataset":{"name":"UCI Online Retail","doi":"10.24432/C5BW33","url":URL,"sha256":SHA,"license":"CC BY 4.0","rows":len(df),"creator":"Daqing Chen"},"profile":raw,"monthly":monthly,"volume":{"daily_checks":len(volumes),"flagged_days":sum(x["flag"] for x in volumes),"series":volumes,"injected_days":len(locations),"detected_injected_days":detection},"controlled":controlled,"runtime_seconds":round(time.perf_counter()-t,2),"limitations":"Raw flags are policy exceptions, not labeled defects. Controlled injection is a synthetic test of rule detection; per-rule overlaps can flag legitimate consequences. Volume test is injected spikes and drops, not naturally labeled anomalies."}
    Path(out).write_text(json.dumps(report,indent=2)+"\n");print("profile rows",len(df),"score",raw["score"],"flags",raw["flagged_rows"],"controlled",controlled["true_positive"],controlled["injected"],"volume",detection,len(locations),flush=True)
if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("--source");p.add_argument("--output",default="benchmarks/results.json");a=p.parse_args();main(a.source,a.output)
