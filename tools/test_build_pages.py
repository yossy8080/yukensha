"""tools/build_pages.py の確認（python tools/test_build_pages.py）

- a/ のページ数 = news.json + local_news.json の記事数。m/・p/・g/ のページ数
- 生成ページ：<h1> は1つ・canonical は自分の URL・title は重ならない・GoatCounter・feed・用語集・パンくず
- /index.html へのリンクが無い・/ から始まるリンクの先にファイルがある
- feed.xml（50件）・IndexNow（鍵のファイル・dry_run でネットに出ない）・確認ページの push のあとの IndexNow
- どのページも html.parser で読めて、<h1> に題名、canonical がその記事の URL
- sitemap.xml が XML として正しく、<loc> の数 = 決まったページ + /a/ + 記事数
- 確認が済んでいない写真はどのページにも出ない
- github.io・/yukensha/ への古いリンクが無い
- data/ が main から変わっていない（入力の JSON に触っていない）
- 一時フォルダのコピーで：作り直しても差分が出ない・非公開にした記事のページは消える（a/index.html は残る）・
  review_server の「非公開に戻す」で a/ と sitemap.xml もコミットされる
- 特集（t/）：サンプルの特集で t/ のページ・一覧・sitemap・feed・存在しない関連記事 id・「予定・未確定」・消えた特集の削除、
  tools/publish_feature.py（一時フォルダの git で --no-push）
- 見た目の確認用：python tools/test_build_pages.py --sample で data/features.json にサンプルを入れて作り直す（--sample-off で消す）
"""
import contextlib
import html
import importlib.util
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from unittest import mock
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


bp = load("build_pages", HERE / "build_pages.py")
indexnow = load("indexnow", HERE / "indexnow.py")


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.h1, self.in_h1, self.canonical, self.imgs = "", False, None, []
        self.h1_count, self.title, self.in_title, self.hrefs = 0, "", False, []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "h1":
            self.in_h1 = True
            self.h1_count += 1
        elif tag == "title":
            self.in_title = True
        elif tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href")
        elif tag == "img":
            self.imgs.append(a.get("src"))
        if tag in ("a", "link") and a.get("href") and a.get("rel") not in ("preconnect", "canonical", "icon") \
                and not a.get("href", "").startswith("https://fonts."):
            self.hrefs.append(a["href"])

    def handle_endtag(self, tag):
        if tag == "h1":
            self.in_h1 = False
        elif tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_h1:
            self.h1 += data
        if self.in_title:
            self.title += data


def generated_pages(root=None):
    """build_pages.py が作る HTML（a/・m/・p/・g/・t/）。"""
    root = root or ROOT
    return sorted(f for d in ("a", "m", "p", "g", "t") for f in (root / d).glob("*.html"))


def public_html(root=None):
    """手で書いた公開の HTML（サイトの一番上の *.html）。"""
    return sorted((root or ROOT).glob("*.html"))


def articles(root=ROOT):
    return (json.loads((root / "data" / "news.json").read_text(encoding="utf-8")),
            json.loads((root / "data" / "local_news.json").read_text(encoding="utf-8")))


SAMPLE_SLUG = "sample-tokushu"


def sample_feature(related_ids=(), terms=()):
    """テスト・見た目の確認用の特集（中身は仮。公開しない）。"""
    return {
        "slug": SAMPLE_SLUG,
        "title": "【サンプル】税制改正大綱ってなに？<いつ・だれが決める>",
        "lead": "これは見た目を確かめるためのサンプルの特集です。税制改正大綱がいつ・どのように決まるのか、これからの予定とよくある質問をまとめます。",
        "peak": "12月中旬",
        "status": "ready",
        "published_at": "2026-11-20T10:00:00+09:00",
        "updated_at": "2026-11-25T18:30:00+09:00",
        "sections": [
            {"h2": "税制改正大綱ってなに？", "paragraphs": ["毎年の税のしくみの見直しを、与党がまとめた文書です（サンプルの文）。", "二つ目の段落。"],
             "points": ["ポイント1", "ポイント2"], "refs": [{"title": "税制改正の概要", "site": "財務省", "url": "https://www.mof.go.jp/tax_policy/"}]},
            {"h2": "去年の大綱で決まったこと", "paragraphs": ["段落。"], "points": [], "refs": []},
            {"h2": "", "paragraphs": ["見出しの無い章は出さない"]},
        ],
        "timeline": [
            {"date": "2026-12-中旬", "event": "与党の税制改正大綱", "fixed": False, "ref_url": "https://www.mof.go.jp/"},
            {"date": "2026-12-19", "event": "（サンプル）閣議", "fixed": True, "ref_url": ""},
            {"date": "2027-01", "event": "通常国会に法案", "fixed": False, "ref_url": "javascript:alert(1)"},
        ],
        "faq": [{"q": "大綱はいつ決まる？", "a": "例年は12月中旬です（サンプル）。", "ref_url": "https://www.mof.go.jp/"},
                {"q": "答えの無い質問は出さない", "a": ""}],
        "related_article_ids": [*related_ids, "no-such-article-id"],
        "related_terms": [*terms, "用語集に無い言葉"],
        "tags": ["税", "予算"],
    }


def put_sample(root, on=True):
    """data/features.json にサンプルの特集を入れる（on=False なら消す）→ 作り直す。ほかの特集には触らない。"""
    path = Path(root) / "data" / "features.json"
    feats = [f for f in bp.read_json(path, []) if f.get("slug") != SAMPLE_SLUG]
    if on:
        news = bp.read_json(Path(root) / "data" / "news.json", [])
        r0 = bp.build(root)  # 用語集のページがある言葉を1つ選ぶ
        terms = [t for ts in r0["terms"].values() for t in ts][:1]
        gl = {bp.term_slug(e["term"]): e["term"] for e in bp.read_json(Path(root) / "data" / "glossary.json", [])}
        feats.insert(0, sample_feature([n["id"] for n in news[:2]], [gl.get(t, t) for t in terms]))
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(json.dumps(feats, ensure_ascii=False, indent=1) + "\n")
    return bp.build(root)


