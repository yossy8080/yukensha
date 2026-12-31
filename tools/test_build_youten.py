"""tools/build_youten.py のテスト：check_entry（blocks の検査）・エスケープ・古い形の後方互換・はみ出しの検出・
--drafts（下書きの試し作り）。

使い方: python -m unittest tools/test_build_youten.py
（はみ出しの検出のテストは Edge・Chrome が無ければ飛ばす）
"""
import copy
import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("build_youten", HERE / "build_youten.py")
by = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(by)

OLD = {"head": "<b>見出し</b>　後半", "lines": ["1&2", "2", "3"], "rows": [["<i>", '"x"']] * 3, "bottom": "x", "src": "s"}

ZU = {"head": "防衛の追加財源、どうやって集める？", "src": "財務省", "blocks": [
    {"type": "wariai", "parts": [{"label": "約5分の4", "sub": "歳出改革など", "value": 4},
                                 {"label": "約5分の1", "sub": "税制措置", "value": 1, "color": "accent"}],
     "note": "税＝法人課税を含む"},
    {"type": "jikei", "steps": [{"d": "12月11日", "t": "新しい\n計画"}, {"d": "12月15日", "t": "説明", "now": True},
                                {"d": "来週", "t": "発表"}]},
    {"type": "note", "text": "補足"},
]}

ALL_TYPES = [
    {"type": "nagare", "nodes": [{"who": "国", "big": "520億円", "what": "特別交付税"},
                                 {"who": "県", "big": "基金", "what": "積み立て", "accent": True}]},
    {"type": "taiwa", "mid": "12月15日", "left": {"name": "A", "items": ["a1"]}, "right": {"name": "B", "items": ["b1", "b2"]},
     "both": {"head": "確認", "text": "同盟"}},
    {"type": "bars", "title": "内訳", "items": [{"label": "予算案", "value": 21, "text": "21件"},
                                              {"label": "意見書案", "value": 1, "text": "1件"}]},
    {"type": "kazu", "title": "t", "cards": [{"label": "", "big": "41件"}, {"label": "議員", "big": "4件", "sub": "s", "accent": True}]},
    {"type": "wariai", "title": "合計\n756億円", "parts": [{"label": "うち地震", "value": 681.8}, {"label": "", "value": 75.1, "color": "gray"}]},
]


def with_block(b):
    e = copy.deepcopy(ZU)
    e["blocks"] = [b]
    return e


