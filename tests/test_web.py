import base64, importlib.util, json, threading, unittest, urllib.request, urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("assayguard_web",ROOT/"web/serve.py")
web=importlib.util.module_from_spec(spec);spec.loader.exec_module(web)
class WebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd=web.ThreadingHTTPServer(("127.0.0.1",0),web.Handler)
        cls.url=f"http://127.0.0.1:{cls.httpd.server_port}"
        cls.thread=threading.Thread(target=cls.httpd.serve_forever,daemon=True);cls.thread.start()
    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown();cls.httpd.server_close();cls.thread.join()
    def request(self,raw,design,origin=None):
        data=json.dumps({"csv_b64":base64.b64encode(raw).decode(),"spec":design}).encode()
        headers={"Content-Type":"application/json"}
        if origin:headers["Origin"]=origin
        return urllib.request.urlopen(urllib.request.Request(self.url+"/audit",data=data,headers=headers))
    def test_index(self):
        with urllib.request.urlopen(self.url) as r:
            self.assertIn(b"AssayGuard",r.read())
            self.assertEqual(r.headers.get("Cache-Control"),"no-store")
    def test_clean_and_faulty_same_engine(self):
        design=json.loads((ROOT/"examples/design.json").read_text())
        for filename in ("clean.csv","problem.csv"):
            raw=(ROOT/"examples"/filename).read_bytes()
            with self.request(raw,design,self.url) as r:
                self.assertEqual(json.load(r),web.core.audit(raw,design))
    def test_no_confirm_no_inference(self):
        raw=(ROOT/"examples/clean.csv").read_bytes()
        with self.request(raw,{},self.url) as r:
            self.assertEqual(json.load(r)["status"],"blocked")
    def test_cross_origin_rejected(self):
        raw=(ROOT/"examples/clean.csv").read_bytes()
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.request(raw,{},origin="https://example.org")
        self.assertEqual(ctx.exception.code,403)
    def test_malformed_csv(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.request(b"not,csv\n1,2",{})
        self.assertEqual(ctx.exception.code,400)
    def test_access_example(self):
        with urllib.request.urlopen(self.url+"/clean.csv") as r:
            self.assertEqual(r.read(),(ROOT/"examples/clean.csv").read_bytes())
if __name__=="__main__": unittest.main()
