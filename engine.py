"""Vectorized quality controls for tabular data. Flags are policy exceptions, not proven bad source rows."""
import pandas as pd, numpy as np, time
from collections import defaultdict
DEFAULT_RULES=[
 {"id":"invoice_present","dimension":"Completeness","severity":"critical","kind":"required","column":"InvoiceNo","weight":1.2},
 {"id":"customer_present","dimension":"Completeness","severity":"medium","kind":"required","column":"CustomerID","weight":1.2},
 {"id":"description_present","dimension":"Completeness","severity":"medium","kind":"required","column":"Description","weight":1.2},
 {"id":"stock_present","dimension":"Completeness","severity":"high","kind":"required","column":"StockCode","weight":1.2},
 {"id":"country_present","dimension":"Completeness","severity":"medium","kind":"required","column":"Country","weight":1.2},
 {"id":"invoice_format","dimension":"Validity","severity":"high","kind":"regex","column":"InvoiceNo","pattern":"[Cc]?\\d{6}","weight":1.0},
 {"id":"nonnegative_price","dimension":"Validity","severity":"high","kind":"min","column":"UnitPrice","value":0,"weight":1.1},
 {"id":"quantity_nonzero","dimension":"Validity","severity":"medium","kind":"nonzero","column":"Quantity","weight":1.0},
 {"id":"valid_date","dimension":"Validity","severity":"high","kind":"datetime","column":"InvoiceDate","weight":1.0},
 {"id":"duplicate_row","dimension":"Uniqueness","severity":"medium","kind":"duplicate","weight":1.2},
 {"id":"sale_quantity_sign","dimension":"Consistency","severity":"high","kind":"sale_positive","weight":1.1},
]
def masks(df,rules):
    result={}
    for r in rules:
        k=r["kind"];col=r.get("column")
        if (col and col not in df.columns) or (k=="sale_positive" and not {"InvoiceNo","Quantity"}<=set(df.columns)):
            result[r["id"]]=None;continue
        if k=="required": mask=df[col].isna()|df[col].astype("string").str.strip().eq("").fillna(False)
        elif k=="regex":mask=~df[col].astype("string").str.fullmatch(r["pattern"],na=False)
        elif k=="min":n=pd.to_numeric(df[col],errors="coerce");mask=n.isna()|n.lt(r["value"])
        elif k=="nonzero":n=pd.to_numeric(df[col],errors="coerce");mask=n.isna()|n.eq(0)
        elif k=="datetime":mask=pd.to_datetime(df[col],errors="coerce",format="mixed").isna()
        elif k=="duplicate":mask=df.duplicated(keep="first")
        elif k=="sale_positive":mask=(~df.InvoiceNo.astype("string").str.upper().str.startswith("C",na=False)) & pd.to_numeric(df.Quantity,errors="coerce").lt(0)
        else:raise ValueError("Unsupported rule kind: "+k)
        result[r["id"]]=mask.fillna(False).astype(bool)
    return result
def evaluate(df,rules=DEFAULT_RULES):
    t=time.perf_counter();mm=masks(df,rules);count=len(df);rows=[];weight=total=0;union=np.zeros(count,dtype=bool)
    for r in rules:
        m=mm[r["id"]];fail=None if m is None else int(m.sum());score=None if m is None or not count else 100*(1-fail/count)
        rows.append({**r,"evaluated":count if m is not None else 0,"failures":fail,"score":score,"status":"skipped" if m is None else "pass" if fail==0 else "exception"})
        if score is not None:weight+=r["weight"];total+=score*r["weight"];union|=m.to_numpy()
    return {"rows":count,"columns":len(df.columns),"rules":rows,"score":total/weight if weight else None,"flagged_rows":int(union.sum()),"elapsed_ms":round((time.perf_counter()-t)*1000,2)}
def volume_anomalies(dates,window=14,threshold=4.0):
    s=pd.to_datetime(dates,errors="coerce",format="mixed").dropna().dt.floor("D").value_counts().sort_index()
    if s.empty:return []
    s=s.reindex(pd.date_range(s.index.min(),s.index.max(),freq="D"),fill_value=0)
    return volume_series(s,window,threshold)
def volume_series(s,window=14,threshold=4):
    results=[]
    for i,(day,value) in enumerate(s.items()):
        history=s.iloc[max(0,i-window):i]
        if len(history)<window:continue
        center=float(history.median());mad=float((history-center).abs().median());scale=max(1.0,1.4826*mad)
        z=(value-center)/scale
        results.append({"date":day.strftime("%Y-%m-%d"),"volume":int(value),"baseline":center,"robust_z":round(float(z),3),"flag":abs(z)>=threshold})
    return results