class TestCheckEntry(unittest.TestCase):
    def ok(self, e):
        by.check_entry("id", e)

    def ng(self, e, word=None):
        with self.assertRaises(by.YoutenError) as cm:
            by.check_entry("id", e)
        if word:
            self.assertIn(word, str(cm.exception))

    def test_good(self):
        self.ok(ZU)
        for b in ALL_TYPES:
            self.ok(with_block(b))
        self.ok(OLD)  # 古い形もそのまま通る

    def test_entry(self):
        self.ng([], "オブジェクト")
        self.ng({**ZU, "head": ""}, "head")
        self.ng({k: v for k, v in ZU.items() if k != "src"}, "src")
        self.ng({**ZU, "blocks": []}, "1〜3")
        self.ng({**ZU, "blocks": ZU["blocks"] + [{"type": "note", "text": "x"}]}, "1〜3")
        self.ng({**ZU, "blocks": "x"}, "1〜3")
        self.ng({**ZU, "blocks": ["x"]}, "オブジェクト")

    def test_unknown_type(self):
        self.ng(with_block({"type": "pie", "parts": []}), "知らない type")
        self.ng(with_block({"text": "x"}), "知らない type")

    def test_wariai(self):
        p = {"label": "a", "value": 1}
        self.ng(with_block({"type": "wariai", "parts": [p]}), "2〜5")
        self.ng(with_block({"type": "wariai", "parts": [p] * 6}), "2〜5")
        self.ng(with_block({"type": "wariai", "parts": [p, {"label": "b", "value": 0}]}), "value")
        self.ng(with_block({"type": "wariai", "parts": [p, {"label": "b", "value": "3"}]}), "value")
        self.ng(with_block({"type": "wariai", "parts": [p, {"label": "b", "value": True}]}), "value")
        self.ng(with_block({"type": "wariai", "parts": [p, {"value": 2}]}), "label")
        self.ng(with_block({"type": "wariai", "parts": [p, {"label": "b", "value": 2, "color": "red"}]}), "color")
        self.ng(with_block({"type": "wariai", "parts": [p, p], "title": 3}), "title")

    def test_jikei(self):
        s = {"d": "1日", "t": "x"}
        self.ng(with_block({"type": "jikei", "steps": [s, s]}), "3〜5")
        self.ng(with_block({"type": "jikei", "steps": [s] * 6}), "3〜5")
        self.ng(with_block({"type": "jikei", "steps": [s, s, {"d": "1日"}]}), "{d, t}")

    def test_nagare(self):
        n = {"who": "a", "big": "b", "what": "c"}
        self.ng(with_block({"type": "nagare", "nodes": [n]}), "2〜3")
        self.ng(with_block({"type": "nagare", "nodes": [n] * 4}), "2〜3")
        self.ng(with_block({"type": "nagare", "nodes": [n, {"who": "a", "big": "", "what": "c"}]}), "who, big, what")

    def test_taiwa(self):
        t = ALL_TYPES[1]
        self.ng(with_block({**t, "mid": ""}), "mid")
        self.ng(with_block({**t, "left": {"name": "A", "items": []}}), "left")
        self.ng(with_block({**t, "right": {"items": ["x"]}}), "right")
        self.ng(with_block({**t, "both": {"head": "h"}}), "both")

    def test_bars(self):
        i = {"label": "a", "value": 1, "text": "1件"}
        self.ng(with_block({"type": "bars", "items": [i]}), "2〜6")
        self.ng(with_block({"type": "bars", "items": [i, {"label": "b", "value": -1, "text": "x"}]}), "value")
        self.ng(with_block({"type": "bars", "items": [i, {"label": "b", "value": 1}]}), "text")
        self.ng(with_block({"type": "bars", "items": [{**i, "value": 0}] * 2}), "ぜんぶ0")

    def test_kazu(self):
        c = {"label": "a", "big": "1件"}
        self.ng(with_block({"type": "kazu", "cards": [c]}), "2〜4")
        self.ng(with_block({"type": "kazu", "cards": [c] * 5}), "2〜4")
        self.ng(with_block({"type": "kazu", "cards": [c, {"label": "b"}]}), "big")
        self.ng(with_block({"type": "kazu", "cards": [c, {"big": "x", "sub": 1}]}), "sub")
        self.ok(with_block({"type": "kazu", "cards": [c, {"big": "x"}]}))  # label は無くてもよい

    def test_note(self):
        self.ng(with_block({"type": "note", "text": "  "}), "text")

    def test_old_shape(self):
        self.ng({**OLD, "lines": ["1"]}, "lines")
        self.ng({**OLD, "rows": [["a"]] * 3}, "rows")
        self.ng({k: v for k, v in OLD.items() if k != "bottom"}, "bottom")


