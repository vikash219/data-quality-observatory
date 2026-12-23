import unittest,tempfile
from pathlib import Path
from fastapi.testclient import TestClient
import pandas as pd
from engine import evaluate,masks,DEFAULT_RULES,volume_series
import app
class Tests(unittest.TestCase):
    def row(self):return dict(InvoiceNo="123456",StockCode="X",Description="Item",Quantity=1,InvoiceDate="2020-01-01",UnitPrice=1.5,CustomerID=1,Country="UK")
    def test_clean_bad(self):
        a=self.row();b=dict(a,UnitPrice=-1,CustomerID=None)
        r=evaluate(pd.DataFrame([a,b]));self.assertEqual(r["flagged_rows"],1);self.assertLess(r["score"],100)
    def test_duplicate(self):
        m=masks(pd.DataFrame([self.row(),self.row()]),DEFAULT_RULES);self.assertEqual(m["duplicate_row"].tolist(),[False,True])
    def test_return(self):
        m=masks(pd.DataFrame([dict(self.row(),InvoiceNo="C123456",Quantity=-1)]),DEFAULT_RULES);self.assertFalse(m["sale_quantity_sign"].iloc[0])
    def test_schema(self):
        r=evaluate(pd.DataFrame({"x":[1,2]}));self.assertTrue(any(x["status"]=="skipped" for x in r["rules"]))
    def test_causal(self):
        s=pd.Series([100]*15+[500],index=pd.date_range("2020-01-01",periods=16));r=volume_series(s);self.assertTrue(r[-1]["flag"])
    def test_api(self):
        with tempfile.TemporaryDirectory() as d:
            app.DB=Path(d)/"test.sqlite";c=TestClient(app.app);csv=pd.DataFrame([self.row()]).to_csv(index=False)
            r=c.post("/api/scan",files={"file":("test.csv",csv)},data={"rules":'["nonnegative_price"]'});self.assertEqual(r.status_code,200,r.text)
            self.assertEqual(r.json()["report"]["score"],100);self.assertEqual(len(c.get("/api/history").json()),1)
            self.assertEqual(c.post("/api/scan",files={"file":("test.csv",csv)},data={"rules":'["fake"]'}).status_code,422)
if __name__=="__main__":unittest.main()
