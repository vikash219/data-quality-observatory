import io, json, sqlite3, os, uuid
from pathlib import Path
from datetime import datetime,timezone
from fastapi import FastAPI,UploadFile,File,Form,HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool
import pandas as pd
from engine import evaluate, DEFAULT_RULES
ROOT=Path(__file__).parent;DB=Path(os.getenv("DQ_DB",str(ROOT/"history.sqlite")))
app=FastAPI(title="Data Quality Observatory",version="0.1.0")
def connect():
    c=sqlite3.connect(DB);c.execute("CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, at TEXT, report TEXT)");return c
@app.get("/api/history")
def history():
    with connect() as c:return [{"id":x[0],"at":x[1],"report":json.loads(x[2])} for x in c.execute("SELECT * FROM runs ORDER BY at DESC LIMIT 50")]
def scan(raw,rules):
    try:df=pd.read_csv(io.BytesIO(raw),nrows=200001,low_memory=False)
    except Exception:raise HTTPException(422,"Invalid CSV.")
    if len(df)>200000 or len(df.columns)>100:raise HTTPException(422,"Limit 200,000 rows and 100 columns.")
    out=evaluate(df,rules);rid=uuid.uuid4().hex;at=datetime.now(timezone.utc).isoformat()
    with connect() as c:c.execute("INSERT INTO runs VALUES(?,?,?)",(rid,at,json.dumps(out)))
    return {"id":rid,"at":at,"report":out}
@app.post("/api/scan")
async def upload(file:UploadFile=File(...),rules: str=Form("")):
    raw=await file.read(20*1024*1024+1)
    if len(raw)>20*1024*1024:raise HTTPException(413,"Max 20 MB.")
    try:
        chosen=json.loads(rules) if rules else DEFAULT_RULES
        # Only user-selected existing safe built-in controls; weights bounded. No arbitrary code/regex execution.
        ids={r["id"]:r for r in DEFAULT_RULES};assert isinstance(chosen,list) and 1<=len(chosen)<=len(ids)
        if rules:
            assert len(set(chosen))==len(chosen) and all(x in ids for x in chosen)
            chosen=[ids[x] for x in chosen]
    except Exception:raise HTTPException(422,"Choose a list of supported built-in rule IDs.")
    return await run_in_threadpool(scan,raw,chosen)
@app.get("/api/rules")
def rules():return DEFAULT_RULES
app.mount("/",StaticFiles(directory=ROOT/"docs",html=True),name="dashboard")