class TestBuiltSite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bp.build(ROOT)
        cls.news, cls.local = articles()
        cls.items = cls.news + cls.local

    def test_page_count(self):
        pages = [f for f in (ROOT / "a").glob("*.html") if f.name != "index.html"]
        self.assertEqual(len(pages), len(self.news) + len(self.local))
        self.assertTrue((ROOT / "a" / "index.html").is_file())

    def test_pages_parse(self):
        for it in self.items:
            p = Page()
            p.feed((ROOT / "a" / f"{it['id']}.html").read_text(encoding="utf-8"))
            p.close()
            self.assertEqual(p.h1.strip(), it["title"], it["id"])
            self.assertEqual(p.canonical, f"https://yukensha.com/a/{it['id']}.html")

    def test_index_links_all(self):
        t = (ROOT / "a" / "index.html").read_text(encoding="utf-8")
        for it in self.items:
            self.assertIn(f'href="/a/{it["id"]}.html"', t)

    def expected_counts(self):
        """m/・p/・g/ のページ数を、build とは別に数える。"""
        sources = json.loads((ROOT / "data" / "sources.json").read_text(encoding="utf-8"))
        prefs = json.loads((ROOT / "data" / "prefectures.json").read_text(encoding="utf-8"))
        m = [s["id"] for s in sources if not s.get("hidden")
             and any(n.get("ministry") == s["id"] or s["id"] in (n.get("also") or []) for n in self.news)]
        p = [x["id"] for x in prefs if any(n.get("pref") == x["id"] or x["id"] in (n.get("pref_also") or []) for n in self.local)]
        gl = bp.Glossary(json.loads((ROOT / "data" / "glossary.json").read_text(encoding="utf-8")))
        g = {t for it in self.items for t in gl.find(it)}
        return m, p, g

    def test_page_counts_mpg(self):
        m, p, g = self.expected_counts()
        self.assertGreater(len(m), 0)
        self.assertGreater(len(g), 0)
        self.assertEqual(sorted(f.stem for f in (ROOT / "m").glob("*.html") if f.name != "index.html"), sorted(m))
        self.assertEqual(sorted(f.stem for f in (ROOT / "p").glob("*.html") if f.name != "index.html"), sorted(p))
        self.assertEqual(len([f for f in (ROOT / "g").glob("*.html") if f.name != "index.html"]), len(g))
        for d in ("m", "p", "g"):
            self.assertTrue((ROOT / d / "index.html").is_file(), d)

    def test_generated_pages_basics(self):
        """どの生成ページも：読める・<h1> は1つ・canonical は自分の URL・title は重ならない・GoatCounter・feed のリンク。"""
        titles = {}
        for f in generated_pages():
            rel = f.relative_to(ROOT).as_posix()
            t = f.read_text(encoding="utf-8")
            p = Page()
            p.feed(t)
            p.close()
            self.assertEqual(p.h1_count, 1, rel)
            self.assertEqual(p.canonical, bp.page_url(rel), rel)
            self.assertTrue(p.title, rel)
            self.assertNotIn(p.title, titles, f"{rel} と {titles.get(p.title)} の title が同じ")
            titles[p.title] = rel
            self.assertIn(bp.GOATCOUNTER, t, rel)
            self.assertIn('<link rel="alternate" type="application/atom+xml" title="有権者" href="/feed.xml">', t, rel)
            self.assertIn('href="/g/">用語集</a>', t, rel)
            self.assertIn("誤りに気づいたら", t, rel)
            self.assertIn('"@type": "BreadcrumbList"', t, rel)
            self.assertIn('<meta name="description" content="', t, rel)
            self.assertIn('<meta property="og:title"', t, rel)
        self.assertGreater(len(titles), len(self.items))

    def test_public_pages_head_and_footer(self):
        for f in public_html():
            t = f.read_text(encoding="utf-8")
            self.assertIn("gc.zgo.at/count.js", t, f.name)
            self.assertIn('href="/feed.xml"', t, f.name)
            self.assertRegex(t, r'href="/?g/">用語集</a>', f.name)

    def test_no_index_html_links(self):
        for f in [*public_html(), *generated_pages()]:
            t = f.read_text(encoding="utf-8")
            self.assertNotIn('href="/index.html', t, f.name)
            self.assertNotIn('href="index.html', t, f.name)

    def test_internal_links_resolve(self):
        """生成ページ（と、一覧を入れた手書きのページ）の / から始まるリンクの先にファイルがある。"""
        files = [*generated_pages(), ROOT / "ministries.html", ROOT / "local.html", ROOT / "pledges.html"]
        missing = []
        for f in files:
            p = Page()
            p.feed(f.read_text(encoding="utf-8"))
            p.close()
            for h in p.hrefs:
                if h.startswith("//") or re.match(r"^[a-z]+:", h) or h.startswith("#"):
                    continue
                path = unquote(re.split(r"[?#]", h)[0])
                if not path.startswith("/"):
                    path = "/" + (f.parent.relative_to(ROOT).as_posix() + "/" if f.parent != ROOT else "") + path
                target = ROOT / (path.lstrip("/") + ("index.html" if path.endswith("/") else ""))
                if not target.is_file():
                    missing.append(f"{f.relative_to(ROOT).as_posix()} → {h}")
        self.assertEqual(missing, [])

    def test_static_blocks(self):
        m, p, _ = self.expected_counts()
        mt = (ROOT / "ministries.html").read_text(encoding="utf-8")
        lt = (ROOT / "local.html").read_text(encoding="utf-8")
        for x in m:
            self.assertIn(f'href="/m/{x}.html"', mt)
        for x in p:
            self.assertIn(f'href="/p/{x}.html"', lt)
        self.assertIn("府省ごとの記事一覧", mt)
        self.assertIn("m/${encodeURIComponent(m)}.html", mt)  # ?m= のときの canonical
        pt = (ROOT / "pledges.html").read_text(encoding="utf-8")
        self.assertIn('<details class="static-pledges"><summary>公約の一覧（文字だけで見る）</summary>', pt)
        data = json.loads((ROOT / "data" / "pledges.json").read_text(encoding="utf-8"))
        for party in data["parties"]:
            for pl in party["pledges"]:
                self.assertIn(html.escape(pl["text"]), pt, pl["id"])
                for x in pl["terms"]:
                    self.assertIn(html.escape(x["text"]), pt, pl["id"])
        # 決まった印のあいだだけを書きかえている（印は1つずつ）
        for t, name in ((mt, "STATIC-LIST"), (lt, "STATIC-LIST"), (pt, "STATIC-PLEDGES")):
            self.assertEqual(t.count(f"<!-- {name}:BEGIN -->"), 1)
            self.assertEqual(t.count(f"<!-- {name}:END -->"), 1)

    def test_pledge_points(self):
        """公約の点：すべて○で100、一部だけ・選挙前に決定・「続ける」は50、方向だけの公約は判定なし、審議中や否決（×だけ）は0。"""
        def p(*met, **kw):
            return {"terms": [{"text": "x", "met": m} for m in met], **kw}
        self.assertEqual(bp.pledge_points(p("yes", "yes")), 100)
        self.assertEqual(bp.pledge_points(p("yes", "no")), 50)
        self.assertEqual(bp.pledge_points(p("part")), 50)
        self.assertIsNone(bp.pledge_points(p("yes", limit={"kind": "direction"})))
        self.assertIsNone(bp.pledge_points(p("no", limit={"kind": "direction"})))
        self.assertEqual(bp.pledge_points(p("yes", limit={"kind": "keep"})), 50)
        self.assertEqual(bp.pledge_points(p("no", limit={"kind": "decided"})), 0)
        self.assertEqual(bp.pledge_points({}), 0)
        self.assertEqual(bp.theme_rate([p("yes"), p("no")]), 50)
        self.assertEqual(bp.theme_rate([p("part"), p("no")]), 25)
        self.assertEqual(bp.theme_rate([p("yes"), p("yes", limit={"kind": "direction"})]), 100)  # 判定なしは平均に入れない
        self.assertIsNone(bp.theme_rate([p("yes", limit={"kind": "direction"})]))

    def test_diet_points(self):
        """国会での行動：言ったか30・15・0 ＋ 動いたか70・35・0。反する言動があれば半分。発言の日数が多くても増えない。"""
        def p(days, kind, **kw):
            return {"diet": {"say": {"days": days, "items": []}, "act": {"kind": kind}, **kw}}
        self.assertEqual(bp.diet_points(p(2, "bill")), 100)
        self.assertEqual(bp.diet_points(p(9, "bill")), 100)
        self.assertEqual(bp.diet_points(p(1, "paper")), 50)
        self.assertEqual(bp.diet_points(p(0, "vote")), 35)
        self.assertEqual(bp.diet_points(p(0, "none")), 0)
        self.assertEqual(bp.diet_points(p(1, "bill", against={"note": "x"})), 42.5)
        self.assertEqual(bp.diet_points({}), 0)
        self.assertEqual(bp.diet_rate([p(2, "bill"), p(1, "bill", against={"note": "x"})]), 71)  # 71.25

    def test_pledge_data(self):
        """公約データの形：条件と理由がある、上限には根拠、国会での行動は全部の党にあり、発言には会議録の、動きには公式の出典がある。"""
        data = json.loads((ROOT / "data" / "pledges.json").read_text(encoding="utf-8"))
        for party in data["parties"]:
            for pl in party["pledges"]:
                self.assertTrue(pl["terms"], pl["id"])
                self.assertNotIn("stage", pl, pl["id"])
                for x in pl["terms"]:
                    self.assertIn(x["met"], bp.TERM_MARKS, pl["id"])
                    self.assertTrue(x["text"] and x["note"], pl["id"])
                if "limit" in pl:
                    self.assertIn(pl["limit"]["kind"], bp.PLEDGE_LIMITS, pl["id"])
                    self.assertTrue(pl["limit"]["note"], pl["id"])
                    if pl["limit"]["kind"] == "decided":
                        self.assertTrue(pl["limit"]["src"]["url"].startswith("https://"), pl["id"])
                self.assertNotIn("proposal", pl, pl["id"])
                d = pl["diet"]
                self.assertIn(d["act"]["kind"], bp.ACTS, pl["id"])
                self.assertEqual(d["act"]["kind"] != "none", "src" in d["act"], pl["id"])
                self.assertIn(d["say"]["days"], (0, 1, 2), pl["id"])
                own = [x for x in d["say"]["items"] if x["v"] == "for"]
                self.assertEqual(len({x["date"] for x in own}), d["say"]["days"], pl["id"])
                for x in d["say"]["items"]:
                    self.assertTrue(x["quote"] and x["who"], pl["id"])
                    self.assertGreaterEqual(x["date"], data["election"]["date"], pl["id"])
                    self.assertTrue(x["url"].startswith("https://kokkai.ndl.go.jp/txt/"), pl["id"])
                for n in d.get("notes", []) + ([d["against"]] if "against" in d else []):
                    self.assertTrue(n["note"] and n["src"]["url"].startswith("https://"), pl["id"])
                if d["act"]["kind"] != "none":
                    self.assertTrue(d["act"]["note"] and d["act"]["src"]["url"].startswith("https://"), pl["id"])
                for a in pl["actions"]:
                    self.assertTrue(a["src"]["url"].startswith("https://"), pl["id"])

    def test_article_sections(self):
        """記事のページ：背景の問いは h2、関連する記事は4件（自分は入らない）、用語のリンク。"""
        with_terms = 0
        for it in self.items:
            t = (ROOT / "a" / f"{it['id']}.html").read_text(encoding="utf-8")
            qs = [x["q"] for x in it.get("explain") or [] if x.get("q")]
            for q in qs:
                self.assertIn(f'<h2 class="explain-q">{html.escape(q)}</h2>', t, it["id"])
            self.assertNotIn("<dt>", t)
            rel = re.search(r'<h2 class="ap-h2" id="ap-related">関連する記事</h2><ul class="ap-rel">(.*?)</ul>', t)
            self.assertTrue(rel, it["id"])
            links = re.findall(r'href="/a/([^"]+)\.html"', rel.group(1))
            self.assertEqual(len(links), 4, it["id"])
            self.assertNotIn(it["id"], links)
            if "この記事に出てくる言葉" in t:
                with_terms += 1
        self.assertGreater(with_terms, len(self.items) // 2)

    def test_term_slug(self):
        self.assertEqual(bp.term_slug("JC-STAR"), "jc-star")
        self.assertEqual(bp.term_slug("G7"), "g7")
        self.assertEqual(bp.term_slug("特定技能"), "特定技能")
        self.assertEqual(bp.term_slug('A/B:C*D?"E<F>|G#%&H I'), "abcdefgh-i")
        self.assertEqual(bp.term_slug("国の 予算/案?"), "国の予算案")
        s = bp.assign_slugs([{"term": "GX"}, {"term": "gx"}, {"term": "index"}])
        self.assertEqual(s, {"GX": "gx", "gx": "gx-2", "index": "index-2"})

    def test_sitemap(self):
        tree = ET.parse(ROOT / "sitemap.xml")
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [e.text for e in tree.getroot().findall("s:url/s:loc", ns)]
        m, p, g = self.expected_counts()
        nf = len(bp.clean_features(bp.read_json(ROOT / "data" / "features.json", [])))
        # 記事の少ない g/・p/・m/ のページ（noindex）は sitemap に入れない
        thin = {bp.page_url(f.relative_to(ROOT).as_posix()) for d in ("m", "p", "g") for f in (ROOT / d).glob("*.html")
                if '<meta name="robots" content="noindex">' in f.read_text(encoding="utf-8")}
        self.assertGreater(len(thin), 0)
        # 字数の足りない記事（noindex,follow）も sitemap に入れない
        thin_a = {bp.page_url(f"a/{f.name}") for f in (ROOT / "a").glob("*.html")
                  if '<meta name="robots" content="noindex,follow">' in f.read_text(encoding="utf-8")}
        self.assertGreater(len(thin_a), 0)
        self.assertEqual(len(locs), len(bp.FIXED_PAGES) + 1 + len(self.items) - len(thin_a) + 3 + len(m) + len(p) + len(g) - len(thin) + (1 + nf if nf else 0))
        self.assertEqual(set(locs) & (thin | thin_a), set())
        self.assertEqual(len(set(locs)), len(locs))
        for u in ("https://yukensha.com/a/", "https://yukensha.com/m/", "https://yukensha.com/p/", "https://yukensha.com/g/"):
            self.assertIn(u, locs)
        self.assertNotIn("https://yukensha.com/feed.xml", locs)
        for u in locs:
            path = unquote(u[len("https://yukensha.com/"):])
            self.assertTrue((ROOT / (path + "index.html" if path.endswith("/") or not path else path)).is_file(), u)
            self.assertNotRegex(u, r"[^\x21-\x7e]", "日本語は % で表す")
        lastmods = {e.find("s:loc", ns).text: (e.find("s:lastmod", ns).text if e.find("s:lastmod", ns) is not None else None)
                    for e in tree.getroot().findall("s:url", ns)}
        for u, lm in lastmods.items():
            if "/m/" in u or "/p/" in u or "/g/" in u:
                self.assertTrue(lm and bp.W3C.match(lm), u)

    def test_feed(self):
        tree = ET.parse(ROOT / "feed.xml")
        a = "{http://www.w3.org/2005/Atom}"
        entries = [e for e in tree.getroot().findall(a + "entry") if "/a/" in e.find(a + "id").text]  # 特集（/t/）はのぞいて記事だけ
        self.assertEqual(len(entries), min(50, len(self.items)))
        newest = sorted(self.items, key=bp.sort_key, reverse=True)[:50]
        for e, it in zip(entries, newest):
            url = f"https://yukensha.com/a/{it['id']}.html"
            self.assertEqual(e.find(a + "id").text, url)
            self.assertEqual(e.find(a + "link").get("href"), url)
            self.assertEqual(e.find(a + "title").text, it["title"])
            self.assertRegex(e.find(a + "updated").text, r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}([+-]\d{2}:\d{2}|Z)$")
            self.assertTrue(e.find(a + "summary").text)

    def test_indexnow(self):
        key = (ROOT / f"{indexnow.KEY}.txt")
        self.assertTrue(key.is_file())
        self.assertEqual(key.read_bytes(), indexnow.KEY.encode("ascii"))
        self.assertEqual(indexnow.KEY, "cd11b7311202af032809200bf75680c1")
        with mock.patch.object(indexnow.urllib.request, "urlopen", side_effect=AssertionError("ネットに出てはいけない")):
            r = indexnow.submit(["https://yukensha.com/", "https://example.com/x"], dry_run=True)
        self.assertIsInstance(r, str)
        self.assertIn("1件", r)  # ほかのサイトの URL は落とす
        body = indexnow.payload(["https://yukensha.com/a/"] * 3)
        self.assertEqual(body, {"host": "yukensha.com", "key": indexnow.KEY,
                                "keyLocation": f"https://yukensha.com/{indexnow.KEY}.txt", "urlList": ["https://yukensha.com/a/"]})
        self.assertEqual(len(indexnow.clean([f"https://yukensha.com/{i}" for i in range(10050)])), 10000)

        class Resp:
            status = 202
            def __enter__(self): return self
            def __exit__(self, *a): return False
        sent = []
        def fake(req, timeout):
            sent.append((req.full_url, json.loads(req.data), timeout))
            return Resp()
        with mock.patch.object(indexnow.urllib.request, "urlopen", side_effect=fake):
            self.assertIn("知らせました", indexnow.submit(["https://yukensha.com/"]))
        self.assertEqual(sent[0][0], "https://api.indexnow.org/indexnow")
        self.assertEqual(sent[0][2], 15)
        with mock.patch.object(indexnow.urllib.request, "urlopen", side_effect=OSError("つながらない")):
            self.assertIn("送れませんでした", indexnow.submit(["https://yukensha.com/"]))  # 例外は出さない

    def test_review_server_indexnow_hook(self):
        rs = load("rs_hook", HERE / "review_server.py")
        calls = []
        rs.notify_indexnow = lambda result, ids: calls.append((result, ids)) or "IndexNow：テスト"
        for push_code, expect in ((0, 1), (1, 0)):
            calls.clear()
            def fake_git(*args, _c=push_code):
                if args[0] == "remote":
                    return 0, "origin"
                if args[0] == "push":
                    return _c, "x"
                return 0, ""
            rs.git = fake_git
            msg = rs.git_commit("test", True, ["a1"], {"urls": []})
            self.assertEqual(len(calls), expect, msg)
            if expect:
                self.assertIn("IndexNow：テスト", msg)
        thin_a = lambda x: 'content="noindex,follow"' in (ROOT / "a" / f"{x['id']}.html").read_text(encoding="utf-8")
        it = next(x for x in self.news if not thin_a(x))
        short = next(x for x in self.items if thin_a(x))
        self.assertNotIn(f"https://yukensha.com/a/{short['id']}.html", rs.indexnow_urls(None, [short["id"]]))  # 字数の足りない記事は送らない
        urls = rs.indexnow_urls({"terms": {it["id"]: ["x", "y"]}, "urls": ["https://yukensha.com/m/"],
                                 "noindex": ["https://yukensha.com/g/y.html"]}, [it["id"]])
        for u in (f"https://yukensha.com/a/{it['id']}.html", f"https://yukensha.com/m/{it['ministry']}.html",
                  "https://yukensha.com/g/x.html", "https://yukensha.com/", "https://yukensha.com/a/",
                  "https://yukensha.com/feed.xml", "https://yukensha.com/m/"):
            self.assertIn(u, urls)
        self.assertNotIn("https://yukensha.com/g/y.html", urls)  # noindex のページは送らない
        lit = next(x for x in self.local if '<meta name="robots" content="noindex">' in (ROOT / "p" / f"{x['pref']}.html").read_text(encoding="utf-8"))
        urls = rs.indexnow_urls(None, [lit["id"]])  # 作り直しに失敗して result が無いときも
        self.assertEqual(f"https://yukensha.com/a/{lit['id']}.html" in urls, not thin_a(lit))
        self.assertNotIn(f"https://yukensha.com/p/{lit['pref']}.html", urls)

    def test_no_unapproved_photos(self):
        bad = {"/" + p["src"] for it in self.items for p in it.get("photos") or [] if not bp.photo_ok(p)}
        ok = {"/" + p["src"] for it in self.items for p in it.get("photos") or [] if bp.photo_ok(p)}
        bad -= ok  # 同じファイルを別の記事で確認済みにしていることはない想定（あれば下で分かる）
        self.assertTrue(bad, "確認待ちの写真が1枚も無いと、この確認の意味がない")
        for f in [*generated_pages(), *public_html(), ROOT / "feed.xml"]:
            t = f.read_text(encoding="utf-8")
            for src in bad:
                self.assertNotIn(src, t, f.name)
                self.assertNotIn(src.lstrip("/"), t, f.name)

    def test_photo_tags(self):
        """og:image は要点画像、無ければ確認済みの1枚目（無ければサイトの画像）。2枚目からは loading="lazy"。"""
        self.youten = bp.youten_ids(ROOT)
        for it in self.items:
            t = (ROOT / "a" / f"{it['id']}.html").read_text(encoding="utf-8")
            ok = [p for p in it.get("photos") or [] if bp.photo_ok(p)]
            og = re.search(r'<meta property="og:image" content="([^"]+)">', t).group(1)
            if it["id"] in self.youten:  # 要点画像があれば og:image はそれ
                want = "https://yukensha.com" + bp.youten_src(it["id"])
            else:
                want = "https://yukensha.com/" + ok[0]["src"] if ok else bp.OG_DEFAULT
            self.assertEqual(og, want, it["id"])
            imgs = [x for x in re.findall(r"<img [^>]*>", t) if "-youten.webp" not in x]  # 要点画像は別に数える
            self.assertEqual(len(imgs), len(ok), it["id"])
            for i, tag in enumerate(imgs):
                self.assertEqual('loading="lazy"' in tag, i > 0, it["id"])

    def test_no_old_urls(self):
        for f in [*generated_pages(), ROOT / "sitemap.xml", ROOT / "feed.xml"]:
            t = f.read_text(encoding="utf-8")
            self.assertNotIn("github.io", t, f.name)
            self.assertNotIn("/yukensha/", t, f.name)

    def test_data_unchanged(self):
        # main と分かれたところ（merge-base）と比べる：分かれたあとに main で公開した記事の差は、このブランチの変更ではない
        git = load("rs_git", HERE / "review_server.py").GIT or "git"
        run = lambda *a: subprocess.run([git, "-C", str(ROOT), *a], capture_output=True, text=True, encoding="utf-8")
        base = run("merge-base", "main", "HEAD").stdout.strip() or "main"
        # data/features.json（特集。このブランチで足した空の [] ）だけは別
        r = run("diff", base, "--stat", "--", "data/", ":(exclude)data/features.json")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "")
        r = run("status", "--porcelain", "--", "data/", ":(exclude)data/features.json")  # まだコミットしていない変更も無い
        self.assertEqual(r.stdout.strip(), "")


    def test_t_index_and_nav(self):
        """t/index.html はいつもある（特集が0件なら noindex）。どのページのナビにも「特集」。"""
        t = (ROOT / "t" / "index.html").read_text(encoding="utf-8")
        n = len(bp.clean_features(bp.read_json(ROOT / "data" / "features.json", [])))
        self.assertEqual('<meta name="robots" content="noindex">' in t, n == 0)
        for f in [*public_html(), *generated_pages()]:
            self.assertRegex(f.read_text(encoding="utf-8"), r'<li><a href="/?t/"( aria-current="page")?>特集</a></li>', f.name)

    def test_home_tokushu_section(self):
        """トップ：#tokushu は #new のすぐ後・#stream の前、特集が0件のときだけ hidden。home.js は 3D のクリック判定から外す。"""
        t = (ROOT / "index.html").read_text(encoding="utf-8")
        i_new, i_t, i_s = t.find('id="new"'), t.find('id="tokushu"'), t.find('id="stream"')
        self.assertTrue(0 < i_new < i_t < i_s)
        n = len(bp.clean_features(bp.read_json(ROOT / "data" / "features.json", [])))
        self.assertEqual(bool(re.search(r'<section class="tokushu" id="tokushu"[^>]*\bhidden>', t)), n == 0)
        self.assertNotRegex(t[t.find("</section>", i_new) + 10:t.find('<section class="tokushu"')], r"<section")  # あいだにほかのセクションが無い
        self.assertLess(t.find('href="#new">新着'), t.find('href="t/">特集'))
        js = (ROOT / "assets" / "home.js").read_text(encoding="utf-8")
        self.assertRegex(js, r'const blocked = .*\.tokushu')
        self.assertIn('const gap = pageY(stream) - (pageY(hero) + hero.offsetHeight);', js)  # 3D の変形は今までどおり #stream から

    def test_home_static_links(self):
        """トップの HTML（JS なし）に、公開中の特集すべての /t/ と新着 12本の /a/ のリンク（新しい順）。home.js は中身を置きかえる。"""
        t = (ROOT / "index.html").read_text(encoding="utf-8")
        for name in ("STATIC-NEW", "STATIC-TOKUSHU"):
            self.assertEqual(t.count(f"<!-- {name}:BEGIN -->"), 1)
            self.assertEqual(t.count(f"<!-- {name}:END -->"), 1)
        tk = t[t.find('id="tokushu-list"'):t.find("</ul>", t.find('id="tokushu-list"'))]
        feats = bp.clean_features(bp.read_json(ROOT / "data" / "features.json", []))
        self.assertEqual(re.findall(r'href="/t/([^"]+)\.html"', tk), [f["slug"] for f in feats])
        for f in feats:
            self.assertTrue((ROOT / "t" / f"{f['slug']}.html").is_file())
        nw = t[t.find('id="new-list"'):t.find("</ul>", t.find('id="new-list"'))]
        ids = re.findall(r'href="/a/([^"]+)\.html"', nw)
        self.assertEqual(len(ids), min(bp.HOME_FRESH, len(self.items)))
        self.assertEqual(len(set(ids)), len(ids))
        by_id = {it["id"]: it for it in self.items}
        dates = [by_id[i]["date"] for i in ids]
        self.assertEqual(dates, sorted(dates, reverse=True))
        for i in ids:
            self.assertTrue((ROOT / "a" / f"{i}.html").is_file(), i)
        # いちばん新しい公開日の記事が先に入る
        newest = max(str(it.get("published_at") or "")[:10] for it in self.items)
        same = [it["id"] for it in self.items if str(it.get("published_at") or "")[:10] == newest]
        self.assertTrue(set(ids) <= set(same) or set(same) <= set(ids))
        js = (ROOT / "assets" / "home.js").read_text(encoding="utf-8")
        self.assertIn('$("#new-list").innerHTML = ', js)
        self.assertIn('$("#tokushu-list").innerHTML = ', js)


