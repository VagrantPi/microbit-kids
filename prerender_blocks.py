#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""建置時先把積木圖畫好（2026-12-12）。

為什麼：課程頁原本是在孩子的瀏覽器裡，用 MakeCode 官方渲染器現場畫積木。每頁要先下載約 2.2 MB，
手機上要等很久。改成這裡先用瀏覽器跑「同一個」官方渲染器，把畫好的 SVG 存進 blocks/cache.json，
build.py 再直接把 SVG 寫進 HTML。外觀跟原本一模一樣，只是提早畫。

用法：
    python3 prerender_blocks.py            # 只畫快取裡還沒有的積木（改了課文積木後跑這個）
    python3 prerender_blocks.py --refresh  # 全部重畫（MakeCode 改版、想更新外觀時）

需要：網路（要連 MakeCode）、gstack 的 browse（~/.claude/skills/gstack/browse/dist/browse）。
渲染器插進頁面的樣式另存成 blocks.css，只有有積木的頁面會載入。
"""
import json, os, re, socket, subprocess, sys, tempfile, time

REPO = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(REPO, "blocks", "cache.json")
CSS = os.path.join(REPO, "blocks.css")
BROWSE = os.path.expanduser("~/.claude/skills/gstack/browse/dist/browse")
PLACEHOLDER = 'class="lang-block'

# 在頁面裡跑：等渲染完，把每個 .mc[data-k] 的內容整理成 {鍵: HTML}。
# 拿掉 JavaScript/Python 分頁列（本來就被 CSS 藏起來），
# 再拿掉沒被 url(#…)／href="#…" 用到的 id：省空間，同一塊在同一頁出現兩次也不會 id 重複。
EXTRACT_JS = r"""
(function () {
  var out = {};
  document.querySelectorAll('.mc[data-k]').forEach(function (m) {
    if (!m.querySelector('svg.blocklyPreview')) return;
    var c = m.cloneNode(true);
    c.querySelectorAll('.tabular.menu').forEach(function (x) { x.remove(); });
    var html = c.innerHTML;
    var used = {};
    (html.match(/(?:url\(#|href="#)[^)"]+/g) || []).forEach(function (r) {
      used[r.replace(/^(?:url\(#|href="#)/, '')] = 1;
    });
    c.querySelectorAll('[id]').forEach(function (e) { if (!used[e.id]) e.removeAttribute('id'); });
    out[m.getAttribute('data-k')] = c.innerHTML.trim();
  });
  return JSON.stringify(out);
})()
"""

# 渲染器插進 <head> 的 Blockly 樣式（積木字型、顏色都靠它）
CSS_JS = r"""
(function () {
  return Array.prototype.map.call(document.querySelectorAll('style'), function (s) { return s.textContent; })
    .filter(function (t) { return /blockly/i.test(t); }).join('\n');
})()
"""

STATE_JS = "document.documentElement.classList.contains('blocks-ready') ? 'ready' : " \
           "(document.documentElement.classList.contains('blocks-offline') ? 'offline' : 'wait')"


def browse(*args, check=True):
    r = subprocess.run([BROWSE, *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        raise SystemExit(f"browse {' '.join(args[:2])} 失敗：{r.stderr.strip() or r.stdout.strip()}")
    # 頁面內容會被包在 UNTRUSTED 標記裡，只留中間那段
    lines = [l for l in r.stdout.splitlines() if "UNTRUSTED EXTERNAL CONTENT" not in l]
    return "\n".join(lines).strip()


def build(env_extra=None):
    env = dict(os.environ, **(env_extra or {}))
    r = subprocess.run([sys.executable, os.path.join(REPO, "build.py")], cwd=REPO, env=env,
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("build.py 失敗：\n" + r.stdout[-2000:] + r.stderr[-2000:])
    return r.stdout


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def run_js(js, tmpdir, name):
    """js 的結果可能很大（一頁幾十塊 SVG），直接用 --out 寫檔，不經過輸出（輸出會被截斷）。"""
    src = os.path.join(tmpdir, name + ".js")
    out = os.path.join(tmpdir, name + ".out")
    with open(src, "w", encoding="utf-8") as f:
        f.write(js)
    browse("eval", src, "--out", out, "--raw")
    with open(out, encoding="utf-8") as f:
        return f.read()


def main():
    refresh = "--refresh" in sys.argv
    if not os.path.exists(BROWSE):
        raise SystemExit(f"找不到 gstack browse：{BROWSE}")
    cache = {}
    if not refresh and os.path.exists(CACHE):
        with open(CACHE, encoding="utf-8") as f:
            cache = json.load(f)

    # 1. 先產生一次頁面：還沒畫好的積木會是原始碼（placeholder），頁面會自己載入渲染器
    build({"MB_BLOCK_CACHE": "off"} if refresh else None)
    pages = sorted(p for p in os.listdir(REPO) if p.endswith(".html")
                   and PLACEHOLDER in open(os.path.join(REPO, p), encoding="utf-8").read())
    if not pages:
        print("積木圖都已經畫好了，不用重畫。")
        return
    print(f"要畫的頁面（{len(pages)}）：{', '.join(pages)}")

    port = free_port()
    server = subprocess.Popen([sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1"],
                              cwd=REPO, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    tmpdir = tempfile.mkdtemp(prefix="mb-prerender-", dir="/tmp")
    css = None
    try:
        time.sleep(0.8)
        browse("viewport", "1280x800")
        for p in pages:
            browse("goto", f"http://127.0.0.1:{port}/{p}")
            state, t0 = "wait", time.time()
            while state == "wait" and time.time() - t0 < 90:
                time.sleep(0.5)
                state = browse("js", STATE_JS, check=False).strip()
            if state != "ready":
                raise SystemExit(f"{p}：積木沒畫出來（{state}）。有連上網路嗎？")
            got = json.loads(run_js(EXTRACT_JS, tmpdir, "extract"))
            cache.update(got)
            if css is None:
                css = run_js(CSS_JS, tmpdir, "css")
            print(f"  {p}：{len(got)} 塊")
    finally:
        server.terminate()

    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    with open(CACHE, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=0, sort_keys=True)
        f.write("\n")
    if css:
        with open(CSS, "w", encoding="utf-8") as f:
            f.write("/* 自動產生，不要手改：MakeCode 渲染器插進頁面的 Blockly 樣式（prerender_blocks.py 抓的）。\n"
                    "   積木圖預先畫好之後，頁面不再載入渲染器，積木的字型和顏色就靠這份。 */\n")
            f.write(css.strip() + "\n")

    # 2. 再產生一次：這次全部從快取拿
    out = build()
    print(out.strip().splitlines()[-1])
    if "沒預先畫好" in out:
        raise SystemExit("還有積木沒畫好，請看上面的訊息。")


if __name__ == "__main__":
    main()
