# 有権者

官邸・各府省の発表を、出典リンクつきで要約して載せるサイト。評価は入れない（評価は今後「オピニオン」に分ける）。

## デザイン（2026-12〜 紙面のデザイン）
- 「思想が強そう」と見られないように、生成りの紙・墨・細い罫線のニュートラルなデザインにした。日の丸・朱・明朝・夜空と光の演出はやめた。日本らしさは、差し色の藍1色・和紙の地・縦書きの題字・青海波の帯・漢数字の見出し札・府省の1文字の札で出す（朱印・筆文字は使わない）。
- 色と書体は `assets/shinbun.css`（全ページで最後に読み込む）の `:root` で決める。ほかの CSS の変数（`--text` `--glow` `--serif` など）はここで置き換わる。新しいページにもこの1行を入れる（build_pages.py のページは自動で入る）。
- トップと公約チェッカーの 3D は止めている（`assets/home.js`・`assets/pledges.js` の `USE_3D = false`）。地方の日本地図は 3D のまま、色だけ紙の色（`assets/map3d.js` の `PAL`。夜の配色は `NIGHT`）。
- 記事はカードの輪（hall.js）ではなく1件ずつのページ（`a/`）、府省は一覧ページ（`m/`）で読む。前のリンク `#a=` `#m=` は home.js・local.js がそのページへ移す。
- また来たくなる仕掛け：`assets/visit.js`（全ページ）が、前回の訪問の時刻と読んだ記事をこの端末の localStorage にだけ記録する（送信しない。privacy.html に記載）。トップは「本日の紙面（日付・号数。2026-10-17 創刊が第1号）」「前回から◯件の新着」「NEW／既読の印」「これからの予定（features.json の timeline から今日以降を近い順に6件）」。記事・特集のページには共有ボタン（LINE・X・コピー・スマホの共有メニュー）。`manifest.webmanifest` + `assets/icon-*.png` でスマホのホーム画面に追加できる。
- 3D のコード（scene3d.js など）は消していないので、`USE_3D` を true にして shinbun.css を外せば前の見た目に戻せる。

## 毎日の流れ
1. Hermes（毎朝の定期実行）が `python tools/collect.py` で新着を集める → `drafts/candidates.json`
   - 地方は `python tools/collect_local.py` → `drafts/local_candidates.json`（下の「毎日の地方ニュース」）
2. Hermes が大切なものを選び、元のページを読んで要約 → `drafts/drafts.json`（下書き）
3. Roy が「確認ページを開く.cmd」をダブルクリック → http://localhost:5600/review で「公開する／公開しない」を選ぶ
4. 公開したものだけ `data/news.json` に入り、サイトに出る（gitにコミット。GitHubとつなげば自動で公開）
   - 地方の下書き（`"scope": "local"`）は `data/local_news.json` に入る（下の「地方（都道府県）」を参照）

## フォルダ
- `index.html` トップ（夜の海と天の川のスクロールページ。府省ごとの章 → 物体をひらくと記事ビュー） / `ministries.html` 省庁別 / `local.html` 地方（3D の日本地図から都道府県を選ぶと、その県の記事が並ぶ。`?p=県id` でその県を直接開ける。下の「地方（都道府県）」を参照） / `pledges.html` 公約チェッカー（直近の衆院選で各党が約束したことと、その後の行動。点は2つ：達成率＝公約の条件 `terms` の met＝yes/part/no と `limit`（direction は判定なし）、国会での行動＝ `diet` の say（沿う発言のあった日数、2まで）と act（bill/paper/vote/none）、against があれば半分。式は `assets/pledges.js` と `tools/build_pages.py` の2か所で同じにする。`data/pledges.json` から `assets/pledges.js` + `pledges.css` で組み立てる。`#p=公約id` で詳細を直接開ける。3D の配色は `?v=a/b/c` の試作。いちばん下の「公約の一覧（文字だけで見る）」は検索用に build_pages.py が `<!-- STATIC-PLEDGES -->` のあいだに入れる） / `opinion.html` オピニオン（準備中） / `about.html` このサイトについて
  - `assets/home.js` + `home.css` トップの組み立て・スクロール演出 / `assets/hall.js` + `hall.css` 記事ビュー（`index.html#m=府省id`、`#a=記事id` で直接開ける）
  - 3D（Three.js r170 を CDN から。WebGL2 が使えない・読み込みに失敗・「動きを減らす」設定のときは CSS の明朝1文字のエンブレムに切り替わる）
    - `assets/scene3d.js` 全体のまとめ（カメラ・スクロールとの対応・クリック判定）
    - `assets/models3d.js` 府省を表す物体の形（プリミティブ・押し出し・Lathe・Tube で手作り。外部のモデルファイルは使わない）
    - `assets/morph3d.js` 光の粒子でできた物体と、府省から府省への変形（天の川に巻き込まれて渦を巻き、次の形に集まる）
    - `assets/galaxy3d.js` + `band3d.js` 天の川の帯（星・星雲のにじみ・塵の筋・府省の節）/ `assets/sea3d.js` 夜の海と空
  - `tools/models.html` 物体の一覧（確認用。`http://localhost:…/tools/models.html` で全部の形を並べて見られる）
  - `assets/glossary.js` + `glossary.css` + `data/glossary.json` 用語ポップアップ（難しい用語の簡単な説明。語を足すときは glossary.json に追加）
  - `assets/glyphs.json` 象徴の1文字の字形（`python tools/make_glyphs.py フォント.ttf` で作る。今のトップの 3D では使っていない）