class CopyCase(unittest.TestCase):
    """一時フォルダのコピーで試す（本物の a/・data/ には触らない）。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="yk_pages_"))
        (self.tmp / "data").mkdir()
        for f in ("news.json", "local_news.json", "sources.json", "prefectures.json", "glossary.json", "pledges.json", "pref_sources.json"):
            shutil.copy(ROOT / "data" / f, self.tmp / "data" / f)
        for f in ("ministries.html", "local.html", "pledges.html"):
            shutil.copy(ROOT / f, self.tmp / f)
        (self.tmp / "drafts").mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class TestInCopy(CopyCase):

    def test_idempotent_and_delete_stale(self):
        r1 = bp.build(self.tmp)
        self.assertGreater(r1["written"], 0)
        self.assertEqual(bp.build(self.tmp)["written"], 0)  # 2回目は何も書きかえない
        for f in ("ministries.html", "local.html", "pledges.html"):  # 手書きのページは本物と同じ（印のあいだも含めて）
            self.assertEqual((self.tmp / f).read_bytes(), (ROOT / f).read_bytes(), f)
        self.assertEqual(set(r1["counts"]), {"a", "m", "p", "g", "t"})
        self.assertIn("https://yukensha.com/a/", r1["urls"])
        self.assertNotIn("https://yukensha.com/sitemap.xml", r1["urls"])
        news = json.loads((self.tmp / "data" / "news.json").read_text(encoding="utf-8"))
        gone = news.pop(0)
        (self.tmp / "data" / "news.json").write_text(json.dumps(news, ensure_ascii=False), encoding="utf-8")
        r3 = bp.build(self.tmp)
        self.assertEqual(r3["deleted"], [gone["id"] + ".html"])
        self.assertFalse((self.tmp / "a" / f"{gone['id']}.html").exists())
        self.assertTrue((self.tmp / "a" / "index.html").exists())
        self.assertNotIn(gone["id"], (self.tmp / "sitemap.xml").read_text(encoding="utf-8"))

    def test_home_static_idempotent(self):
        """index.html：2回作っても同じ。特集が0件なら #tokushu は hidden のまま・リンクなし。新着は 12本。"""
        shutil.copy(ROOT / "index.html", self.tmp / "index.html")
        bp.build(self.tmp)
        first = (self.tmp / "index.html").read_bytes()
        self.assertEqual(bp.build(self.tmp)["written"], 0)
        self.assertEqual((self.tmp / "index.html").read_bytes(), first)
        self.assertNotIn(b"\r\n", first)
        t = first.decode("utf-8")
        self.assertRegex(t, r'<section class="tokushu" id="tokushu"[^>]*\bhidden>')
        self.assertNotIn('href="/t/', t)
        self.assertEqual(len(re.findall(r'<li class="static-link"><a href="/a/', t)), bp.HOME_FRESH)
        put_sample(self.tmp)  # 特集を1件入れると hidden が外れ、リンクが入る
        t = (self.tmp / "index.html").read_text(encoding="utf-8")
        self.assertNotRegex(t, r'<section class="tokushu" id="tokushu"[^>]*\bhidden>')
        self.assertIn(f'href="/t/{SAMPLE_SLUG}.html"', t)
        self.assertEqual(bp.build(self.tmp)["written"], 0)

    def test_glossary_pages_optional(self):
        """data/glossary_pages.json（任意）があれば説明文と参考リンクを出す。無くても作れる。"""
        bp.build(self.tmp)
        gl = json.loads((self.tmp / "data" / "glossary.json").read_text(encoding="utf-8"))
        slugs = {f.stem for f in (self.tmp / "g").glob("*.html")}
        e = next(x for x in gl if bp.term_slug(x["term"]) in slugs)
        f = self.tmp / "g" / f"{bp.term_slug(e['term'])}.html"
        self.assertNotIn('class="g-intro"', f.read_text(encoding="utf-8"))
        extra = {e["term"]: {"intro": ["一つ目の<段落>。", "二つ目の段落。"], "refs": [{"title": "参考", "site": "どこか省", "url": "https://example.go.jp/x"}]}}
        (self.tmp / "data" / "glossary_pages.json").write_text(json.dumps(extra, ensure_ascii=False), encoding="utf-8")
        r = bp.build(self.tmp)
        t = f.read_text(encoding="utf-8")
        self.assertIn('<p class="g-intro">一つ目の&lt;段落&gt;。</p>', t)
        self.assertIn('href="https://example.go.jp/x"', t)
        self.assertIn(bp.page_url(f"g/{f.name}"), r["urls"])
        (self.tmp / "data" / "glossary_pages.json").write_text("[]", encoding="utf-8")  # 形が違っても止まらない
        bp.build(self.tmp)

    def test_bad_id_skipped(self):
        news = json.loads((self.tmp / "data" / "news.json").read_text(encoding="utf-8"))
        news[0]["id"] = "../evil"
        (self.tmp / "data" / "news.json").write_text(json.dumps(news, ensure_ascii=False), encoding="utf-8")
        r = bp.build(self.tmp)
        self.assertEqual(r["skipped"], ["../evil"])
        self.assertFalse((self.tmp / "evil.html").exists())

    def test_review_server_unpublish_commits_pages(self):
        rs = load("rs_copy", HERE / "review_server.py")
        if not rs.GIT:
            self.skipTest("git が見つからない")
        rs.ROOT = self.tmp
        rs.NEWS = self.tmp / "data" / "news.json"
        rs.LOCAL_NEWS = self.tmp / "data" / "local_news.json"
        rs.UNPUBLISHED = self.tmp / "drafts" / "unpublished.json"
        bp.build(self.tmp)
        for args in (("init", "-q"), ("config", "user.email", "t@example.com"), ("config", "user.name", "t"),
                     ("config", "core.autocrlf", "false"), ("add", "-A"), ("commit", "-q", "-m", "init")):
            rs.git(*args)
        gone = json.loads(rs.NEWS.read_text(encoding="utf-8"))[0]["id"]
        res = rs.manage({"unpublish": [gone]})
        self.assertEqual(res["unpublished"], 1)
        self.assertTrue(res["git"].startswith("保存しました"), res["git"])
        code, out = rs.git("show", "--name-status", "--format=", "HEAD")
        self.assertIn(f"D\ta/{gone}.html", out)
        self.assertIn("M\tsitemap.xml", out)
        self.assertIn("M\ta/index.html", out)
        self.assertIn("M\tfeed.xml", out)
        self.assertIn("M\tm/index.html", out)
        self.assertEqual(rs.git("status", "--porcelain", "--", *rs.PAGE_PATHS)[1], "")


