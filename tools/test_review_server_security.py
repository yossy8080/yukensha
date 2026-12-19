"""tools/review_server.py の守りの確認（python -m unittest tools/test_review_server_security.py）

- Host が localhost / 127.0.0.1 でなければ GET も POST も 403（DNS の差し替え対策）
- POST は Origin が確認ページと同じ・Sec-Fetch-Site が same-origin / none・Content-Type が application/json のときだけ通す
- 本物の data/ には触らない：通る POST の確認では manage を差し替える
- drafts/ の中で出すのは要点画像の試し作り（drafts/youten_preview/<id>-youten.webp）だけ
- 公開で要点画像の図データ（drafts/youten_drafts.json）が data/youten.json に移る・却下で消える・ファイルが無くても公開できる
  （一時フォルダのコピーで。git はしない）
"""
import http.client
import importlib.util
import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

spec = importlib.util.spec_from_file_location("review_server", Path(__file__).resolve().parent / "review_server.py")
rs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rs)


class SecurityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.calls = []
        cls._manage = rs.manage
        rs.manage = lambda body: cls.calls.append(body) or {"ok": True}
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), rs.Handler)
        cls.port = cls.srv.server_address[1]
        cls._port = rs.PORT
        rs.PORT = cls.port
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        rs.manage = cls._manage
        rs.PORT = cls._port

    def setUp(self):
        self.calls.clear()

    def req(self, method, path, headers, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.putrequest(method, path, skip_host=True)
        for k, v in headers.items():
            c.putheader(k, v)
        data = body.encode("utf-8") if body is not None else b""
        if body is not None:
            c.putheader("Content-Length", str(len(data)))
        c.endheaders(data or None)
        r = c.getresponse()
        out = r.status, r.read()
        c.close()
        return out

    def post(self, **headers):
        h = {"Host": f"localhost:{self.port}", **headers}
        return self.req("POST", "/api/manage", h, json.dumps({"unpublish": ["x"]}))

    def test_post_evil_origin(self):
        status, b = self.post(**{"Origin": "https://evil.example", "Content-Type": "application/json"})
        self.assertEqual(status, 403)
        self.assertIn("error", json.loads(b))
        self.assertEqual(self.calls, [])

    def test_post_text_plain(self):
        status, _ = self.post(**{"Content-Type": "text/plain"})
        self.assertEqual(status, 403)
        self.assertEqual(self.calls, [])

    def test_post_cross_site(self):
        status, _ = self.post(**{"Sec-Fetch-Site": "cross-site", "Content-Type": "application/json"})
        self.assertEqual(status, 403)
        self.assertEqual(self.calls, [])

    def test_get_evil_host(self):
        for path in ("/api/drafts", "/api/config", "/review", "/"):
            status, _ = self.req("GET", path, {"Host": f"evil.example:{self.port}"})
            self.assertEqual(status, 403, path)

    def test_post_evil_host(self):
        status, _ = self.req("POST", "/api/manage", {"Host": f"evil.example:{self.port}",
                                                    "Content-Type": "application/json"}, "{}")
        self.assertEqual(status, 403)
        self.assertEqual(self.calls, [])

    def test_post_allowed(self):
        status, b = self.post(**{"Origin": f"http://localhost:{self.port}", "Content-Type": "application/json"})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(b), {"ok": True})
        self.assertEqual(self.calls, [{"unpublish": ["x"]}])

    def test_get_config(self):
        status, b = self.req("GET", "/api/config", {"Host": f"127.0.0.1:{self.port}"})
        self.assertEqual(status, 200)
        json.loads(b)

    def test_youten_preview_only(self):
        # drafts/ の中で出すのは youten_preview/ の webp だけ（ROOT を一時フォルダに差し替える）
        real = rs.ROOT
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "drafts" / "youten_preview").mkdir(parents=True)
            (root / "drafts" / "youten_preview" / "2026-12-19-x-youten.webp").write_bytes(b"RIFFwebp")
            (root / "drafts" / "youten_preview" / "note.txt").write_text("x", encoding="utf-8")
            (root / "drafts" / "drafts.json").write_text("[]", encoding="utf-8")
            rs.ROOT = root
            try:
                h = {"Host": f"localhost:{self.port}"}
                status, b = self.req("GET", "/drafts/youten_preview/2026-12-19-x-youten.webp?t=1", h)
                self.assertEqual((status, b), (200, b"RIFFwebp"))
                (root / "index.html").write_text("site", encoding="utf-8")
                self.assertEqual(self.req("GET", "/", h), (200, b"site"))  # サイト本体はそのまま出る
                for path in ("/drafts/drafts.json", "/drafts/youten_preview/note.txt", "/drafts/youten_preview/",
                             "/drafts/youten_preview/../drafts.json", "/drafts/youten_preview/%2e%2e/drafts.json",
                             "/drafts/youten_preview/..-youten.webp", "/drafts/youten_preview/no-youten.webp",
                             "//drafts/drafts.json", "/./drafts/drafts.json", "/x/../drafts/drafts.json",
                             "/%64rafts/drafts.json", "/Drafts/drafts.json", "//drafts/youten_preview/note.txt",
                             "/%2e%2e/" + root.name + "/drafts/drafts.json"):
                    status, _ = self.req("GET", path, h)
                    self.assertEqual(status, 404, path)
            finally:
                rs.ROOT = real