- `data/sources.json` 集める発表元の一覧（府省を足すときはここに追加。`emblem` = フォールバック用の1文字、`model` = トップの 3D の物体。下の表を参照）
- `data/news.json` 公開済みの記事 / `data/features.json` 公開済みの特集（下の「特集」）
- `drafts/` 下書き・候補（gitに入れない）
- `assets/photos/` 記事の写真（下の「写真」を参照）
- `tools/collect.py` 新着集め / `tools/collect_local.py` 地方（47都道府県）の新着集め（下の「毎日の地方ニュース」） / `tools/fetch_page.py` 本文の取り出し / `tools/fetch_photo.py` 写真の取り込み / `tools/review_server.py` + `tools/review.html` 確認ページ（`python tools/check_review_local.py` で地方の振り分けを一時フォルダのコピーで確認できる）

## 記事ごとのページ（`a/`）
Google が記事を1件ずつ検索に出せるように、記事ごとに本文の入ったふつうの HTML を置いている（`#a=記事id` のリーダーは JS で組み立てるので、検索には1件ずつ載らない）。
- `a/<記事id>.html` 1記事1ページ（https://yukensha.com/a/<記事id>.html）。題名・要約・写真（確認済みのものだけ）・背景の説明・ポイント・出典、検索用の canonical・OGP・JSON-LD。「3Dの記事ビューで読む」で今までのリーダーへ
- `a/index.html` 全記事の一覧（新しい順・月ごと）。全ページのフッターの「記事一覧」からリンク
- 記事のページの下に「この記事に出てくる言葉」（用語集へのリンク）と「関連する記事」4件（同じ用語 ×3 + 同じタグ ×2 + 同じ府省・県 ×1 の点数。同点は新しい記事）。背景の説明の問いと「今回のポイント」は検索のために `<h2>`（見た目は前と同じ）
- 作るのは `tools/build_pages.py`（`data/` の JSON を読むだけ。書き込まない）。見た目は `assets/style.css` + `assets/article.css`
- **確認ページで公開・修正・非公開に戻すと自動で作り直して一緒にコミットする**（下の m/ p/ g/・feed・sitemap も）。非公開にした記事のページは消える
- 手で作り直すとき：`python tools/build_pages.py`（変わったファイルだけ書く。続けて2回動かすと2回目は「書きかえ 0ファイル」）。確認：`python tools/test_build_pages.py`
- 記事が3件未満（`MIN_ARTICLES_INDEX`）の `g/`・`p/`・`m/` の個別ページは `<meta name="robots" content="noindex">` にして sitemap.xml・IndexNow から外す（薄いページで評価を下げないため。ページとサイト内のリンクは残す）。`data/glossary_pages.json` に intro がある用語は1件でも検索に出す。記事が3件に増えれば次の作り直しで自動的に戻る
- 記事ページ `a/<id>.html` は、本文（summary + points + explain の q・a + quotes）が600字未満（`ARTICLE_MIN_CHARS`）なら `<meta name="robots" content="noindex,follow">` にして sitemap.xml・IndexNow から外す（feed.xml と一覧からのリンクは残す）。ただし `featured: true`・特集（`data/features.json`）の `related_article_ids` にある記事・`data/index_keep.json` にある記事は出す。`data/index_keep.json` は任意で、記事 id の文字列の配列（例 `["2026-11-18-mof-xxx", …]`。Hermes が Search Console で表示のあった記事から作る）。書き足して600字を超えれば次の作り直しで自動的に戻る
- 記事ビューの「リンクをコピー」はこのページの URL をコピーする
- ホームへのリンクはどのページも `/`（`/index.html` にしない。同じページが2つの URL に分かれないように）

