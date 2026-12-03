"""Native advanced model and editor qualification. Requires real SDK."""
import json
import pathlib
import subprocess
import tempfile
import time
import unittest
from test_models_lsp import frame, frames

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLI = ["bash", str(ROOT / "bin/noesql")]

class AdvancedModels(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = str(pathlib.Path(self.temp.name) / "advanced.noeql")

    def invoke(self, dialect, statement, ok=True):
        r = subprocess.run(CLI+[dialect,self.db,statement],capture_output=True,text=True,timeout=60)
        if ok:
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            return r.stdout
        self.assertNotEqual(r.returncode,0,r.stdout+r.stderr)

    def model(self, model, collection, op, ok=True, **args):
        src = "model "+model+" "+collection+" "+op+" "+json.dumps(args,separators=(",",":"))
        out = self.invoke("noeql",src,ok)
        if ok: return json.loads(out.strip().splitlines()[-1])

    def test_schema_patch_and_reserved_namespace(self):
        self.model("doc","people","schema",value={"name":"string","age":"integer"})
        self.model("doc","people","put",key="alice",value={"name":"Alice","age":3,"nested":{"a":1,"b":2}})
        self.model("doc","people","patch",key="alice",value={"nested":{"a":None,"c":3}})
        self.assertEqual(self.model("doc","people","get",key="alice")["nested"],{"b":2,"c":3})
        self.model("doc","people","patch",key="alice",value={"age":None},ok=False)
        self.assertEqual(self.model("doc","people","get",key="alice")["age"],3)
        self.invoke("sql","UPDATE nm_doc_people SET payload = '{}' WHERE k = 'alice'",False)
        self.invoke("query","nm_doc_people where k == alice delete",False)
        self.invoke("sql","DROP TABLE nm_doc_people",False)
        self.assertEqual(self.model("doc","people","get",key="alice")["name"],"Alice")

    def test_cas_increment_and_expiry(self):
        self.model("kv","cache","put",key="a",value=1)
        self.assertEqual(self.model("kv","cache","cas",key="a",expected=1,value=4),4)
        self.model("kv","cache","cas",key="a",expected=1,value=9,ok=False)
        self.assertEqual(self.model("kv","cache","increment",key="a",delta=3),7)
        self.model("kv","cache","put",key="max",value=9223372036854775807)
        self.model("kv","cache","increment",key="max",delta=1,ok=False)
        self.assertEqual(self.model("kv","cache","get",key="max"),9223372036854775807)
        self.model("kv","cache","put_ttl",key="expired",value="x",ttlMs=10)
        time.sleep(.05)
        self.model("kv","cache","get",key="expired",ok=False)

    def test_document_index(self):
        self.model("doc","people","put",key="a",value={"name":"Alice"})
        self.model("doc","people","put",key="b",value={"name":"Bob"})
        self.model("doc","people","index",path=["name"])
        r=self.model("doc","people","find",path=["name"],value="Alice")
        self.assertEqual([x["key"] for x in r],["a"])
        self.model("doc","people","patch",key="a",value={"name":"Bob"})
        self.assertEqual(self.model("doc","people","find",path=["name"],value="Alice"),[])
        self.assertEqual(len(self.model("doc","people","find",path=["name"],value="Bob")),2)
        self.model("doc","people","delete",key="b")
        self.model("doc","people","put",key="c",value={"name":"Bob"})
        self.assertEqual([x["key"] for x in self.model("doc","people","find",path=["name"],value="Bob")],["a","c"])

    def test_weighted_graph(self):
        for i in (1,2,3):
            self.model("graph","network","vertex",id=i,value={})
        for i,a,b,w in ((1,1,2,2),(2,2,3,1),(3,1,3,10)):
            self.model("graph","network","edge",id=i,value={"weight":w},**{"from":a,"to":b})
        self.model("graph","network","index")
        self.assertEqual(self.model("graph","network","shortest",id=1,target=3),{"cost":3,"path":[1,2,3]})
        self.assertEqual(len(self.model("graph","network","pattern",id=1,field="weight",value=10)),1)

    def test_cosine(self):
        self.model("vecf","embedding","put",key="east",value=[.5,0.0])
        self.model("vecf","embedding","put",key="north",value=[0.0,.5])
        self.model("vecf","embedding","put",key="west",value=[-.5,0.0])
        r=self.model("vecf","embedding","cosine",value=[1.0,0.0],k=3)
        self.assertEqual([x["key"] for x in r],["east","north","west"])
        self.assertGreaterEqual(r[0]["cosinePpm"],999999)
        self.assertEqual(r[1]["cosinePpm"],0)
        self.assertLessEqual(r[2]["cosinePpm"],-999999)
        self.model("vecf","embedding","cosine",value=[0,0],k=1,ok=False)

    def test_bounded_hierarchical_vector_search(self):
        for key,value in (("east",[1,0]),("north",[0,1]),("west",[-1,0]),("south",[0,-1])):
            self.model("vecf","embedding","put",key=key,value=value)
        self.invoke("noeql","vector embedding index")
        short=json.loads(self.invoke("noeql","vector embedding near [1,0] top 1 ef 4").strip().splitlines()[-1])
        self.assertEqual(short[0]["key"],"east")
        self.model("vecf","embedding","put",key="northeast",value=[1,1])
        added=json.loads(self.invoke("noeql","vector embedding near [1,1] top 1 ef 8").strip().splitlines()[-1])
        self.assertEqual(added[0]["key"],"northeast")
        self.model("vecf","embedding","put",key="northeast",value=[-1,-1])
        replaced=json.loads(self.invoke("noeql","vector embedding near [-1,-1] top 1 ef 16").strip().splitlines()[-1])
        self.assertEqual(replaced[0]["key"],"northeast")
        self.assertIn("ROWS:1",self.invoke("sql","SELECT k FROM nm_hnsw_embedding WHERE k = '@ready'"))
        self.model("vecf","embedding","put",key="northeast",value=[1,1])
        self.invoke("noeql","vector embedding near [1,0] top 0",False)
        self.invoke("noeql","vector embedding near [1,0] top 2 top 3",False)
        exact=self.model("vecf","embedding","cosine",value=[1,0],k=1)
        self.assertEqual(self.model("vecf","embedding","hnsw",value=[1,0],k=1,efSearch=4),exact)
        self.model("vecf","embedding","delete",key="east")
        result=self.model("vecf","embedding","hnsw",value=[1,0],k=3,efSearch=8)
        self.assertNotIn("east",[x["key"] for x in result])
        self.assertIn("ROWS:1",self.invoke("sql","SELECT k FROM nm_hnsw_embedding WHERE k = '@ready'"))
        self.model("vecf","embedding","index")
        result=self.model("vecf","embedding","hnsw",value=[1,0],k=3,efSearch=8)
        self.assertNotIn("east",[x["key"] for x in result])
        self.model("vecf","embedding","hnsw",value=[1,0],k=3,efSearch=1,ok=False)

    def test_persistent_retention(self):
        now=int(time.time()*1000)
        self.model("ts","metrics","append",timestamp=1,sample=5,value={})
        self.model("ts","metrics","append",timestamp=now,sample=7,value={})
        self.model("ts","metrics","retention",retentionMs=60000)
        self.assertEqual(self.model("ts","metrics","aggregate",first=0,last=9223372036854775807)["count"],1)
        self.model("ts","metrics","append",timestamp=1,sample=8,value={},ok=False)
        self.model("ts","metrics","delete",key="@retention",ok=False)
        self.model("ts","metrics","retention",retentionMs=0)
        self.model("ts","metrics","append",timestamp=1,sample=8,value={})
        self.assertEqual(self.model("ts","metrics","aggregate",first=0,last=9223372036854775807)["count"],2)

    def test_idle_sweep(self):
        now=int(time.time()*1000)
        self.model("ts","metrics","append",timestamp=now,sample=7,value={})
        self.model("ts","metrics","retention",retentionMs=1000)
        time.sleep(1.1)
        self.assertEqual(self.model("ts","metrics","sweep")["deleted"],1)
        self.assertEqual(self.model("ts","metrics","sweep")["deleted"],0)

    def test_downsample_and_prune(self):
        for t,v in ((10,1),(15,3),(20,7)):
            self.model("ts","metrics","append",timestamp=t,sample=v,value={})
        self.assertEqual(self.model("ts","metrics","downsample",first=0,last=30,width=10),
            [{"timestamp":10,"count":2,"sum":4,"min":1,"max":3},{"timestamp":20,"count":1,"sum":7,"min":7,"max":7}])
        self.assertEqual(self.model("ts","metrics","prune",retentionMs=1000),{"deleted":3})
        self.assertEqual(self.model("ts","metrics","range",first=0,last=30),[])

class AdvancedLsp(unittest.TestCase):
    def test_schema_symbols_and_highlighting(self):
        schema="file:///schema.nql";query="file:///query.nql"
        def op(uri,text):
            return {"method":"textDocument/didOpen","params":{"textDocument":{"uri":uri,"languageId":"noeql","version":1,"text":text}}}
        def req(id,method,pos=True):
            p={"textDocument":{"uri":query}}
            if pos:p["position"]={"line":0,"character":10}
            return {"id":id,"method":method,"params":p}
        msgs=[{"id":1,"method":"initialize","params":{"capabilities":{}}},
              {"method":"initialized"},op(schema,"table users {id: int key, name: text}"),
              op(query,"users get name"),req(2,"textDocument/completion"),req(3,"textDocument/definition"),
              req(4,"textDocument/hover"),req(5,"textDocument/semanticTokens/full",False),
              {"id":6,"method":"shutdown"},{"method":"exit"}]
        res=subprocess.run(CLI+["lsp"],input=b"".join(frame({"jsonrpc":"2.0",**m}) for m in msgs),capture_output=True,check=True,timeout=60)
        replies={m["id"]:m["result"] for m in frames(res.stdout) if "id" in m}
        self.assertIn("name",[x["label"] for x in replies[2]])
        self.assertEqual(replies[3]["uri"],schema)
        self.assertIn("users.name",replies[4]["contents"]["value"])
        self.assertEqual(replies[5]["data"][:5],[0,0,5,2,0])
        self.assertEqual(len(replies[5]["data"])%5,0)

if __name__=="__main__":unittest.main(verbosity=2)