class TestThinPages(CopyCase):
    """記事が MIN_ARTICLES_INDEX（3）件未満の g/・p/ は noindex・sitemap に入れない。増えれば次の build で戻る。
    data/glossary_pages.json に intro がある用語は1件でも index。"""
    NOINDEX = '<meta name="robots" content="noindex">'

    def state(self, rel):
        """(noindex か, sitemap にあるか)"""
        t = (self.tmp / rel).read_text(encoding="utf-8")
        sm = (self.tmp / "sitemap.xml").read_text(encoding="utf-8")
        return self.NOINDEX in t, f"<loc>{bp.page_url(rel)}</loc>" in sm

    def add_copies(self, it, n):
        """記事 it の写し（id だけ違う）を n 件足す。"""
        path = self.tmp / "data" / ("local_news.json" if "pref" in it else "news.json")
        data = json.loads(path.read_text(encoding="utf-8"))
        data += [dict(it, id=f"{it['id']}-copy{i}") for i in range(n)]
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def term_counts(self, r):
        n = {}
        for slugs in r["terms"].values():
            for s in slugs:
                n[s] = n.get(s, 0) + 1
        return n

    def test_terms(self):
        self.assertEqual(bp.MIN_ARTICLES_INDEX, 3)
        r = bp.build(self.tmp)
        n = self.term_counts(r)
        two = next(s for s, c in n.items() if c == 2)
        three = next(s for s, c in n.items() if c == 3)
        self.assertEqual(self.state(f"g/{two}.html"), (True, False))
        self.assertIn(bp.page_url(f"g/{two}.html"), r["noindex"])
        self.assertEqual(self.state(f"g/{three}.html"), (False, True))
        self.assertNotIn(bp.page_url(f"g/{three}.html"), r["noindex"])
        # 用語集の一覧はそのまま index で、薄いページへのリンクも残す
        idx = (self.tmp / "g" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn(self.NOINDEX, idx)
        self.assertIn(f'href="{bp.g_href(two)}"', idx)
        self.assertIn("<loc>https://yukensha.com/g/</loc>", (self.tmp / "sitemap.xml").read_text(encoding="utf-8"))
        # 記事が3件になれば、次の build で index・sitemap に戻る
        items = {it["id"]: it for it in json.loads((self.tmp / "data" / "news.json").read_text(encoding="utf-8"))
                 + json.loads((self.tmp / "data" / "local_news.json").read_text(encoding="utf-8"))}
        aid = next(a for a, ss in r["terms"].items() if two in ss)
        self.add_copies(items[aid], 1)
        r2 = bp.build(self.tmp)
        self.assertEqual(self.term_counts(r2)[two], 3)
        self.assertEqual(self.state(f"g/{two}.html"), (False, True))
        self.assertNotIn(bp.page_url(f"g/{two}.html"), r2["noindex"])

    def test_term_with_intro(self):
        r = bp.build(self.tmp)
        n = self.term_counts(r)
        gl = json.loads((self.tmp / "data" / "glossary.json").read_text(encoding="utf-8"))
        same = {}
        for x in gl:
            same[bp.term_slug(x["term"])] = same.get(bp.term_slug(x["term"]), 0) + 1
        e = next(x for x in gl if n.get(bp.term_slug(x["term"])) == 1 and same[bp.term_slug(x["term"])] == 1)  # -2 のつく語はさける
        rel = f"g/{bp.term_slug(e['term'])}.html"
        self.assertEqual(self.state(rel), (True, False))
        (self.tmp / "data" / "glossary_pages.json").write_text(json.dumps({e["term"]: {"intro": ["説明の段落。"]}}, ensure_ascii=False), encoding="utf-8")
        r = bp.build(self.tmp)
        self.assertEqual(self.state(rel), (False, True))  # intro があれば1件でも index
        self.assertNotIn(bp.page_url(rel), r["noindex"])
        (self.tmp / "data" / "glossary_pages.json").write_text(json.dumps({e["term"]: {"intro": ["  "], "refs": []}}, ensure_ascii=False), encoding="utf-8")
        bp.build(self.tmp)
        self.assertEqual(self.state(rel), (True, False))  # 空の intro は無いのと同じ

    def test_prefs(self):
        r = bp.build(self.tmp)
        local = json.loads((self.tmp / "data" / "local_news.json").read_text(encoding="utf-8"))
        count = {}
        for it in local:
            for p in dict.fromkeys([it["pref"], *(it.get("pref_also") or [])]):
                count[p] = count.get(p, 0) + 1
        thin = [p for p, c in count.items() if c < 3 and (self.tmp / "p" / f"{p}.html").is_file()]
        full = [p for p, c in count.items() if c >= 3 and (self.tmp / "p" / f"{p}.html").is_file()]
        self.assertTrue(thin)
        for p in thin:
            self.assertEqual(self.state(f"p/{p}.html"), (True, False), p)
        for p in full:
            self.assertEqual(self.state(f"p/{p}.html"), (False, True), p)
        # 都道府県の一覧・local.html はそのまま index で、リンクも残す
        for f in ("p/index.html", "local.html"):
            t = (self.tmp / f).read_text(encoding="utf-8")
            self.assertNotIn(self.NOINDEX, t, f)
            self.assertIn(f'href="/p/{thin[0]}.html"', t, f)
        # 3件になれば戻る
        pid = thin[0]
        it = next(x for x in local if x["pref"] == pid)
        self.add_copies(it, 3 - count[pid])
        r2 = bp.build(self.tmp)
        self.assertEqual(self.state(f"p/{pid}.html"), (False, True))
        self.assertNotIn(f"https://yukensha.com/p/{pid}.html", r2["noindex"])
        self.assertTrue(all(u.startswith(("https://yukensha.com/g/", "https://yukensha.com/p/", "https://yukensha.com/m/", "https://yukensha.com/a/"))
                            for u in r["noindex"]))  # a/ は字数の足りない記事（TestThinArticles）
        self.assertEqual(set(r["urls"]) & set(r["noindex"]), set())  # IndexNow に送る URL にも入れない


class TestThinArticles(CopyCase):
    """本文が ARTICLE_MIN_CHARS（600）字未満の記事ページは noindex,follow・sitemap と IndexNow から外す（feed・一覧のリンクは残す）。
    ★・特集の related_article_ids・data/index_keep.json の記事は字数が足りなくても出す。"""
    NOINDEX = '<meta name="robots" content="noindex,follow">'

    def state(self, aid):
        """(noindex か, sitemap にあるか)"""
        t = (self.tmp / "a" / f"{aid}.html").read_text(encoding="utf-8")
        sm = (self.tmp / "sitemap.xml").read_text(encoding="utf-8")
        return self.NOINDEX in t, f"<loc>https://yukensha.com/a/{aid}.html</loc>" in sm

    def items(self):
        return (json.loads((self.tmp / "data" / "news.json").read_text(encoding="utf-8"))
                + json.loads((self.tmp / "data" / "local_news.json").read_text(encoding="utf-8")))

    def test_article_chars(self):
        self.assertEqual(bp.ARTICLE_MIN_CHARS, 600)
        it = {"title": "題名は数えない", "summary": "あいう", "points": ["えお", 5], "explain": [{"q": "か", "a": "きく"}, "x"], "quotes": ["けこ"]}
        self.assertEqual(bp.article_chars(it), 3 + 2 + 1 + 2 + 2)
        self.assertEqual(bp.article_chars({"points": "文字", "explain": None}), 0)  # 形がおかしくても止まらない

    def test_thin_and_exceptions(self):
        r = bp.build(self.tmp)
        items = self.items()
        short = [it for it in items if bp.article_chars(it) < bp.ARTICLE_MIN_CHARS and it.get("featured") is not True]
        long = next(it for it in items if bp.article_chars(it) >= bp.ARTICLE_MIN_CHARS)
        star = next(it for it in items if bp.article_chars(it) < bp.ARTICLE_MIN_CHARS and it.get("featured") is True)
        self.assertGreater(len(short), 3)
        self.assertEqual(sorted(r["thin_articles"]), sorted(it["id"] for it in short))
        for it in short:
            self.assertEqual(self.state(it["id"]), (True, False), it["id"])
            self.assertIn(f"https://yukensha.com/a/{it['id']}.html", r["noindex"])
        self.assertEqual(self.state(long["id"]), (False, True))
        self.assertEqual(self.state(star["id"]), (False, True))  # ★は短くても出す
        self.assertEqual(set(r["urls"]) & set(r["noindex"]), set())  # IndexNow にも送らない
        # 一覧からのリンク・feed は残す。g/p/m の noindex（"noindex"）とは別の印
        idx = (self.tmp / "a" / "index.html").read_text(encoding="utf-8")
        self.assertIn(f'href="/a/{short[0]["id"]}.html"', idx)
        self.assertNotIn('name="robots"', idx)
        feed = (self.tmp / "feed.xml").read_text(encoding="utf-8")
        top = sorted(items, key=bp.sort_key, reverse=True)[:bp.FEED_MAX]
        in_feed = next(it for it in top if it in short)
        self.assertIn(f"https://yukensha.com/a/{in_feed['id']}.html", feed)
        # 特集の related_article_ids と data/index_keep.json の記事は出す
        a, b, c = short[0]["id"], short[1]["id"], short[2]["id"]
        (self.tmp / "data" / "features.json").write_text(json.dumps([sample_feature([a])], ensure_ascii=False), encoding="utf-8")
        (self.tmp / "data" / "index_keep.json").write_text(json.dumps([b]), encoding="utf-8")
        r2 = bp.build(self.tmp)
        self.assertEqual(self.state(a), (False, True))
        self.assertEqual(self.state(b), (False, True))
        self.assertEqual(self.state(c), (True, False))
        for x in (a, b):
            self.assertNotIn(f"https://yukensha.com/a/{x}.html", r2["noindex"])
            self.assertIn(f"https://yukensha.com/a/{x}.html", r2["urls"])  # 戻ったページは IndexNow に送る
        # index_keep.json の形がおかしくても止まらない（無いのと同じ）
        (self.tmp / "data" / "index_keep.json").write_text('{"x": 1}', encoding="utf-8")
        bp.build(self.tmp)
        self.assertEqual(self.state(b), (True, False))

    def test_local_links(self):
        """地方の記事・一覧のリンクは静的な p/<県>.html へ。local.html?p= に残るのは 3D のボタンだけ（nofollow）。"""
        bp.build(self.tmp)
        local = json.loads((self.tmp / "data" / "local_news.json").read_text(encoding="utf-8"))
        count = {}
        for it in local:
            for p in dict.fromkeys([it["pref"], *(it.get("pref_also") or [])]):
                count[p] = count.get(p, 0) + 1
        full = next(it for it in local if count[it["pref"]] >= bp.MIN_ARTICLES_INDEX)
        t = (self.tmp / "a" / f"{full['id']}.html").read_text(encoding="utf-8")
        self.assertIn(f'<a class="kicker-ministry" href="/p/{full["pref"]}.html">', t)
        self.assertIn(f'href="/p/{full["pref"]}.html">', t)  # 「〇〇の記事一覧」
        self.assertNotIn(f'"item": "https://yukensha.com/local.html', t)  # パンくずの JSON-LD も
        for f in generated_pages(self.tmp):
            for tag in re.findall(r'<a [^>]*href="/local\.html\?p=[^"]*"[^>]*>', f.read_text(encoding="utf-8")):
                self.assertIn('rel="nofollow"', tag, f.name)
        js = (ROOT / "assets" / "home.js").read_text(encoding="utf-8")
        self.assertIn("`a/${encodeURIComponent(it.id)}.html`", js)  # トップの新着カード（地方）は記事ページへ


class TestFeatures(CopyCase):
    """特集（t/）：一時フォルダのコピーにサンプルの特集を入れて試す。"""

    def ld_blocks(self, t):
        return [json.loads(x) for x in re.findall(r'<script type="application/ld\+json">\n(.*?)\n</script>', t, re.S)]

    def test_feature_page(self):
        r = put_sample(self.tmp)
        self.assertEqual(r["counts"]["t"], 1)
        f = json.loads((self.tmp / "data" / "features.json").read_text(encoding="utf-8"))[0]
        path = self.tmp / "t" / f"{SAMPLE_SLUG}.html"
        t = path.read_text(encoding="utf-8")
        p = Page()
        p.feed(t)
        p.close()
        self.assertEqual(p.h1_count, 1)
        self.assertEqual(p.h1, f["title"])
        self.assertIn("&lt;いつ・だれが決める&gt;", t)  # エスケープ
        self.assertEqual(p.canonical, f"https://yukensha.com/t/{SAMPLE_SLUG}.html")
        self.assertIn(f["lead"], t)
        # 目次 → 章の h2（見出しの無い章は出さない）・予定・よくある質問
        toc = re.search(r'<nav class="tk-toc".*?</nav>', t).group(0)
        anchors = re.findall(r'href="#([^"]+)"', toc)
        self.assertEqual(anchors, ["s1", "s2", "tk-timeline", "tk-faq"])
        for a in anchors:
            self.assertRegex(t, rf'<h2 class="tk-h2" id="{a}">')
        self.assertNotIn("見出しの無い章は出さない", t)
        self.assertIn('<ul class="points"><li>ポイント1</li><li>ポイント2</li></ul>', t)
        self.assertIn('参考：<a href="https://www.mof.go.jp/tax_policy/" target="_blank" rel="noopener">「税制改正の概要」（財務省）</a>', t)
        # 予定表：fixed=false だけ「予定・未確定」・日付の書き方・http でないリンクは出さない
        self.assertEqual(t.count('<span class="tk-plan">予定・未確定</span>'), 2)
        self.assertEqual(t.count('<tr class="is-plan">'), 2)
        self.assertIn("2026年12月中旬", t)
        self.assertIn('<time datetime="2026-12-19">2026年12月19日（土）</time></td>', t)
        self.assertIn("2027年1月", t)
        self.assertNotIn("javascript:", t)
        # よくある質問：h2 の下に h3 の問い。答えの無いものは出さない。FAQPage は付けない
        self.assertIn('<h3 class="tk-q">大綱はいつ決まる？</h3>', t)
        self.assertNotIn("答えの無い質問は出さない", t)
        self.assertNotIn("FAQPage", t)
        # 関連する記事：存在しない id は無視
        news = json.loads((self.tmp / "data" / "news.json").read_text(encoding="utf-8"))
        rel = re.search(r'id="ap-related">関連する記事</h2><ul class="ap-rel">(.*?)</ul>', t).group(1)
        self.assertEqual(re.findall(r'href="/a/([^"]+)\.html"', rel), [n["id"] for n in news[:2]])
        self.assertNotIn("no-such-article-id", t)
        # この特集に出てくる言葉：g/ のページがある言葉だけ
        words = re.search(r'id="ap-words">この特集に出てくる言葉</h2><ul class="g-terms">(.*?)</ul>', t).group(1)
        hrefs = re.findall(r'href="(/g/[^"]+)"', words)
        self.assertEqual(len(hrefs), 1)
        self.assertTrue((self.tmp / unquote(hrefs[0]).lstrip("/")).is_file())
        self.assertNotIn("用語集に無い言葉", t)
        # 最終更新・出典の注意書き・フッター・GoatCounter・用語ポップアップ
        self.assertIn("最終更新 <time datetime=\"2026-11-25T18:30:00+09:00\">2026年11月25日</time>", t)
        self.assertIn("出典はすべて公式ページ。", t)
        self.assertIn("をもとに有権者がまとめて作成", t)
        self.assertIn("誤りに気づいたら", t)
        self.assertIn('<a href="/a/">記事一覧</a>', t)
        self.assertIn(bp.GOATCOUNTER, t)
        self.assertIn('YG.apply(document.querySelector("article.item"))', t)
        self.assertIn('<article class="item tk-body"', t)
        self.assertIn('<li><a href="/t/" aria-current="page">特集</a></li>', t)
        # JSON-LD：Article と BreadcrumbList（トップ › 特集 › 題名）
        ld = self.ld_blocks(t)
        art = next(x for x in ld if x["@type"] == "Article")
        self.assertEqual(art["headline"], f["title"])
        self.assertEqual(art["datePublished"], f["published_at"])
        self.assertEqual(art["dateModified"], f["updated_at"])
        self.assertEqual(art["publisher"]["name"], "有権者")
        crumbs = next(x for x in ld if x["@type"] == "BreadcrumbList")
        self.assertEqual([c["name"] for c in crumbs["itemListElement"]], ["有権者", "特集", f["title"]])
        self.assertEqual(crumbs["itemListElement"][1]["item"], "https://yukensha.com/t/")
        desc = re.search(r'<meta name="description" content="([^"]*)">', t).group(1)
        self.assertLessEqual(len(html.unescape(desc)), bp.DESC_MAX)
        self.assertIn('<meta property="og:type" content="article">', t)
        self.assertNotIn('name="robots"', t)

    def test_index_sitemap_feed(self):
        put_sample(self.tmp)
        idx = (self.tmp / "t" / "index.html").read_text(encoding="utf-8")
        self.assertIn(f'href="/t/{SAMPLE_SLUG}.html"', idx)
        self.assertIn("最終更新 <time", idx)
        self.assertNotIn('name="robots"', idx)
        # 2件目（古い方）を足すと、一覧は新しい順
        feats = json.loads((self.tmp / "data" / "features.json").read_text(encoding="utf-8"))
        old = dict(feats[0], slug="older-one", title="古い特集", published_at="2026-10-01T09:00:00+09:00", updated_at="")
        (self.tmp / "data" / "features.json").write_text(json.dumps(feats + [old], ensure_ascii=False), encoding="utf-8")
        bp.build(self.tmp)
        idx = (self.tmp / "t" / "index.html").read_text(encoding="utf-8")
        self.assertLess(idx.find(f"/t/{SAMPLE_SLUG}.html"), idx.find("/t/older-one.html"))
        self.assertIn("2026年10月1日", idx)  # updated_at が無ければ published_at
        tree = ET.parse(self.tmp / "sitemap.xml")
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        lm = {e.find("s:loc", ns).text: e.findtext("s:lastmod", None, ns) for e in tree.getroot().findall("s:url", ns)}
        self.assertEqual(lm["https://yukensha.com/t/"], "2026-11-25T18:30:00+09:00")
        self.assertEqual(lm[f"https://yukensha.com/t/{SAMPLE_SLUG}.html"], "2026-11-25T18:30:00+09:00")
        self.assertEqual(lm["https://yukensha.com/t/older-one.html"], "2026-10-01T09:00:00+09:00")
        a = "{http://www.w3.org/2005/Atom}"
        entries = ET.parse(self.tmp / "feed.xml").getroot().findall(a + "entry")
        ids = [e.find(a + "id").text for e in entries]
        self.assertIn(f"https://yukensha.com/t/{SAMPLE_SLUG}.html", ids)
        self.assertEqual(len([u for u in ids if "/a/" in u]), 50)
        pubs = [e.find(a + "published").text for e in entries if "/t/" in e.find(a + "id").text]
        self.assertEqual(pubs, sorted(pubs, reverse=True))

    def test_removed_feature_deleted(self):
        r = put_sample(self.tmp)
        self.assertIn(f"https://yukensha.com/t/{SAMPLE_SLUG}.html", r["urls"])
        page = self.tmp / "t" / f"{SAMPLE_SLUG}.html"
        self.assertTrue(page.exists())
        self.assertEqual(bp.build(self.tmp)["written"], 0)  # 2回目は何も書きかえない
        r = put_sample(self.tmp, on=False)
        self.assertFalse(page.exists())
        self.assertIn(f"t/{SAMPLE_SLUG}.html", r["removed"])
        self.assertTrue((self.tmp / "t" / "index.html").exists())
        self.assertIn('<meta name="robots" content="noindex">', (self.tmp / "t" / "index.html").read_text(encoding="utf-8"))
        sm = (self.tmp / "sitemap.xml").read_text(encoding="utf-8")
        self.assertNotIn("/t/", sm)
        self.assertNotIn("/t/", (self.tmp / "feed.xml").read_text(encoding="utf-8"))

    def test_bad_features_skipped(self):
        bad = [{"slug": "../evil", "title": "x", "published_at": "2026-11-01"}, {"slug": "index", "title": "x", "published_at": "2026-11-01"},
               {"slug": "no-date", "title": "x"}, {"slug": "no-title", "published_at": "2026-11-01"}, "文字だけ",
               {"slug": "ok-one", "title": "OK", "published_at": "2026-11-01"}, {"slug": "OK-ONE", "title": "重複", "published_at": "2026-11-02"}]
        (self.tmp / "data" / "features.json").write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
        r = bp.build(self.tmp)
        self.assertEqual(r["counts"]["t"], 1)
        self.assertEqual(sorted(f.name for f in (self.tmp / "t").glob("*.html")), ["index.html", "ok-one.html"])
        self.assertFalse((self.tmp / "evil.html").exists())

    def test_fmt_when(self):
        self.assertEqual(bp.fmt_when("2026-12-中旬"), "2026年12月中旬")
        self.assertEqual(bp.fmt_when("2026-12-19"), "2026年12月19日（土）")
        self.assertEqual(bp.fmt_when("2026-1-5"), "2026年1月5日（月）")
        self.assertEqual(bp.fmt_when("2027-01"), "2027年1月")
        self.assertEqual(bp.fmt_when("2026-02-30"), "2026-02-30")  # 無い日はそのまま
        self.assertEqual(bp.fmt_when("2026-13-01"), "2026-13-01")
        self.assertEqual(bp.fmt_when("年末<b>"), "年末&lt;b&gt;")
        self.assertEqual(bp.fmt_when(None), "")

    def test_malformed_fields_do_not_crash(self):
        """手で書いた特集の欄の形がおかしくても build は止まらない（その欄を出さないだけ）。"""
        f = dict(sample_feature(), sections=[{"h2": "章", "paragraphs": 5, "points": "文字", "refs": {"url": "x"}}, "文字", 3],
                 timeline=[{"date": "2026-02-30", "event": "無い日"}, {"date": 20261201, "event": "数字"}, "x"],
                 faq="文字", related_article_ids=7, related_terms=1, tags="税")
        (self.tmp / "data" / "features.json").write_text(json.dumps([f], ensure_ascii=False), encoding="utf-8")
        r = bp.build(self.tmp)
        self.assertEqual(r["counts"]["t"], 1)
        t = (self.tmp / "t" / f"{SAMPLE_SLUG}.html").read_text(encoding="utf-8")
        self.assertIn('<h2 class="tk-h2" id="s1">章</h2>', t)
        self.assertIn("2026-02-30", t)
        self.assertNotIn('datetime="2026-02-30"', t)
        self.assertNotIn('id="tk-faq"', t)

    def test_publish_feature_no_push(self):
        pf = load("publish_feature", HERE / "publish_feature.py")
        rs = load("rs_pf", HERE / "review_server.py")
        if not rs.GIT:
            self.skipTest("git が見つからない")
        bp.build(self.tmp)
        rs.ROOT = self.tmp
        for args in (("init", "-q"), ("config", "user.email", "t@example.com"), ("config", "user.name", "t"),
                     ("config", "core.autocrlf", "false"), ("add", "-A"), ("commit", "-q", "-m", "init")):
            rs.git(*args)
        d = sample_feature()
        d.pop("published_at")
        d.pop("updated_at")
        (self.tmp / "drafts" / "features").mkdir(parents=True)
        draft = self.tmp / "drafts" / "features" / f"{SAMPLE_SLUG}.json"
        draft.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        with mock.patch.object(pf, "load_tool", wraps=pf.load_tool) as lt, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(pf.main([SAMPLE_SLUG, "--no-push"], root=self.tmp), 0)
            self.assertNotIn(mock.call("indexnow"), lt.call_args_list)  # --no-push なら IndexNow もしない
        feats = json.loads((self.tmp / "data" / "features.json").read_text(encoding="utf-8"))
        self.assertEqual([f["slug"] for f in feats], [SAMPLE_SLUG])
        first = feats[0]["published_at"]
        self.assertTrue(bp.W3C.match(first))
        self.assertTrue((self.tmp / "t" / f"{SAMPLE_SLUG}.html").is_file())
        code, out = rs.git("log", "-1", "--format=%s")
        self.assertEqual(out, f"特集を公開：{d['title']}")
        code, out = rs.git("show", "--name-status", "--format=", "HEAD")
        for x in ("A\tdata/features.json", f"A\tt/{SAMPLE_SLUG}.html", "M\tt/index.html", "M\tsitemap.xml", "M\tfeed.xml", "M\tllms.txt"):
            self.assertIn(x, out)
        # 特集へのリンクで変わった記事ページ（a/）と llms.txt も同じコミットに入る（作業ツリーに残らない）
        self.assertEqual(rs.git("status", "--porcelain", "--", "a", "llms.txt")[1], "")
        self.assertEqual(rs.git("remote")[1], "")
        # 書き直し：同じ slug は置きかえ。published_at は最初のまま、updated_at は新しく
        d["title"] = "【サンプル】書き直した題名"
        draft.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        msg = pf.publish(SAMPLE_SLUG, self.tmp, push=False, now="2099-01-02T03:04:05+09:00")
        self.assertIn("書き直し", msg)
        feats = json.loads((self.tmp / "data" / "features.json").read_text(encoding="utf-8"))
        self.assertEqual(len(feats), 1)
        self.assertEqual(feats[0]["published_at"], first)
        self.assertEqual(feats[0]["updated_at"], "2099-01-02T03:04:05+09:00")
        self.assertIn("書き直した題名", (self.tmp / "t" / f"{SAMPLE_SLUG}.html").read_text(encoding="utf-8"))
        self.assertIn(b"\n", (self.tmp / "data" / "features.json").read_bytes())
        self.assertNotIn(b"\r\n", (self.tmp / "data" / "features.json").read_bytes())
        # おかしい下書き・無い下書きは何も変えずに止まる
        before = (self.tmp / "data" / "features.json").read_bytes()
        draft.write_text(json.dumps(dict(d, sections=[]), ensure_ascii=False), encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(pf.main([SAMPLE_SLUG, "--no-push"], root=self.tmp), 1)
            self.assertEqual(pf.main(["nai-slug", "--no-push"], root=self.tmp), 1)
            self.assertEqual(pf.main(["../evil", "--no-push"], root=self.tmp), 1)
        self.assertEqual(out.getvalue().count("公開しませんでした"), 3)
        self.assertEqual((self.tmp / "data" / "features.json").read_bytes(), before)


class TestFeatureLinks(unittest.TestCase):
    """記事 → 特集のリンク（features_of）と llms.txt。サイト全体は作らない（速い）。"""

    def setUp(self):
        self.gl = bp.Glossary([{"term": t, "aliases": [], "short": "x"} for t in ("閣議決定", "鳥インフルエンザ", "疑似患畜", "予備費", "概算要求")])
        self.items = [{"id": f"a{i}", "title": f"記事{i}", "date": "2026-12-01", "ministry": "maff"} for i in range(20)]
        self.terms = {it["id"]: ["閣議決定"] for it in self.items}  # 閣議決定は全部の記事に出る（よくある言葉）
        self.terms["a1"] += ["鳥インフルエンザ", "疑似患畜"]
        self.terms["a2"] += ["鳥インフルエンザ"]
        self.terms["a3"] += ["概算要求"]
        self.feats = [{"slug": "tori", "title": "鳥インフル特集", "lead": "一文目。二文目。",
                       "related_terms": ["鳥インフルエンザ", "疑似患畜", "予備費", "閣議決定"], "related_article_ids": ["a5"]},
                      {"slug": "yosan", "title": "予算特集", "related_terms": ["概算要求", "閣議決定"]}]

    def test_features_of(self):
        fo = bp.features_of(self.items, self.feats, self.terms, self.gl)
        self.assertEqual([f["slug"] for f in fo["a1"]], ["tori"])   # 2語重なる
        self.assertEqual(fo["a2"], [])                               # 言葉の多い特集で1語だけ → 付けない
        self.assertEqual([f["slug"] for f in fo["a3"]], ["yosan"])  # 言葉の少ない特集（閣議決定を除くと1語）は1語でよい
        self.assertEqual([f["slug"] for f in fo["a5"]], ["tori"])   # related_article_ids に入っている
        self.assertEqual(fo["a9"], [])                               # 閣議決定だけでは付かない
        h = bp.features_html(fo["a1"])
        self.assertIn('href="/t/tori.html"', h)
        self.assertIn("一文目。", h)
        self.assertNotIn("二文目", h)
        self.assertEqual(bp.features_html([]), "")

    def test_llms_txt(self):
        ctx = bp.Ctx([{"id": "maff", "name": "農林水産省"}], [])
        s = bp.llms_txt(self.items, self.feats, ctx)
        self.assertTrue(s.startswith("# 有権者"))
        self.assertIn("https://yukensha.com/t/tori.html", s)
        self.assertIn("https://yukensha.com/a/a0.html", s)
        self.assertEqual(s.count("/a/a"), 20)
        # 題名の [ ] や改行・CR で llms.txt のリンクの形が崩れない
        self.items[0]["title"] = "題名[1]\n2行目"
        self.items[0]["summary"] = "要約\r\nつづき"
        s = bp.llms_txt(self.items, self.feats, ctx)
        self.assertNotIn("\r", s)
        self.assertIn("- [題名［1］ 2行目](https://yukensha.com/a/a0.html): 2026-12-01・農林水産省。要約 つづき", s)
        self.assertIn("(https://yukensha.com/t/tori.html): 一文目。\n", s)

    def test_first_sentence(self):
        self.assertEqual(bp.first_sentence("一文目。二文目。"), "一文目。")
        self.assertEqual(bp.first_sentence("いつから？"), "いつから？")
        self.assertEqual(bp.first_sentence("あ" * 80), "あ" * 70 + "…")
        self.assertEqual(bp.first_sentence("   "), "")
        self.assertEqual(bp.first_sentence(["x"]), "")


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if sys.argv[1:] in (["--sample"], ["--sample-off"]):
        # 見た目の確認用：data/features.json にサンプルの特集を入れて（--sample-off で消して）作り直す
        r = put_sample(ROOT, on=sys.argv[1] == "--sample")
        print(f"特集 {r['counts']['t']}件で作り直しました。" + (f" → http://localhost:5655/t/{SAMPLE_SLUG}.html" if sys.argv[1] == "--sample" else ""))
        sys.exit(0)
    unittest.main(verbosity=2)