## 府省別（`m/`）・都道府県別（`p/`）
- `m/<府省id>.html` 記事が1件以上ある府省ごとに、その府省の記事を新しい順にすべて（`also` に入っている記事も）。`m/index.html` 府省の一覧（記事の数・いちばん新しい記事）
- `p/<県id>.html` 記事が1件以上ある都道府県ごと（`pref_also` の記事も）。`p/index.html` 47都道府県を地方ごとに（記事のある県だけリンク）
- 記事のページのパンくず・「〇〇の記事一覧」はここへ。`ministries.html?m=…`・`local.html?p=…` を開いたときは、JS が canonical をこのページに変える
- `ministries.html`・`local.html` の下（フッターの上）の `<!-- STATIC-LIST:BEGIN -->`〜`<!-- STATIC-LIST:END -->` に、build_pages.py が文字だけの一覧を入れる（印のあいだは手で直さない。作り直すと消える）

## 用語集（`g/`）
- `g/<用語>.html` `data/glossary.json` の語のうち、公開中の記事（題名・要約・背景の説明・ポイント・発言）に1回以上出てくる語だけ。探し方は `assets/glossary.js` と同じ（長い語が先・英字の略語は前後が英数字でないときだけ）
- ファイル名：英数字だけの語は小文字・空白はハイフン（JC-STAR → `jc-star.html`）、ほかは語のまま（`\/:*?"<>|#%&` と空白は消す）。重なったら `-2`。リンクは % で表す
- 中身：よみ・短い説明（`short`）・「くわしく」の公式ページ・その語が出てくる記事・関連する言葉（同じ記事によく出てくる語 8つまで）。`g/index.html` はよみの最初の字で あ行〜わ行・英数字 に分ける
- **`data/glossary_pages.json` は任意**（Hermes が書く、もっとくわしい説明）。形：`{"用語": {"intro": ["段落", …], "refs": [{"title", "site", "url"}]}}`。あれば説明文と参考リンクを足す。無くても作れる
- glossary.json に無い語（例：JC-STAR）のページはできない。ページを作りたい語は glossary.json に足す

## 特集（`t/`）
検索が増える時期（12月の税制改正大綱・予算案など）の前に出す、1テーマ1ページのまとめ。記事より長く、背景・これからの予定・よくある質問・関連する記事を1ページに入れる。
- `data/features.json` 公開中の特集（最初は `[]`）。1件の形：
  `{slug, title, lead, peak, status, published_at, updated_at, sections: [{h2, paragraphs: [], points: [], refs: [{title, site, url}]}], timeline: [{date, event, fixed, ref_url}], faq: [{q, a, ref_url}], related_article_ids: [], related_terms: [], tags: []}`
  - `timeline` の `date` は `2026-12-19`・`2026-12`・`2026-12-中旬` のどれでもよい（2026年12月19日（土）・2026年12月・2026年12月中旬 と出る）。`fixed` が `true` でないものは「予定・未確定」の印がつく
  - `related_article_ids` のうち公開中でない id は出さない。`related_terms` は用語集のページ（`g/`）がある言葉だけ「この特集に出てくる言葉」に出る
  - `peak`（検索が増える時期のメモ）と `status` はページには出ない
- 下書き：`drafts/features/<slug>.json`（同じ形。`published_at`・`updated_at` は無くてよい）
- **公開（Roy の OK のあと）**：`python tools/publish_feature.py <slug>` → data/features.json に入れる（同じ slug は置きかえ。`published_at` は最初のまま、`updated_at` は今）→ ページを作り直す → `data/features.json t sitemap.xml feed.xml` をコミット「特集を公開：<題名>」→ push → IndexNow。`--no-push` ならコミットまで。下書きの形がおかしいときは何も変えずに止まる
- できるページ：`t/<slug>.html`（題名・リード・目次・章・これからの予定の表・よくある質問（h2/h3。FAQPage の schema は付けない）・関連する記事・この特集に出てくる言葉・最終更新・出典の注意書き。JSON-LD は Article と BreadcrumbList（有権者 › 特集 › 題名）。用語ポップアップも効く）と `t/index.html`（新しい順の一覧。特集が0件のあいだは noindex）
- feed.xml に特集も入る（記事のあいだに published_at の順）。sitemap.xml には特集が1件以上あるときだけ `/t/` と各特集が入る。data/features.json から消した特集のページは作り直しで消える
- トップの「新着」のすぐ下に「特集」の入口（`#tokushu`。新しい3件。0件なら出ない）。どのページのメニューにも「特集」（`/t/`）
- 見た目は `assets/article.css` の `.tk-…`（スマホでは予定の表を縦に積む・印刷では目次を消してリンクの URL を出す）