def temp_module(root: Path):
    """review_server を一時フォルダ向けに読み込む（本物の data/ には触らない・git もしない）。"""
    sp = importlib.util.spec_from_file_location("review_server_tmp", Path(__file__).resolve().parent / "review_server.py")
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    real = m.ROOT
    for k, v in list(vars(m).items()):
        if isinstance(v, Path) and real in v.parents and "tools" not in v.parts[len(real.parts):]:
            setattr(m, k, root / v.relative_to(real))
    m.ROOT, m.GIT = root, None
    m.rebuild_pages = lambda: ("", None)  # ページ・画像の作り直しは build_youten / build_pages のテストで
    assert m.DRAFTS == root / "drafts" / "drafts.json" and m.NEWS == root / "data" / "news.json"
    return m


class YoutenMoveTest(unittest.TestCase):
    """公開で drafts/youten_drafts.json の図データが data/youten.json に移る（一時フォルダのコピーで）。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        for d in ("data", "drafts"):
            (self.root / d).mkdir()
        self.m = temp_module(self.root)
        self.zu = lambda h: {"head": h, "src": "財務省", "blocks": [{"type": "note", "text": "x"}]}
        self.put("data/news.json", [{"id": "old", "date": "2026-12-01", "ministry": "mof", "title": "旧"}])
        self.put("data/prefectures.json", [{"id": "tokyo", "name": "東京都"}])
        self.put("data/youten.json", {"old": self.zu("前の図")})
        self.put("drafts/drafts.json", [
            {"id": "a1", "date": "2026-12-19", "ministry": "mof", "title": "A"},
            {"id": "old", "date": "2026-12-19", "ministry": "mof", "title": "書き直し"},
            {"id": "l1", "date": "2026-12-19", "scope": "local", "pref": "tokyo", "title": "L"},
            {"id": "r1", "date": "2026-12-19", "ministry": "mof", "title": "R"},
            {"id": "k1", "date": "2026-12-19", "ministry": "mof", "title": "K"}])
        self.put("drafts/youten_drafts.json", {i: self.zu(i) for i in ("a1", "old", "l1", "r1", "k1")})

    def tearDown(self):
        self._tmp.cleanup()

    def put(self, rel, data):
        (self.root / rel).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def get(self, rel):
        return json.loads((self.root / rel).read_text(encoding="utf-8"))

    def test_publish_moves_and_reject_drops(self):
        r = self.m.publish({"approve": ["a1", "old", "l1"], "reject": ["r1"]})
        self.assertEqual((r["published"], r["updated"], r["rejected"]), (2, 1, 1))
        yt = self.get("data/youten.json")
        self.assertEqual(set(yt), {"old", "a1", "l1"})
        self.assertEqual(yt["old"]["head"], "old")  # 書き直しは上書き
        self.assertEqual(self.get("drafts/youten_drafts.json"), {"k1": self.zu("k1")})  # あとでの分は残る
        raw = (self.root / "data" / "youten.json").read_bytes()
        self.assertNotIn(b"\r\n", raw)
        self.assertTrue(raw.endswith(b"}\n"))
        self.assertIn("財務省".encode("utf-8"), raw)  # ensure_ascii=False
        self.assertIn(b'\n "a1": {\n  "head"', raw)  # indent=1

    def test_no_youten_drafts_file(self):
        (self.root / "drafts" / "youten_drafts.json").unlink()
        r = self.m.publish({"approve": ["a1"]})
        self.assertEqual(r["published"], 1)
        self.assertEqual(set(self.get("data/youten.json")), {"old"})
        self.assertFalse((self.root / "drafts" / "youten_drafts.json").exists())

    def test_broken_youten_drafts_file(self):
        (self.root / "drafts" / "youten_drafts.json").write_text("{壊れた", encoding="utf-8")
        r = self.m.publish({"approve": ["a1"], "reject": ["r1"]})
        self.assertEqual((r["published"], r["rejected"]), (1, 1))
        self.assertEqual(set(self.get("data/youten.json")), {"old"})
        self.assertEqual((self.root / "drafts" / "youten_drafts.json").read_text(encoding="utf-8"), "{壊れた")

    def test_no_data_youten_yet(self):
        (self.root / "data" / "youten.json").unlink()
        self.m.publish({"approve": ["a1"]})
        self.assertEqual(self.get("data/youten.json"), {"a1": self.zu("a1")})


if __name__ == "__main__":
    unittest.main()
