import base64, hashlib, csv, io, importlib.util, json, threading, unittest, urllib.request, urllib.error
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
    def post(self,path,payload,origin=None):
        headers={"Content-Type":"application/json"}
        if origin: headers["Origin"]=origin
        with urllib.request.urlopen(urllib.request.Request(self.url+path,data=json.dumps(payload).encode(),headers=headers)) as r:
            self.assertEqual(r.headers.get("Cache-Control"),"no-store")
            return json.load(r)
    def plate(self):
        raw=(ROOT/"examples/plate-export.tsv").read_bytes()
        mapping=json.loads((ROOT/"examples/plate-mapping.json").read_text())
        return raw,mapping
    def test_headers_mapping_and_audit_end_to_end(self):
        raw,mapping=self.plate()
        encoded=base64.b64encode(raw).decode()
        result=self.post("/headers",{"csv_b64":encoded,"delimiter":"tab"},self.url)
        self.assertEqual(result["headers"],["Batch","Biological sample","Condition","Repeat","Absorbance"])
        output=self.post("/map",{"csv_b64":encoded,"mapping":mapping,"mapping_confirmed":True},self.url)
        mapped=base64.b64decode(output["mapped_b64"])
        expected,manifest=web.mapper.map_table(raw,json.dumps(mapping,ensure_ascii=False,allow_nan=False,sort_keys=True).encode())
        self.assertEqual(mapped,expected)
        self.assertEqual(output["manifest"],manifest)
        self.assertEqual(manifest["mapped_sha256"],hashlib.sha256(mapped).hexdigest())
        self.assertEqual([r["sample_id"] for r in csv.DictReader(io.StringIO(mapped.decode()))],["001","001","002","002"])
        with self.request(mapped,{},self.url) as response:
            report=json.load(response)
            self.assertEqual(report,web.core.audit(mapped,{}))
            self.assertEqual(report["status"],"blocked")
            self.assertTrue(report["counts_are_provisional"])
    def test_mapping_confirmation_required(self):
        raw,mapping=self.plate()
        for value in (False,1,"true"):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self.post("/map",{"csv_b64":base64.b64encode(raw).decode(),"mapping":mapping,"mapping_confirmed":value},self.url)
            self.assertEqual(ctx.exception.code,400)
    def test_unsafe_mapping_and_ragged_rows_rejected(self):
        raw,mapping=self.plate()
        mapping["columns"].pop("sample_id")
        mapping["constants"]["sample_id"]="invented"
        for source,m in ((raw,mapping),(raw.replace(b"0.12",b"0.12\textra"),self.plate()[1])):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self.post("/map",{"csv_b64":base64.b64encode(source).decode(),"mapping":m,"mapping_confirmed":True},self.url)
            self.assertEqual(ctx.exception.code,400)
    def test_mapping_endpoints_reject_cross_origin(self):
        raw,mapping=self.plate()
        encoded=base64.b64encode(raw).decode()
        for path,payload in (("/headers",{"csv_b64":encoded,"delimiter":"tab"}),("/map",{"csv_b64":encoded,"mapping":mapping,"mapping_confirmed":True})):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self.post(path,payload,"https://example.org")
            self.assertEqual(ctx.exception.code,403)
    def test_header_strictness(self):
        for raw in (b"x,x\n1,2",b" x,y\n1,2"):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self.post("/headers",{"csv_b64":base64.b64encode(raw).decode(),"delimiter":"comma"},self.url)
            self.assertEqual(ctx.exception.code,400)
    def test_guided_plate_example_end_to_end(self):
        with urllib.request.urlopen(self.url) as r:
            self.assertIn(b"Try guided TSV mapping (synthetic)",r.read())
        with urllib.request.urlopen(self.url+"/plate-export.tsv") as r:
            raw=r.read()
            self.assertIn("text/tab-separated-values",r.headers["Content-Type"])
            self.assertEqual(raw,(ROOT/"examples/plate-export.tsv").read_bytes())
        with urllib.request.urlopen(self.url+"/plate-mapping.json") as r:
            mapping=json.load(r)
            self.assertEqual(mapping,self.plate()[1])
        encoded=base64.b64encode(raw).decode()
        headers=self.post("/headers",{"csv_b64":encoded,"delimiter":"tab"},self.url)
        self.assertTrue(set(mapping["columns"].values())<=set(headers["headers"]))
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.post("/map",{"csv_b64":encoded,"mapping":mapping,"mapping_confirmed":False},self.url)
        self.assertEqual(ctx.exception.code,400)
        data=self.post("/map",{"csv_b64":encoded,"mapping":mapping,"mapping_confirmed":True},self.url)
        with self.request(base64.b64decode(data["mapped_b64"]),{},self.url) as r:
            report=json.load(r)
            self.assertEqual(report["measurement_rows_read"],4)
            self.assertEqual(report["status"],"blocked")
            self.assertTrue(report["counts_are_provisional"])
            self.assertEqual([g["candidate_n"] for g in report["group_summary"]],[1,1])
            self.assertIn("experimental_unit_unconfirmed",[f["code"] for f in report["findings"]])
    def plate96_payload(self):
        return {"matrix_b64":base64.b64encode((ROOT/"examples/plate96-matrix.csv").read_bytes()).decode(),
                "map_b64":base64.b64encode((ROOT/"examples/plate96-map.csv").read_bytes()).decode(),
                "experiment_id":"run1","analyte":"viability","unit":"absorbance",
                "delimiter":"comma","mapping_confirmed":True}
    def assert_plate96_error(self, payload, status=400, origin=None):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.post("/plate96",payload,origin or self.url)
        self.assertEqual(ctx.exception.code,status)
    def test_plate96_actual_conversion_and_audit(self):
        payload=self.plate96_payload()
        reply=self.post("/plate96",payload,self.url)
        expected, manifest=web.plate96.convert(base64.b64decode(payload["matrix_b64"]),
            base64.b64decode(payload["map_b64"]), "run1", "viability", "absorbance")
        mapped=base64.b64decode(reply["mapped_b64"])
        self.assertEqual(mapped,expected)
        self.assertEqual(reply["manifest"],manifest)
        self.assertEqual((manifest["retained"],manifest["excluded"],manifest["unplanned_blank"]),(8,1,87))
        self.assertFalse(manifest["experimental_unit_confirmed"])
        with self.request(mapped,{},self.url) as response:
            audit=json.load(response)
        self.assertEqual(audit["measurement_rows_read"],8)
        self.assertEqual([g["candidate_n"] for g in audit["group_summary"]],[2,2])
        self.assertIn("experimental_unit_unconfirmed",[f["code"] for f in audit["findings"]])
        rows=list(csv.reader(io.StringIO(base64.b64decode(payload["matrix_b64"]).decode())))
        stream=io.StringIO(newline="")
        csv.writer(stream,delimiter="\t").writerows(rows)
        payload.update(delimiter="tab",matrix_b64=base64.b64encode(stream.getvalue().encode()).decode())
        self.assertEqual(base64.b64decode(self.post("/plate96",payload,self.url)["mapped_b64"]),mapped)
    def test_plate96_mapping_confirmation(self):
        for value in (False,1,"true",None):
            self.assert_plate96_error(dict(self.plate96_payload(),mapping_confirmed=value))
    def test_plate96_unassigned_nonblank(self):
        payload=self.plate96_payload()
        raw=base64.b64decode(payload["map_b64"]).splitlines()
        self.assert_plate96_error(dict(payload,map_b64=base64.b64encode(b"\n".join(raw[:-1])).decode()))
    def test_plate96_forbidden_origin_and_host(self):
        self.assert_plate96_error(self.plate96_payload(),403,"https://example.org")
        req=urllib.request.Request(self.url+"/plate96",data=json.dumps(self.plate96_payload()).encode(),
                headers={"Content-Type":"application/json","Host":"example.org"})
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req)
        self.assertEqual(ctx.exception.code,403)
    def test_plate96_bad_payloads(self):
        payload=self.plate96_payload()
        for changed in ({"matrix_b64":"!"},{"map_b64":"!"},{"delimiter":"semicolon"},
                        {"unit":1},{"unit":"x"*1025},{"experiment_id":None},{"analyte":[]},{"extra":True},
                        {"matrix_b64":base64.b64encode(b"x"*(1024*1024+1)).decode()},
                        {"map_b64":base64.b64encode(b"x"*(1024*1024+1)).decode()}):
            with self.subTest(keys=list(changed)):
                self.assert_plate96_error(dict(payload,**changed))
        for body in (b"not json", b"null", b"["*2000+b"]"*2000, b'{"matrix_b64":"first","matrix_b64":"second"}'):
            req=urllib.request.Request(self.url+"/plate96",data=body,
                    headers={"Content-Type":"application/json"})
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req)
            self.assertEqual(ctx.exception.code,400)
    def test_plate96_example_downloads_whitelist(self):
        for name in ("plate96-matrix.csv","plate96-map.csv"):
            with urllib.request.urlopen(self.url+"/"+name) as r:
                self.assertEqual(r.read(),(ROOT/"examples"/name).read_bytes())
                self.assertIn("text/csv",r.headers["Content-Type"])
                self.assertEqual(r.headers["Cache-Control"],"no-store")
                self.assertIn("attachment",r.headers["Content-Disposition"])
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(self.url+"/examples/plate96-map.csv")
        self.assertEqual(ctx.exception.code,404)
if __name__=="__main__": unittest.main()