### 特集の見た目をサンプルで確かめる
1. `python tools/test_build_pages.py --sample` … data/features.json にサンプルの特集（【サンプル】…）を1件入れて作り直す（ほかの特集には触らない）
2. `python -m http.server 5655` → http://localhost:5655/t/sample-tokushu.html ・ http://localhost:5655/t/ ・ http://localhost:5655/ （トップの「特集」の欄）。スマホの幅は開発者ツールで 390px にする。印刷は Ctrl+P
3. 見終わったら **必ず** `python tools/test_build_pages.py --sample-off`（サンプルを消して作り直す）→ `git status` でサンプルが残っていないことを確かめる（コミットしない）

## feed.xml・sitemap.xml
- `feed.xml` 国と地方の新しい記事 50件 + 特集（Atom 1.0。id は記事・特集のページの URL）。どのページの `<head>` にも `<link rel="alternate" type="application/atom+xml" … href="/feed.xml">`
- `sitemap.xml` 決まった7ページ + `/a/` + 全記事 + `/m/` `/p/` `/g/` とその中のページ + 特集があれば `/t/` と各特集（feed.xml は入れない）。lastmod はそのページに載っている記事のいちばん新しい更新日時（特集は updated_at）。robots.txt はそのまま

## IndexNow（Bing などにすぐ知らせる）
- 鍵：`cd11b7311202af032809200bf75680c1`（公開してよいもの）。サイトの一番上の `cd11b7311202af032809200bf75680c1.txt` に鍵だけを書いてある（消さない）
- 確認ページで公開・修正・非公開に戻して **push できたあと**に、その記事・その府省（県）の一覧・記事に出てくる用語のページ・`/`・`/a/`・`/feed.xml` と、作り直しで中身が変わったページを自動で送る（`tools/indexnow.py`）。送れなくても公開は止まらない（結果は確認ページのメッセージの最後に出る）
- 手で送る：`python tools/indexnow.py --all`（sitemap.xml の全部）・`--urls URL …`（指定した URL）・`--dry-run`（送らずに表示だけ）

## 地方（都道府県）
`local.html` は「日本地図（3D）→ 都道府県を押す → その県の記事の一覧 → 記事」のページ。記事を開くと国の記事と同じリーダー（`assets/hall.js`、`#a=記事id`）で、用語ポップアップ・写真・背景の説明・出典もそのまま出る。
- `data/prefectures.json` 47都道府県の表：`id`（ローマ字。hokkaido, aomori, … tokyo, … okinawa）・`code`（JIS の 01〜47）・`name`（東京都）・`name_short`（東京）・`region`（北海道・東北／関東／中部／近畿／中国／四国／九州・沖縄）
- `data/local_news.json` 公開済みの地方の記事（最初は `[]`）。形は `data/news.json` と同じで、`ministry` の代わりに `pref`（都道府県id）、`also` の代わりに `pref_also: []`（任意。ほかの県にも出す）、`site` は「〇〇県ホームページ」
- `data/pref_sources.json` 47都道府県の公式サイトと情報源：`{id, name, site, home, terms, terms_url, photo_ok, note, feeds: [...]}`
  - `terms` はそのサイトの再利用の決まりの一行まとめ、`terms_url` はその決まりのページ。`photo_ok` が `true` なのは北海道（『CC-BY』表示のあるページだけ）と新潟県（オープンデータ利用規約で CC BY 4.0。ヘッダー写真・第三者の著作物は除く）だけ。和歌山県（CC BY 4.0 互換）・岡山県（PDL1.0）は文章は再利用できるが写真は規約の対象外なので `false`。ほかは全部「引用の範囲」なので `false`
  - `feeds` の1件：`{url, kind, label, parser?, …}`。`kind` は `rss`（RSS 1.0/2.0）・`atom`・`html`・`json`
  - `html` の `parser`：`dated`（ふつうの一覧。リンクと日付を上から順に読み、リンクには直前の日付をつける。日付のつかないリンクは捨てる）・`links`（日付のない一覧。上から `max_items` 件）。`json` の `parser`：`fukui_kintone`（福井県の kViewer）・`nagasaki_json`（長崎県の press.json）
  - しぼり込み：`start` / `end`（この文字列から／までだけ読む）・`link`（URL の正規表現）・`skip`（落とすタイトルの正規表現）・`date_after: true`（日付がリンクのあとにある一覧）・`date_from_url`（URL の8桁から日付）・`encoding`（静岡県は `cp932`）・`cookies: true`（愛知県）
  - 新着（全体）しかない県（岩手・福島・熊本・大分・鹿児島・沖縄）は `"exclude": "@noise"` で入札・募集・採用・イベント・講座・パブコメ結果などを落とす（`@noise` の中身は collect_local.py の `NOISE`。`"@noise|ほかの語"` のように足せる）。`include`（`include_on: "url"` で URL に対して）で残すものだけにもできる
  - 月別ページの県：URL に `{yyyy}` `{yy}` `{mm}` `{m}` `{fy}`（年度）`{fy_reiwa}`（令和の年度）を書くと、その月の URL を作る（茨城・石川・島根・広島・神奈川）。URL が作れない県は `discover: {url, start?, until?, text}` で索引ページからその月のリンクを探す（秋田・和歌山。秋田は `until` で次の年度の見出しの手前までだけ探し、月初めに去年の同じ月を拾わない）。対象の期間が月をまたぐと先月のページも読む
  - **毎年4月に見直す**：沖縄県の報道発表ページは年度ごとに URL が変わる（2026年度 = `/press/1039382/`）。古いままでもエラーにならないので、4月に新しい年度の URL に書き換える
  - **栃木県・東京都の RSS は使わない**（RSS を使った再配布・サイト構築を規約で断っている・事前申請が必要）。HTML の一覧から見出しとリンクだけ拾う
