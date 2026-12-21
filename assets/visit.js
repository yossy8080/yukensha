/* 有権者 — また来たくなる仕掛け（全ページ共通・サーバーなし。記録はこの端末の localStorage だけ）
   1. 前回の訪問の時刻（YV.prev）：トップの「前回から◯件」と NEW の印に使う。同じ訪問のあいだは変わらない
   2. 読んだ記事（YV.isRead）：記事ページ（a/）を開いたら記録し、一覧では「既読」の印をつける
   3. 共有ボタン（.share）：リンクのコピー、スマホなら端末の共有メニュー
   記録は外に送らない。消すときはブラウザのサイトデータを消す。 */
(function () {
  "use strict";
  var LS = window.localStorage, SS = window.sessionStorage;
  function get(s, k) { try { return s.getItem(k); } catch (e) { return null; } }
  function set(s, k, v) { try { s.setItem(k, v); } catch (e) { /* 保存できない設定なら何もしない */ } }

  // 1. 前回の訪問（タブを開いているあいだは同じ値。新しく開いたら、前に見た時刻になる）
  var now = Date.now();
  var prev = get(SS, "yk_prev");
  if (prev === null) { prev = get(LS, "yk_last") || ""; set(SS, "yk_prev", prev); }
  set(LS, "yk_last", String(now));

  // 2. 読んだ記事（新しい順に最大 600 件）
  var read = [];
  try { read = JSON.parse(get(LS, "yk_read") || "[]"); } catch (e) { read = []; }
  if (!Array.isArray(read)) read = [];
  var readSet = new Set(read);
  function markRead(id) {
    if (!id || readSet.has(id)) return;
    read.unshift(id); read = read.slice(0, 600); readSet = new Set(read);
    set(LS, "yk_read", JSON.stringify(read));
  }
  var m = location.pathname.match(/\/a\/([^/]+)\.html$/);
  if (m && m[1] !== "index") markRead(decodeURIComponent(m[1]));

  function idOf(href) {
    var r = /(?:^|\/)a\/([^/?#]+)\.html(?:[?#]|$)/.exec(href || "");
    return r && r[1] !== "index" ? decodeURIComponent(r[1]) : null;
  }
  // 一覧の記事リンクに「既読」の印（class="is-read"）をつける。トップは記事を描いたあとにもう一度呼ぶ
  function paint(root) {
    (root || document).querySelectorAll("a[href]").forEach(function (a) {
      var id = idOf(a.getAttribute("href"));
      if (id && readSet.has(id) && !(m && decodeURIComponent(m[1]) === id)) a.classList.add("is-read");
    });
  }

  // 3. 共有ボタン
  function setupShare() {
    document.querySelectorAll(".share").forEach(function (box) {
      var url = box.getAttribute("data-url") || location.href, title = box.getAttribute("data-title") || document.title;
      var copy = box.querySelector(".share-copy");
      if (copy) copy.addEventListener("click", function () {
        var done = function () { copy.textContent = "コピーしました"; setTimeout(function () { copy.textContent = "リンクをコピー"; }, 1800); };
        if (navigator.clipboard) navigator.clipboard.writeText(url).then(done, function () { prompt("このリンクをコピーしてください", url); });
        else prompt("このリンクをコピーしてください", url);
      });
      var more = box.querySelector(".share-more");
      if (more && navigator.share) {
        more.hidden = false;
        more.addEventListener("click", function () { navigator.share({ title: title, url: url }).catch(function () {}); });
      }
    });
  }

  window.YV = { prev: Number(prev) || 0, isRead: function (id) { return readSet.has(id); }, paint: paint };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", function () { paint(); setupShare(); });
  else { paint(); setupShare(); }
})();