class TestFill(unittest.TestCase):
    def test_escape_blocks(self):
        evil = '<script>alert("x")</script>&'
        blocks = [
            {"type": "wariai", "parts": [{"label": evil, "sub": evil, "value": 1}, {"label": evil, "value": 1}], "note": evil},
            {"type": "jikei", "steps": [{"d": evil, "t": evil}] * 3},
            {"type": "taiwa", "mid": evil, "left": {"name": evil, "items": [evil]}, "right": {"name": evil, "items": [evil]},
             "both": {"head": evil, "text": evil}},
            {"type": "nagare", "nodes": [{"who": evil, "big": evil, "what": evil}] * 2},
            {"type": "bars", "title": evil, "items": [{"label": evil, "value": 1, "text": evil}] * 2},
            {"type": "kazu", "title": evil, "cards": [{"label": evil, "big": evil, "sub": evil}] * 2},
            {"type": "note", "text": evil},
        ]
        e = {"head": evil, "src": evil, "blocks": blocks}
        for b in blocks:
            by.check_entry("id", {**e, "blocks": [b]})
        page = by.fill_zukai(by.ZUKAI.read_text(encoding="utf-8"), e, evil, "2026-12-16")
        self.assertNotIn("<script>alert", page)
        self.assertIn("&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;&amp;", page)
        self.assertNotIn("{{", page)

    def test_newline_and_date(self):
        page = by.make_page(ZU, "財務省", "2026-12-15")
        self.assertIn("新しい<br>計画", page)
        self.assertIn("2026年12月15日", page)
        self.assertIn('<span class="min">財務省</span>', page)
        self.assertIn('<span class="hp">防衛の追加財源、どうやって集める？</span>', page)
        self.assertIn('class="st now"', page)
        self.assertIn('class="sg accent"', page)
        self.assertIn('style="flex:4 1 0"', page)
        self.assertIn("出典：財務省の発表", page)
        self.assertEqual(page.count('<div class="blk '), 3)

    def test_br_escapes_first(self):
        self.assertEqual(by.br("a<b>\nc&"), "a&lt;b&gt;<br>c&amp;")

    def test_bars_width(self):
        page = by.make_page(with_block(ALL_TYPES[2]), "島根県", "2026-12-15")
        self.assertIn("width:100.000%", page)
        self.assertIn("width:4.762%", page)

    def test_old_shape_uses_old_template(self):
        page = by.make_page(OLD, "外務省", "2026-12-16")
        self.assertIn('<span class="hp">&lt;b&gt;見出し&lt;/b&gt;</span>　<span class="hp">後半</span>', page)
        self.assertIn("<li>1&amp;2</li>", page)
        self.assertIn('<td class="l">&lt;i&gt;</td><td class="ar">→</td><td>&quot;x&quot;</td>', page)
        self.assertIn("12月16日", page)
        self.assertNotIn("2026年", page)
        dark = by.fill(by.TEMPLATE.read_text(encoding="utf-8"), OLD, "外務省", "2026-12-16")
        self.assertEqual(by.make_page(OLD, "外務省", "2026-12-16", paper=False), dark)  # 前の紺の画像の hash が有効なまま
        self.assertEqual(page, dark.replace("</style>", by.PAPER_CSS + "</style>", 1))

    def test_hash_changes_with_content(self):
        a = by.entry_hash(by.make_page(ZU, "財務省", "2026-12-15"))
        self.assertEqual(a, by.entry_hash(by.make_page(copy.deepcopy(ZU), "財務省", "2026-12-15")))
        self.assertNotEqual(a, by.entry_hash(by.make_page(ZU, "財務省", "2026-12-16")))
        self.assertNotEqual(a, by.entry_hash(by.make_page({**ZU, "head": "x"}, "財務省", "2026-12-15")))

    def test_bad_date(self):
        with self.assertRaises(ValueError):
            by.make_page(ZU, "財務省", "2026-13-40")
        with self.assertRaises(by.YoutenError):
            by.make_page(ZU, "財務省", None)

    def test_placeholder_in_text_is_not_replaced(self):
        page = by.make_page({**ZU, "head": "{{blocks}}"}, "財務省", "2026-12-15")
        self.assertIn('<span class="hp">{{blocks}}</span>', page)
        self.assertEqual(page.count('<div class="blk '), 3)

    def test_blank_label_hidden(self):
        page = by.make_page(with_block(ALL_TYPES[3] | {"cards": [{"label": "  ", "big": "1件"}, {"big": "2件"}]}), "s", "2026-12-15")
        self.assertNotIn('class="kl', page)

    def test_infinity_rejected(self):
        with self.assertRaises(by.YoutenError):
            by.check_entry("id", with_block({"type": "bars", "items": [{"label": "a", "value": float("inf"), "text": "x"}] * 2}))