- 下書き：`drafts/drafts.json` に `"scope": "local"` と `"pref": "tokyo"` を付けて入れる。管理ページでは「地方・東京都」の印が付き、公開すると `data/local_news.json` に入る（`news.json` には入らない）。都道府県 id が間違っていると何も保存せずにエラーになる。公開済みタブは「国・地方」で絞り込める
- 見本：`local.html?sample=1` のときだけ `drafts/local_sample.json` の【サンプル】の記事も出す（drafts/ は git に入らないので公開サイトには出ない。確認サーバー 5600 は drafts/ を見せないので、見本を見るときは `python -m http.server 5655` で開いて http://localhost:5655/local.html?sample=1 。見本のファイルは PC の中だけにある）
- 下書きは `"scope": "local"` が必須（`pref` だけでは国の記事として news.json に入る。管理ページの「地方・〇〇県」の印も scope で決まる）
- 3D：`assets/map3d.js`（three.js r170 を CDN から。47都道府県を1つの形にまとめて描く）・`assets/prefmap.js`（地図データの読み込みと、押した点がどの県かの判定）・`assets/local.js` + `local.css`（ページの組み立て）。WebGL2 が使えないときは平らな SVG の地図、下に 47都道府県の一覧（キーボード・読み上げ用）
- 検索用には記事のある県ごとに `p/<県id>.html` を作る（上の「府省別・都道府県別」）。`local.html?p=県id` を開くと canonical はそのページに変わる（記事の無い県は `local.html?p=県id` のまま）

### 毎日の地方ニュース
1. `python tools/collect_local.py` で47都道府県の新着を集める → `drafts/local_candidates.json`（`{pref, pref_name, title, url, date, source_label, site}`。既に見た URL は `drafts/local_seen.json` に残り、二度と出ない）
   - `--days 3`（初期値。何日前まで）・`--pref tokyo,kanagawa`（県をしぼる）・`--dry-run`（書き込まずに候補を表示）・`--max-seconds 600`（全体の時間の上限）・`--report ファイル`（表示をファイルにも書く）
   - 最後に県ごとに「新着 N（一覧 M件・除外 K件）」と、失敗した feed の理由を出す。どこかが失敗しても終了コードは 0（ほかの県は続ける）。「0件（読み取れない・形が変わった？）」が出たら、そのサイトの作りが変わったので `pref_sources.json` の `start`・`link` などを直す
   - 「注意: 一覧の N件が全部期間内」は、その一覧に載る件数が少なく、それより前の分が見えていないという意味（1日休むと取りこぼすことがある）。毎日取れば問題ない
   - 候補・既読のファイルは一時ファイルに書いてから置き換える（途中で切れても壊れない）。壊れていたら止まって知らせる
   - 行儀よく：リクエストは1つずつ・1秒あける・1回20秒で打ち切り。47都道府県で50回ほど、1分ほどで終わる
   - 愛知県は bot 対策（Imperva）があり、続けて取ると弾かれる。cookie を持って1回だけ取り、弾かれたら「bot 対策で弾かれた」と出して飛ばす（再試行しない。次の日にまた取れる）
   - 鹿児島県の記者発表一覧・沖縄県の報道発表ページは日付がないので、上から数件を「日付なし」で出す（初回は少し古いものも混ざる）
   - 福井県（kViewer）は詳細ページの URL が取るたびに変わるので、既読はレコードの番号（`fukui-kviewer:番号`）で覚える
