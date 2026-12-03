"""Real native multi-model CLI and stdio LSP regression (no mock SDK)."""
import json
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLI = ["bash", str(ROOT / "bin/noesql")]

class ModelTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = str(pathlib.Path(self.temp.name) / "models.noeql")

    def call(self, model, op, collection, success=True, **kw):
        request = json.dumps(dict(model=model, op=op, collection=collection, **kw),
                             ensure_ascii=False, separators=(",", ":"))
        res = subprocess.run(CLI+["model", self.db, request], capture_output=True,
                             text=True, timeout=60)
        if success:
            self.assertEqual(res.returncode, 0, res.stdout+res.stderr)
            return json.loads(res.stdout.strip().splitlines()[-1])
        self.assertNotEqual(res.returncode, 0, res.stdout+res.stderr)

    def test_document_and_kv(self):
        self.call("doc", "put", "people", key="alice", value={"name":"Alice","nested":{"age":42}})
        self.assertEqual(self.call("doc", "get", "people", key="alice")["nested"]["age"], 42)
        self.assertEqual(self.call("doc", "find", "people", path=["nested","age"], value=42)[0]["key"], "alice")
        self.call("doc", "put", "people", key="alice", value={"name":"New"})
        self.assertEqual(self.call("doc", "get", "people", key="alice"), {"name":"New"})
        self.call("kv", "put", "cache", key="O'Brien", value=[1,True,None,"é"])
        self.assertEqual(self.call("kv", "get", "cache", key="O'Brien"), [1,True,None,"é"])
        self.call("kv", "delete", "cache", key="O'Brien")
        self.call("kv", "get", "cache", key="O'Brien", success=False)

    def test_graph(self):
        for i in (1,2,3):
            self.call("graph", "vertex", "social", id=i, value={"name":str(i)})
        for edge, a,b in ((1,1,2),(2,2,3),(3,3,1)):
            self.call("graph", "edge", "social", id=edge, value={}, **{"from":a,"to":b})
        self.call("graph", "edge", "social", id=4, value={}, success=False, **{"from":1,"to":99})
        self.assertEqual(self.call("graph", "traverse", "social", id=1, depth=8),
                         [{"id":1,"hops":0},{"id":2,"hops":1},{"id":3,"hops":2}])
        self.call("graph", "delete_vertex", "social", id=2, success=False)
        self.call("graph", "delete_edge", "social", id=1)
        self.call("graph", "delete_edge", "social", id=2)
        self.call("graph", "delete_vertex", "social", id=2)

    def test_vector(self):
        for key, vector in (("near",[1,2,3]),("far",[9,9,9]),("same",[0,2,3])):
            self.call("vec", "put", "embeddings", key=key, value=vector)
        self.call("vec", "put", "embeddings", key="bad", value=[1,2], success=False)
        result = self.call("vec", "search", "embeddings", value=[0,2,3], k=2)
        self.assertEqual(result, [{"key":"same","distanceSquared":0},{"key":"near","distanceSquared":1}])

    def test_series(self):
        for t,v in ((30,7),(10,2),(20,5)):
            self.call("ts", "append", "metrics", timestamp=t, sample=v, value={})
        self.call("ts", "append", "metrics", timestamp=20, sample=99, value={}, success=False)
        self.assertEqual([x["timestamp"] for x in self.call("ts", "range", "metrics", first=10,last=30)], [10,20,30])
        self.assertEqual(self.call("ts", "aggregate", "metrics", first=10,last=20),
                         {"count":2,"sum":7,"min":2,"max":5})

def frame(message):
    data = json.dumps(message, ensure_ascii=False).encode()
    return f"Content-Length: {len(data)}\r\n\r\n".encode()+data

def frames(data):
    out=[]
    while data:
        header,sep,tail=data.partition(b"\r\n\r\n")
        assert sep and header.startswith(b"Content-Length: ")
        n=int(header.split(b": ",1)[1])
        out.append(json.loads(tail[:n]))
        data=tail[n:]
    return out

class LspTests(unittest.TestCase):
    def test_lifecycle(self):
        uri="file:///test.nqds"
        td={"uri":uri}
        msgs=[
            {"id":1,"method":"initialize","params":{"capabilities":{}}},
            {"method":"initialized","params":{}},
            {"method":"textDocument/didOpen","params":{"textDocument":{**td,"languageId":"noeql","version":1,"text":"users get *"}}},
            {"id":2,"method":"textDocument/completion","params":{"textDocument":td,"position":{"line":0,"character":0}}},
            {"method":"textDocument/didChange","params":{"textDocument":{**td,"version":2},"contentChanges":[{"text":"invalid !"}]}},
            {"method":"textDocument/didChange","params":{"textDocument":{**td,"version":3},"contentChanges":[{"text":"users    get *"}]}},
            {"id":3,"method":"textDocument/formatting","params":{"textDocument":td,"options":{"tabSize":4,"insertSpaces":True}}},
            {"method":"textDocument/didClose","params":{"textDocument":td}},
            {"id":4,"method":"shutdown"},
            {"method":"exit"},
        ]
        res=subprocess.run(CLI+["lsp"],input=b"".join(frame({"jsonrpc":"2.0",**m}) for m in msgs),
                           capture_output=True,timeout=60,check=True)
        out=frames(res.stdout)
        replies={m["id"]:m for m in out if "id" in m}
        self.assertTrue(replies[1]["result"]["capabilities"]["documentFormattingProvider"])
        self.assertIn("get",[x["label"] for x in replies[2]["result"]])
        diags=[m["params"]["diagnostics"] for m in out if m.get("method")=="textDocument/publishDiagnostics"]
        self.assertEqual(diags[0],[])
        self.assertTrue(diags[1])
        self.assertEqual(diags[2],[])
        self.assertEqual(replies[3]["result"][0]["newText"],"users get *")
        self.assertIsNone(replies[4]["result"])

if __name__ == "__main__":
    unittest.main(verbosity=2)