@unittest.skipUnless(by.find_browser(), "Edge・Chrome が無い")
class TestRender(unittest.TestCase):
    """本物のブラウザで：収まるものは OK、はみ出すものは OVERFLOW（YoutenError）。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="yk_test_youten_"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def render(self, e):
        return by.render(by.find_browser(), by.make_page(e, "財務省", "2026-12-15"), self.tmp / "o.webp", self.tmp)

    def test_fits_and_small_part_goes_below(self):
        e = with_block({"type": "wariai", "parts": [{"label": "ほとんど", "sub": "大きい部分", "value": 97},
                                                     {"label": "少し", "sub": "小さい部分", "value": 3, "color": "accent"}]})
        self.assertEqual(self.render(e), 0)
        self.assertTrue((self.tmp / "o.webp").exists())

    def test_two_small_parts_do_not_collide(self):
        e = with_block({"type": "wariai", "parts": [{"label": "ほとんど", "value": 90},
                                                     {"label": "少し目", "sub": "小さい", "value": 5, "color": "accent"},
                                                     {"label": "少し目2", "sub": "小さい", "value": 5, "color": "gray"}]})
        self.assertEqual(self.render(e), 0)

    def test_mixed_kazu_fits(self):
        # 1枚は折り返しが要る・1枚は折れない数字：そろえて縮めれば収まる
        e = with_block({"type": "kazu", "cards": [{"label": "a", "big": "1兆2,345億6,789万円"},
                                                   {"label": "b", "big": "長い説明のある大きい文字がここに入る"},
                                                   {"label": "c", "big": "3件"}, {"label": "d", "big": "4件"}]})
        self.assertIn(self.render(e), range(5))

    def test_too_tall_is_overflow(self):
        long = "とても長い文章がここに入ります" * 3
        e = {**ZU, "blocks": [ALL_TYPES[1] | {"left": {"name": "A", "items": [long] * 4}}, {"type": "note", "text": long},
                               {"type": "note", "text": long}]}
        with self.assertRaises(by.YoutenError):
            self.render(e)

    def test_too_wide_is_overflow(self):
        e = with_block({"type": "wariai", "title": "とても長い見出し" * 6, "parts": [{"label": "a", "value": 1}, {"label": "b", "value": 1}]})
        with self.assertRaises(by.YoutenError):
            self.render(e)


class TestDrafts(unittest.TestCase):
    """--drafts：下書きの府省・県と日付で drafts/youten_preview/ に作る。a/img には書かない（撮るところは差し替え）。"""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="yk_test_youten_drafts_"))
        for d in ("data", "drafts"):
            (self.root / d).mkdir()
        self.put("data/sources.json", [{"id": "mof", "name": "財務省"}])
        self.put("data/prefectures.json", [{"id": "tokyo", "name": "東京都"}])
        self.put("data/news.json", [])
        self.put("drafts/drafts.json", [{"id": "d-mof", "date": "2026-12-19", "ministry": "mof"},
                                        {"id": "d-local", "date": "2026-11-03", "scope": "local", "pref": "tokyo"},
                                        {"id": "d-bad", "date": "2026-12-19", "ministry": "mof"}])
        self.put("drafts/youten_drafts.json", {"d-mof": ZU, "d-local": with_block(ALL_TYPES[2]),
                                               "d-bad": with_block({"type": "pie"}), "nai": ZU})
        self.pages = {}
        self._render, self._find = by.render, by.find_browser

        def fake_render(browser, page_html, out, tmp):
            self.pages[out] = page_html
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(b"webp")
            if "@@OVER@@" in page_html:
                raise by.YoutenError("はみ出しました（OVERFLOW）")
            return 0
        by.render, by.find_browser = fake_render, lambda: "browser"

    def tearDown(self):
        by.render, by.find_browser = self._render, self._find
        shutil.rmtree(self.root, ignore_errors=True)

    def put(self, rel, data):
        (self.root / rel).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def test_build_drafts(self):
        r = by.build_drafts(self.root, log=lambda s: None)
        prev = self.root / "drafts" / "youten_preview"
        self.assertEqual(sorted(a for a, _ in r["made"]), ["d-local", "d-mof"])
        errs = dict(r["errors"])
        self.assertEqual(errs["nai"], "下書きにありません")
        self.assertIn("知らない type", errs["d-bad"])
        self.assertIn("財務省", self.pages[prev / "d-mof-youten.webp"])
        self.assertIn("2026年12月19日", self.pages[prev / "d-mof-youten.webp"])
        self.assertIn("東京都", self.pages[prev / "d-local-youten.webp"])
        self.assertIn("2026年11月3日", self.pages[prev / "d-local-youten.webp"])
        self.assertTrue((prev / "d-mof-youten.webp").exists())
        self.assertFalse((self.root / "a").exists())  # 公開済みの a/img には書かない

    def test_overflow_and_exit_code(self):
        self.put("drafts/youten_drafts.json", {"d-mof": {**ZU, "head": "@@OVER@@"}})
        r = by.build_drafts(self.root, log=lambda s: None)
        self.assertEqual(r["errors"], [("d-mof", "はみ出しました（OVERFLOW）")])
        root = by.ROOT
        by.ROOT = self.root
        try:
            self.assertEqual(by.main(["--drafts"]), 1)
            self.put("drafts/youten_drafts.json", {"d-mof": ZU})
            self.assertEqual(by.main(["--drafts"]), 0)
        finally:
            by.ROOT = root
        self.assertFalse((self.root / "a").exists())

    def test_bad_id(self):
        self.put("drafts/drafts.json", [{"id": "../x", "date": "2026-12-19", "ministry": "mof"}])
        self.put("drafts/youten_drafts.json", {"../x": ZU})
        r = by.build_drafts(self.root, log=lambda s: None)
        self.assertIn("ファイル名", dict(r["errors"])["../x"])
        self.assertEqual(self.pages, {})


class TestFeatures(TestDrafts):
    """特集：data/youten_features.json → t/img/。変わっていなければ作り直さない。無い特集・形の誤りはその1件だけ失敗。"""
    test_build_drafts = test_overflow_and_exit_code = test_bad_id = None

    def test_build_features(self):
        self.put("data/features.json", [{"slug": "yosan", "updated_at": "2026-12-25T10:00:00+09:00"}, {"slug": "bad"}])
        self.put("data/youten_features.json", {"yosan": ZU, "bad": with_block({"type": "pie"}), "nai": ZU})
        r = by.build_features(self.root, log=lambda s: None)
        out = self.root / "t" / "img" / "yosan-youten.webp"
        self.assertEqual([a for a, _ in r["made"]], ["yosan"])
        self.assertEqual(sorted(dict(r["errors"])), ["bad", "nai"])
        self.assertIn("2026年12月25日", self.pages[out])
        self.assertIn("特集", self.pages[out])
        r = by.build_features(self.root, only="yosan", log=lambda s: None)
        self.assertEqual((r["made"], r["skipped"], r["errors"]), ([], ["yosan"], []))

    def test_no_file(self):
        self.assertEqual(by.build_features(self.root)["made"], [])
        self.assertFalse((self.root / "t").exists())


class TestRealData(unittest.TestCase):
    def test_data_youten_features_json_is_valid(self):
        p = HERE.parent / "data" / "youten_features.json"
        if not p.exists():
            self.skipTest("data/youten_features.json が無い")
        for slug, e in json.loads(p.read_text(encoding="utf-8")).items():
            by.check_entry(slug, e)

    def test_data_youten_json_is_valid(self):
        p = HERE.parent / "data" / "youten.json"
        if not p.exists():
            self.skipTest("data/youten.json が無い")
        for aid, e in json.loads(p.read_text(encoding="utf-8")).items():
            by.check_entry(aid, e)


if __name__ == "__main__":
    unittest.main()