2. 候補から、**1県につき1日1〜3件**、有権者に関係の深いものを選ぶ：知事の会見・発言、予算（補正予算を含む）、条例・計画、災害・事故・感染症、新しい制度の開始、県の不祥事・処分。表彰式・イベント・募集・入札・統計の定期発表は原則選ばない。何もない日は0件でよい
3. 元のページ（PDF のこともある）を読んで、`drafts/drafts.json` に `"scope": "local"`・`"pref": "県id"` を付けた下書きを書く（形は国の下書きと同じ）
   - **要約は自分の言葉で書く**。ほとんどの県は「引用の範囲」でしか使えないので、本文を写したり言い換えただけの文にしない
   - 引用するときは1〜2文までの短いものにして、「引用」と分かるように「」で囲み、出典（県名・ページ名・URL）を付ける
   - `site` は「〇〇県ホームページ」、`url` は県の公式ページ（PDF のときは PDF の URL）
   - 写真は `pref_sources.json` の `photo_ok` が `true` の県だけ（北海道・新潟県）。その場合も、そのページの表示（北海道は『CC-BY』表示）と、肖像や第三者の写真でないことを確かめる。`false` の県は写真なし
4. 国と同じく確認ページ（5600）で公開を選ぶと `data/local_news.json` に入る

### 地図のデータとクレジット
- `data/prefmap.json`（約65KB）は `python tools/make_prefmap.py 元のTopoJSON data/prefmap.json` で作る。元は [スマートニュース メディア研究所「japan-topography」](https://github.com/smartnews-smri/japan-topography) の都道府県ファイル（`data/municipality/topojson/s0010/prefectures.json`）で、これは国土交通省「国土数値情報（行政区域データ）」（2021年）を簡素化したもの
- 国土数値情報の行政区域データ（2021年）はオープンデータ（政府標準利用規約2.0版。CC BY 4.0 互換、商用も可）。加工したことと出典を書く決まりなので、`local.html` のフッターに次のとおり書いている：
  「地図：「国土数値情報（行政区域データ）」（国土交通省）（https://nlftp.mlit.go.jp/ksj/gml/datalist/KsjTmplt-N03-2021.html）をもとに有権者が加工して作成」
  （国が作ったように見える書き方はしない。japan-topography 側はクレジット不要だが、念のため名前を出している）
- 加工の内容：境界線をさらに簡単にした・とても小さい島を省いた・東京都の小笠原諸島など北緯30度より南の島を省いた・沖縄県と奄美（鹿児島県）の島々を左上の枠に移した
- 県章などの公式マークは使わない

## トップの 3D の物体（`data/sources.json` の `model`）
公式ロゴ・紋章（桐紋など）と赤十字のマークは権利の問題があるので使わず、その府省を代表する「物」で表しています。
差し替えるときは、sources.json の `model` を下のキーのどれかに変えるだけです（新しい形を足すときは `assets/models3d.js` の `BUILD` に追加）。

| id | 府省 | model | 物体 |
|---|---|---|---|
| hatsugen | 総理・官房長官の発言 | diet | 国会議事堂（中央の塔と階段状のピラミッド屋根、左右に翼棟） |
| kantei | 首相官邸 | kantei | 首相官邸の建物（ガラス張りの低層棟と、大きく張り出した水平の庇） |
| cao | 内閣府 | compass | 羅針盤（方位磁針） |
| digital | デジタル庁 | phone | スマートフォン（画面に格子状のアイコン） |
| soumu | 総務省 | tower | 電波塔（格子の鉄塔とアンテナ） |
| moj | 法務省 | scales | 天秤 |
| mofa | 外務省 | globe | 地球儀（経線・緯線・陸地と台座） |
| mof | 財務省 | coins | 積み重ねた硬貨 |
| mext | 文部科学省 | book | 開いた本 |
| mhlw | 厚生労働省 | heart | 手のひらに乗ったハート（十字は使わない） |
| maff | 農林水産省 | rice | 稲穂 |
| meti | 経済産業省 | gear | 噛み合う歯車 |
| mlit | 国土交通省 | bridge | アーチ橋 |
| env | 環境省 | leaf | 葉（葉脈つき） |
| mod | 防衛省 | shield | 盾（武器は出さない） |

`hidden` の府省（国会会議録）はトップに出ないので `model` はありません。

## 写真
記事には写真を付けられます（`photos` 欄・任意）。写真のファイルは `assets/photos/<記事id>-1.jpg` のように置きます。
```
"photos": [{"src": "assets/photos/<記事id>-1.jpg", "alt": "写っているものの説明（日本語）",
            "credit": "写真：首相官邸ホームページ", "page_url": "写真が載っている公式ページのURL",
            "license": "PDL1.0", "people": true,
            "ok_license": false, "ok_people": false}]
```
- **サイトに出る条件**：`ok_license` が true、かつ（`people` が false か `ok_people` が true）。確認が済んでいない写真は news.json に入っていても出ない
- `ok_license`（ライセンスOK）・`ok_people`（人物OK）は Roy が管理ページでチェックする。Hermes は false のまま入れる
- 1枚目は見出しのすぐ下、2枚目からはポイントの下に出る。写真の下にクレジットと「出典ページ ↗」のリンク
- 書き直しの下書きに `photos` 欄が無いときは、公開中の記事の写真（確認の結果も）をそのまま引き継ぐ。写真を全部外すときは `"photos": []`
- 公開・修正を保存すると、どれかの記事が使っている `assets/photos/` のファイルだけ git に入る（使っていない写真は入らない）
- 取ってくる：`python tools/fetch_photo.py 画像のURL assets/photos/<記事id>-1.jpg --referer 写真が載っているページ`（手元のファイルでも可）。長い辺1600px・JPEG・EXIFなしにして「OK 幅x高さ バイト数」と出る（`width` `height` を photos に書いておくと読み込み中に文字がずれない）
- **使ってよい写真**：首相官邸・各府省のサイトの写真で、PDL1.0 または政府標準利用規約（2.0版）で使えるものだけ。クレジットは「写真：〇〇ホームページ」と書く
- **使わない写真**：通信社・報道機関・第三者のクレジットが付いた写真（例：「写真：共同通信」）、ロゴ・紋章・シンボルマーク。JAXA の写真は事前の許可が必要なので使わない

## 要点画像
記事ごとに1枚、「この記事の要点」をまとめた画像（1600×900・WebP）を作る。Google の画像検索に出すため（記事のページ・og:image・画像サイトマップに入る）。今は `data/youten.json` に書いた記事だけ（無い記事は今までどおり）。
- 書く場所：`data/youten.json`（`{"記事id": {...}}`。記事 id は news.json か local_news.json にあるもの）
  ```
  "2026-12-16-mof-katayama-kaiken-boei-zaigen": {"head": "見出し（25字まで。長いと2行）", "src": "財務省",
    "blocks": [ {"type": "wariai", ...}, {"type": "jikei", ...} ]}
  ```
  **図解（blocks）**：文字を並べるのではなく、図で流れ・割合を見せる。ブロックは1〜3個で、上から順に縦に並ぶ。見本は `yukensha-docs/youten-zu/`
  | type | 形 | 見た目 |
  |---|---|---|
  | `wariai` | `{title?, parts:[{label, sub?, value, color?}] (2〜5), note?}` | 割合の帯。value は幅の比（0より大きい数）。color は `"accent"`（オレンジ）か `"gray"`。title があると左に見出し・右に細い帯。label が空ならその区切りは文字なし。帯に文字が入らない区切りは、文字が帯の下に出る |
  | `jikei` | `{steps:[{d, t, now?}] (3〜5)}` | 横の時系列。`now: true` はオレンジ |
  | `nagare` | `{nodes:[{who, big, what, accent?}] (2〜3)}` | 箱を ➜ でつなぐ（お金・手続きの流れ）。accent はオレンジ枠 |
  | `taiwa` | `{mid, left:{name, items[1〜4]}, right:{name, items[1〜4]}, both:{head, text}}` | だれが何を（左右の箱・まん中に日時・下に「ふたりで確認したこと」） |
  | `bars` | `{title?, items:[{label, value, text}] (2〜6)}` | 横棒グラフ。value に比例（最大が一番長い）。text は棒の右、入らなければ棒の中 |
  | `kazu` | `{title?, cards:[{label, big, sub?, accent?}] (2〜4)}` | 数字カードを横に並べる。label が空なら出さない。big が長いと組ごとにそろえて少し縮め、それでも入らなければ折り返す |
  | `note` | `{text}` | 小さめの補足（グレー） |

  文字の中の `\n` は改行。文字はすべてエスケープして入る。知らない type・個数の違い・必須の項目が無いと「失敗 <id>: …」で止まる。
  **古い形**（`{"head", "lines": [3行], "rows": [["項目", "中身"] x3], "bottom", "src"}`）もそのまま作れる（`tools/youten_template.html`）。
  見出しに全角の空白を入れると、2行になるときはそこで折れる。府省・県の名前と日付は記事から入る
- 作る：`python tools/build_youten.py`（無い・変わった分だけ。`--force` で全部、`--id 記事id` で1件）→ `python tools/build_pages.py`。確認ページで公開すると両方とも自動で動く（画像が作れなくても公開は止まらない）
- できるもの：`a/img/<記事id>-youten.webp`（できあがりの HTML の hash は `a/img/youten-hash.json`）。見た目は図解が `tools/youten_zukai.html`、古い形が `tools/youten_template.html`（BIZ UDPゴシック。色は 2026-12-22 から紙の配色＝`tools/build_youten.py` の `PAPER_CSS`。前に作った紺の画像は、中身を直すか `--id`・`--force` で作り直すまでそのまま。Edge の headless で撮る）。見出しは 64px 以上・図の中の文字は 38px 以上（スマホでは約0.24倍で見られる）
- 入りきらないときは余白 → 見出し → 図の文字の順に段階的に小さくする（図解は最大4段。下限は見出し56px・文字34px。「文字を〇段小さくしました」と出る）。それでも入らない（下・横にはみ出す・文字どうしが重なる）と「失敗 <id>: はみ出しました（OVERFLOW）」と出る（ほかの記事は作り続ける。その記事の画像は前のまま残るので、文字を短くして作り直す）
- **毎日の流れ**（新しい下書きにも要点画像を付ける）
  1. 毎日の下書き作り（Hermes の cron）が、`drafts/drafts.json` の下書きと一緒に図データを `drafts/youten_drafts.json`（`{"下書きid": {...}}`。形は `data/youten.json` と同じ）に書く
  2. `python tools/build_youten.py --drafts` で試し作り：下書きの府省・県と日付を使って `drafts/youten_preview/<id>-youten.webp` を作る（公開済みの `a/img/` には書かない）。はみ出し・形の誤り・下書きに無い id は「失敗 <id>: …」と出る（終了コード 1）。直したらもう一度
  3. 管理ページ（`python tools/review_server.py` → 下書きタブ）の各下書きに「この記事の要点（公開すると記事に付きます）」として画像が出る（押すと原寸）。画像が無い下書きには出ない
  4. 「公開する」を押すと、その下書きの図データが `drafts/youten_drafts.json` から `data/youten.json` に移り（同じ id は上書き。書き直しの公開も同じ）、いつもどおり `a/img/` に画像ができて公開のコミットに入る。「公開しない」にした下書きの図データは消える。`drafts/youten_drafts.json` が無い・壊れていても公開は止まらない
- テスト：`python -m unittest tools/test_build_youten.py tools/test_review_server_security.py`
- **特集にも付く**：図データは `data/youten_features.json`（`{"slug": {...}}`。形は記事と同じ）、画像は `t/img/<slug>-youten.webp`。新しい特集は `drafts/youten_features/<slug>.json`（図データ1件だけ）を書いてから `python tools/publish_feature.py <slug>` で公開すると、画像も一緒に付く（無い・作れないときは注意が出て、特集の公開は続く）
- 記事のページ（`a/`）では見出しのすぐ下（押すと画像だけを開く）、`index.html#a=…`・`local.html#a=…` の記事ビューでも同じ場所に出る（`data/youten.json` にある記事だけ）

## ルール
- 一次情報（政府の発表）だけを使う。新聞記事の本文は使わない
- 全記事に出典リンク。「〜をもとに有権者が要約して作成」と書く（政府の利用規約 PDL1.0 のルール）
- 首相官邸のRSSは再配布が禁止されているので使わない（官邸は新着ページのHTMLから集める）
- 事実だけを書く。良い・悪いの評価は書かない
- 公開前に必ず Roy が確認する
