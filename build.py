#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""從單一課程大綱生成整個 micro:bit 教材網站。新增/修改課程只要改這裡再重跑。

積木文字全部對齊 makecode.microbit.org 繁體中文版的實際畫面（實測 v9.0.12）。
要改積木文字前，請先去真的編輯器確認一次，不要憑印象寫。
"""
import os, re, json, html, random
REPO = os.path.dirname(os.path.abspath(__file__))

# ===== 課程大綱（單一來源，側邊欄與首頁都從這裡長出來）=====
LESSONS = [
    dict(id="l0", em="🔌", short="送進板子", title="準備篇：把程式送進 micro:bit",
         sub="開專案、按下載、傳到真的板子", status="open"),
    dict(id="l1", em="🔤", short="認識 micro:bit", title="認識 micro:bit ＆ 我的第一支程式",
         sub="顯示圖案、文字和數字", status="open"),
    dict(id="l2", em="🎨", short="LED 畫畫板", title="LED 畫畫板",
         sub="用 25 顆燈畫圖、做動畫", status="open"),
    dict(id="l3", em="🅰️", short="按鈕魔法", title="按鈕魔法", sub="按 A、按 B 做不同的事", status="open"),
    dict(id="l4", em="🔢", short="神奇計數器", title="神奇計數器", sub="學會「變數」，按一下加一", status="open"),
    dict(id="l5", em="🔁", short="重複的力量", title="重複的力量", sub="用重複做閃爍和數數", status="open"),
    dict(id="l6", em="🎲", short="搖一搖骰子", title="搖一搖骰子", sub="抽籤加判斷，做電子骰子", status="open"),
    dict(id="l7", em="🦸", short="超能力", title="micro:bit 的超能力", sub="冷熱、亮暗、歪一邊都知道", status="open"),
    dict(id="l8", em="🎵", short="音樂盒", title="音樂盒", sub="按按鈕就發出聲音，做一台小鋼琴", status="open"),
    dict(id="l9", em="🏆", short="電子寵物", title="電子寵物大挑戰", sub="把學會的通通用上！", status="open"),
    dict(id="l10", em="📡", short="廣播雙人", title="廣播雙人連線", sub="兩台 micro:bit 隔空聊天", status="open"),
    dict(id="l11", em="🎮", short="LED 小遊戲", title="LED 小遊戲：燈光快停", sub="做一個反應遊戲", status="open"),
    dict(id="l12", em="🍌", short="香蕉鋼琴", title="觸摸香蕉鋼琴", sub="碰水果就發出聲音", status="open"),
]

# ===== 抽屜：名稱 ＋ 講給小孩聽的顏色（色碼在 style.css 的 --c-*）=====
# 這裡的名字就是 MakeCode 繁中畫面上的字，不要自己改。
DRAWER = {
    "basic": ("基本", "藍色"),
    "event": ("輸入", "紫紅色"),
    "music": ("音效", "紅色"),
    "led":   ("LED", "深紫色"),
    "radio": ("廣播", "粉紅色"),
    "loop":  ("迴圈", "綠色"),
    "logic": ("邏輯", "藍綠色"),
    "var":   ("變數", "深紅色"),   # 跟音效的紅色很像，find() 之外還要靠色點和位置分辨
    "math":  ("數學", "紫色"),
    "pin":   ("引腳", "磚紅色"),
}

# ===== 小工具 =====
def esc(s): return html.escape(str(s))

# GitHub Pages 讓瀏覽器把 app.js、style.css 快取 10 分鐘（max-age=600）。部署後那 10 分鐘內，
# 新的 HTML 會配到舊的 app.js——2026-10-17 就因此「通關題按鈕按了沒反應」（舊 app.js 不認得新題型）。
# 所以網址後面加上檔案內容的雜湊：檔案一改網址就換，瀏覽器一定抓新的。
def _asset(name):
    import hashlib
    with open(os.path.join(REPO, name), "rb") as f:
        return f"{name}?v={hashlib.sha1(f.read()).hexdigest()[:8]}"

GOOGLE_FONTS = ("https://fonts.googleapis.com/css2?family=Baloo+2:wght@500;600;700;800"
                "&family=Fredoka:wght@500;600;700&display=swap")

# ===== 注音字型瘦身（2026-10-17）=====
# 原檔 BpmfHuninn-Regular.ttf 有 4.5 MB（gzip 後還有 2.7 MB），每台電腦第一次開都要等它。
# 全站其實只用到幾百個字，所以 build 時把字型裁成「頁面上真的出現的字」再轉成 WOFF2。
#  - 原檔留著當來源，網頁只載入裁好的 fonts/BpmfHuninn-subset.woff2。
#  - 破音字靠 cmap 14（異體字選擇器 U+E01E0～）和 GSUB 換字形，所以選擇器和全部排版功能都要保留。
#  - 用到的字記在 fonts/subset-chars.txt；新內容沒有新字就不重裁，所以平常 build 不需要 fonttools。
#    出現新字時才需要：pip install fonttools brotli
ZHUYIN_SRC = os.path.join(REPO, "fonts", "BpmfHuninn-Regular.ttf")
ZHUYIN_OUT = os.path.join(REPO, "fonts", "BpmfHuninn-subset.woff2")
ZHUYIN_CHARS = os.path.join(REPO, "fonts", "subset-chars.txt")

def _font_hash():
    import hashlib
    try:
        with open(ZHUYIN_OUT, "rb") as f:
            return hashlib.sha1(f.read()).hexdigest()[:8]
    except FileNotFoundError:
        return "0"

ZHUYIN_FONT_URL = f"fonts/BpmfHuninn-subset.woff2?v={_font_hash()}"

def _in_zhuyin_range(ch):
    """跟 style.css 的 unicode-range 同一份：只有這些字會用到注音字型。"""
    o = ord(ch)
    return any(a <= o <= b for a, b in (
        (0x3000, 0x303F), (0x3105, 0x312F), (0x31A0, 0x31BF), (0x3400, 0x4DBF), (0x4E00, 0x9FFF),
        (0xF900, 0xFAFF), (0xFE30, 0xFE4F), (0xFF00, 0xFFEF), (0x20000, 0x2FA1F)))

def update_zhuyin_font():
    """掃全站 HTML ＋ app.js 用到的字，有新字才重裁字型。回傳 True＝字型換了（頁面要重產，網址雜湊才會更新）。"""
    import glob
    used = set()
    for path in glob.glob(os.path.join(REPO, "*.html")) + [os.path.join(REPO, "app.js")]:
        with open(path, encoding="utf-8") as f:
            text = f.read()
        if path.endswith(".html"):        # 預先畫好的積木圖用 MakeCode 自己的字型，不會用到注音字型
            text = re.sub(r"<svg\b.*?</svg>", "", text, flags=re.S)
        if path.endswith(".js"):          # 註解不會顯示，不要讓它把字型撐大
            text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
            text = re.sub(r"(?m)(^|\s)//.*$", "", text)
        used |= {ch for ch in text if _in_zhuyin_range(ch)}
    try:
        with open(ZHUYIN_CHARS, encoding="utf-8") as f:
            have = set(f.read())
    except FileNotFoundError:
        have = set()
    if used <= have and os.path.exists(ZHUYIN_OUT):
        return False
    try:
        from fontTools import subset
    except ImportError:
        raise SystemExit("頁面出現了字型裡還沒裁進去的字："
                         + "".join(sorted(used - have))[:40]
                         + "\n請先安裝：pip install fonttools brotli，再重跑 build.py")
    keep = used | have
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["*"]          # 破音字的 ss01…ss10、直排 vert 都要留
    opts.name_IDs = ["*"]                 # 授權資訊（OFL）要跟著字型走
    opts.notdef_outline = True
    opts.drop_tables = []
    font = subset.load_font(ZHUYIN_SRC, opts)
    sub = subset.Subsetter(opts)
    # 字本身 ＋ 注音符號、聲調 ＋ 異體字選擇器（破音字靠它挑讀音）
    codes = {ord(c) for c in keep} | set(range(0x3105, 0x3130)) | {0x02C7, 0x02CA, 0x02CB, 0x02D9} \
        | set(range(0xE0100, 0xE01F0))
    sub.populate(unicodes=codes)
    sub.subset(font)
    font.flavor = "woff2"
    font.save(ZHUYIN_OUT)
    with open(ZHUYIN_CHARS, "w", encoding="utf-8") as f:
        f.write("".join(sorted(keep)))
    return True

def head(title, blocks=False, blockcss=False):
    """blocks=True：這頁還有沒預先畫好的積木，要載入 MakeCode 渲染器。
    blockcss=True：這頁有積木圖（預先畫好的也算），要載入 blocks.css（渲染器平常自己插進頁面的樣式）。
    PXT_LANG cookie 必須在渲染器載入「之前」設好，不然積木會變英文（實測乾淨瀏覽器 A/B 過）。
    用 async：同步載入外部 script 會卡住整頁，離線時更會卡到逾時。"""
    embed = ('<script>document.cookie="PXT_LANG=zh-TW; path=/; max-age=31536000; SameSite=Lax"</script>\n'
             '<script async src="https://makecode.microbit.org/--embed"></script>\n') if blocks else ''
    return ('<!doctype html><html lang="zh-Hant"><head>\n'
            '<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<title>{esc(title)}</title>\n'
            '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
            '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
            f'<link rel="stylesheet" href="{GOOGLE_FONTS}">\n'
            f'<link rel="stylesheet" href="{_asset("style.css")}">\n'
            + (f'<link rel="stylesheet" href="{_asset("blocks.css")}">\n'
               if blockcss and os.path.exists(os.path.join(REPO, "blocks.css")) else '') +
            '<script>try{if(localStorage.getItem("mb_theme")==="dark")document.documentElement.setAttribute("data-theme","dark");'
            'if(localStorage.getItem("mb_side")==="collapsed")document.documentElement.classList.add("side-collapsed");'
            'if(localStorage.getItem("mb_zhuyin")==="off")document.documentElement.classList.add("zy-off")}catch(e){}'
            # 注音開著才 preload：字型要等排版時才會被發現，先抓可以省一整輪等待；關著就不浪費流量
            'if(!document.documentElement.classList.contains("zy-off")){var l=document.createElement("link");'
            f'l.rel="preload";l.as="font";l.type="font/woff2";l.crossOrigin="anonymous";l.href="{ZHUYIN_FONT_URL}";'
            'document.head.appendChild(l)}</script>\n'
            + embed +
            '</head>')

def topbar(focus_btn=False, side_btn=False):
    """課程頁多一顆專注模式開關；首頁沒有步驟卡也沒有側邊欄，兩顆都不放。
    （首頁放 ☰ 會按了沒反應，卻把收合狀態寫進 localStorage，害其他頁的課程地圖消失。）"""
    # 2026-12-12：圖示旁邊加字（.lbl）。孩子看不懂 🎯／ㄅ 是什麼，title 提示要滑鼠停住才出現，等於沒有。
    # 手機寬度不夠，.lbl 在 style.css 藏起來，只留圖示。
    fb = ('<button class="iconbtn" id="focusBtn" title="專注模式" aria-label="切換專注模式">'
          '<span class="ic">🎯</span><span class="lbl">專心</span></button>'
          if focus_btn else '')
    sbtn = ('<button class="iconbtn" id="sideBtn" title="課程地圖" aria-label="打開或收起課程地圖">'
            '<span class="ic">☰</span><span class="lbl">地圖</span></button>'
            if side_btn else '')
    # 注音開關：只有有步驟卡的頁面才有注音可開關，所以跟專注模式同一個條件
    zb = ('<button class="iconbtn on" id="zyBtn" title="注音" aria-label="切換注音" aria-pressed="true">'
          '<span class="ic">ㄅ</span><span class="lbl">注音</span></button>'
          if focus_btn else '')
    return ('<header class="bar"><div class="in">'
            + sbtn +
            '<a class="brand" href="index.html" style="text-decoration:none"><span class="chip">micro:bit</span><span class="wm"> 積木冒險</span></a>'
            '<span class="spacer"></span>'
            + fb + zb +
            '<button class="iconbtn" id="themeBtn" title="換個顏色" aria-label="切換深淺色">'
            '<span class="ic">🌙</span><span class="lbl">晚上</span></button>'
            '</div></header>')

def lesson_no(L):
    """準備篇不編號，其餘從 1 開始。"""
    return "準備篇" if L["id"] == "l0" else f"第 {LESSONS.index(L)} 課"

def _sgroup(key, href, em, label, cur, subs, last=False):
    """側邊欄的抽屜：標題列連到總覽頁，右邊的 ▾ 展開底下的每一頁。
    subs：[(頁面 id, emoji, 名字, 證據 id 或 None)]。正在看的頁面在裡面就自動展開；
    其他時候記住孩子上次開或關（app.js 的 mb_sg_<key>）。"""
    on_sub = any(p == cur for p, *_ in subs)
    head_cur = " cur" if cur == href else ""
    rows = "".join(
        f'<a class="lrow sub{" cur" if p == cur else ""}" href="{p}.html"'
        + (f' data-ev="{ev}"' if ev else "")
        + f'><span class="em">{e}</span><span>{esc(t)}</span></a>'
        for p, e, t, ev in subs)
    cls = "sgroup" + (" open here" if on_sub or head_cur else "") + (" last" if last else "")
    return (f'<div class="{cls}" data-g="{key}"><div class="shead">'
            f'<a class="lrow tool{head_cur}" href="{href}.html"><span class="em">{em}</span><span>{label}</span></a>'
            f'<button class="scaret" type="button" aria-label="展開{label}" '
            f'aria-expanded="{"true" if on_sub or head_cur else "false"}">▾</button></div>'
            f'<div class="ssub">{rows}</div></div>')

def sidebar(cur):
    # 2026-12-20 重排：主線課程放上面、補充區放下面，各有一個標題，跟首頁的分組一致。
    # 以前是積木入門／圖鑑／遊戲區（9 月陸續加的補充區）釘在最上面，主線課被擠到下面，
    # 中間只有一條虛線，孩子看不出「下面要照順序走、上面隨時可以用」。
    # .sideclose 只在手機抽屜裡出現（style.css），孩子不一定知道點旁邊暗暗的地方可以關
    rows = ['<nav class="outline" aria-label="課程地圖"><div class="cap">🗺️ 冒險地圖'
            '<button class="sideclose" type="button" aria-label="關起課程地圖">✕ 關起來</button></div>']
    # 主線：照順序走。做完的課，app.js 會在後面加 ✓（看 mb_done_<id>，跟首頁地圖同一份紀錄）
    for i, L in enumerate(LESSONS):
        pre = "準備 ·" if L["id"] == "l0" else f"{i}."
        if L["status"] == "open":
            c = " cur" if L["id"] == cur else ""
            rows.append(f'<a class="lrow{c}" href="{L["id"]}.html" data-lesson="{L["id"]}"><span class="em">{L["em"]}</span>'
                        f'<span>{pre} {esc(L["short"])}</span></a>')
        else:
            rows.append(f'<span class="lrow soon"><span class="em">{L["em"]}</span>'
                        f'<span>{pre} {esc(L["short"])}</span><span class="lock">🔒</span></span>')
    # 補充區：圖鑑和遊戲區都不是「課」，所以不放進 LESSONS（免得課程編號跟著跑掉）。
    # 積木入門和遊戲區底下各有好幾頁，做成抽屜（2026-10-17 使用者回報章節頁在側邊欄找不到）。
    rows.append('<div class="cap cap2">🎒 裝備區<span class="capnote">隨時可以用</span></div>')
    rows.append(_sgroup("learn", "learn", "🧱", "積木入門", cur,
                        [(f"learn{n}", ch["em"], f"{n}. {ch['title']}", f"learn{n}")
                         for n, ch in enumerate(LEARN_CHAPTERS, 1)]))
    cb = " cur" if cur == "blocks" else ""
    rows.append(f'<a class="lrow tool{cb}" href="blocks.html"><span class="em">🔍</span>'
                f'<span>積木圖鑑</span></a>')
    rows.append(_sgroup("games", "101", "🎮", "101 遊戲區", cur,
                        [(g["id"], g["em"], g["title"], None) for g in GAMES]))
    rows.append('</nav>')
    return '<aside class="side">' + ''.join(rows) + '</aside>'

# ================= 注音（注音粉圓：字旁直接帶注音）=================
# 2026-10-04 使用者決定全站加注音（推翻先前「不加注音」），一／不標變調。
# 字型只會顯示每個字的「第一個讀音」；要別的讀音，得在字後面插異體字選擇器
# U+E01E0+n（n＝第幾個讀音）。字型不會自己看上下文，所以由這裡判斷。
# 讀音資料在 zhuyin/（ButTaiwan/bpmfvs v1.500：教育部一字多音審訂表、重編國語辭典），
# 必須跟 fonts/BpmfHuninn-Regular.ttf 同一版，不然選擇器編號會整個對不上。
VS_BASE = 0xE01E0

def _load_phonic():
    """字 → [讀音0, 讀音1, …]，順序＝字型的選擇器順序。"""
    t = {}
    with open(os.path.join(REPO, "zhuyin", "phonic_table_Z.txt"), encoding="utf-8") as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) >= 4 and p[0] and not p[0].startswith("#"):
                t[p[0]] = [r for r in p[3:] if r]
    return t

def _load_poyin():
    """字 → [(讀音, [詞條…]), …]，照檔案順序＝讀音選擇工具 ime.js 的比對順序。"""
    db = {}
    with open(os.path.join(REPO, "zhuyin", "poyin_db.txt"), encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line.startswith("["):
                continue
            head_, _, pats = line.partition("\t")
            m = re.match(r"\[(.)[\]}] (\S+)$", head_)
            if m:
                db.setdefault(m.group(1), []).append(
                    (m.group(2), [x for x in pats.split("/") if x]))
    return db

PHONIC = _load_phonic()
POYIN = _load_poyin()

# 詞庫猜不準、這套教材又常用到的，先在這裡決定（優先於詞庫）。* 是那個字的位置，格式同 poyin_db；
# 單獨一個 "*" ＝這個字一律這樣唸（同一個字的規則照順序比，所以例外要寫在前面）。
# 每一條都是 2026-10-04 全站破音字審查報告逐條看過才加的——不要憑印象加。
ZHUYIN_FIX = [
    ("子", "˙ㄗ",   ["板*", "盒*", "帽*", "格*", "架*", "點*", "曲*"]),   # 電子的子不是輕聲，所以不能一律
    ("彈", "ㄉㄢˋ", ["子*", "*弓", "*藥", "炸*", "飛*", "導*"]),           # 名詞：子彈
    ("彈", "ㄊㄢˊ", ["*"]),                                             # 動詞：彈一個音、彈來彈去
    ("挑", "ㄊㄧㄠˇ", ["*戰"]),
    ("挑", "ㄊㄧㄠ", ["*"]),                                            # 挑一個＝選
    ("得", "ㄉㄟˇ", ["碼*", "它*一"]),                                  # 號碼得一樣、它得一直盯＝必須
    ("得", "˙ㄉㄜ", ["*"]),                                             # 看得到、記得、做得完…
    ("數", "ㄕㄨˇ", ["邊*一邊", "*格", "*東西", "數一*", "*得", "倒*"]),  # 動詞：數東西、數格子
    ("當", "ㄉㄤˋ", ["*成", "*主", "*開", "*結", "*琴", "*畫", "*寵"]),  # 把…當…＝當作
    ("為", "ㄨㄟˋ", ["*小小"]),                                         # 為小小創客打造
    ("了", "ㄌㄧㄠˇ", ["接不*"]),
    ("塞", "ㄙㄞ",   ["*"]),                     # 詞庫的「邊塞」會誤中「左邊塞進去」
    ("重", "ㄔㄨㄥˊ", ["*拖"]),                                         # 重拖一次
    ("空", "ㄎㄨㄥˋ", ["*隙", "間*一", "間*了"]),                        # 空隙、中間空一拍
    ("教", "ㄐㄧㄠ", ["*變", "*過", "*概"]),                            # 動詞：教過、教變數
    ("處", "ㄔㄨˋ", ["白*"]),                                           # 空白處＝地方
    ("卡", "ㄑㄧㄚˇ", ["*住", "*進", "*在"]),                           # 卡住；卡片才是 ㄎㄚˇ
    ("中", "ㄓㄨㄥˋ", ["抽*", "較好*"]),                                # 抽中、比較好中
    ("相", "ㄒㄧㄤ", ["*反"]),
    ("都", "ㄉㄡ",   ["步*會"]),                 # 詞庫的「都會（城市）」會誤中「每一步都會」
    ("的", "˙ㄉㄜ", ["座標*"]),                  # 詞庫的「標的」會誤中「座標的寫法」
    ("囉", "˙ㄌㄨㄛ", ["*"]),                                           # 語尾助詞
    ("長", "ㄓㄤˇ", ["*怎樣", "*什麼樣"]),                              # 長相；2026-10-17 審查積木入門時發現
]

# 讀音回歸斷言：之後改教材，這些唸錯 build 就會失敗。（詞, 第幾個字, 該唸什麼）
ZHUYIN_CHECKS = [
    ("重複無限次", 0, "ㄔㄨㄥˊ"), ("還沒反應", 0, "ㄏㄞˊ"), ("數一數", 0, "ㄕㄨˇ"), ("數一數", 2, "ㄕㄨˇ"),
    ("做得完", 1, "˙ㄉㄜ"), ("看得到", 1, "˙ㄉㄜ"), ("號碼得一樣", 2, "ㄉㄟˇ"),
    ("一個", 0, "ㄧˊ"), ("一次", 0, "ㄧˊ"), ("一頂", 0, "ㄧˋ"), ("第一", 1, "ㄧ"),
    ("不要", 0, "ㄅㄨˊ"), ("不用", 0, "ㄅㄨˊ"),
    ("長長的", 0, "ㄔㄤˊ"), ("調暗", 0, "ㄊㄧㄠˊ"), ("快樂", 1, "ㄌㄜˋ"), ("音樂", 1, "ㄩㄝˋ"),
    ("教過", 0, "ㄐㄧㄠ"), ("板子", 1, "˙ㄗ"), ("電子", 1, "ㄗˇ"),
    ("彈一個音", 0, "ㄊㄢˊ"), ("挑一個", 0, "ㄊㄧㄠ"), ("挑戰", 0, "ㄊㄧㄠˇ"),
    ("空白處", 2, "ㄔㄨˋ"), ("卡住", 0, "ㄑㄧㄚˇ"), ("卡片", 0, "ㄎㄚˇ"), ("左邊塞", 2, "ㄙㄞ"),
    ("座標的寫法", 2, "˙ㄉㄜ"), ("每一步都會", 3, "ㄉㄡ"),
    ("用香蕉當琴鍵", 3, "ㄉㄤˋ"), ("當啟動時", 0, "ㄉㄤ"), ("接不了", 2, "ㄌㄧㄠˇ"),
    ("哪一塊長怎樣", 3, "ㄓㄤˇ"), ("長長的", 1, "ㄔㄤˊ"),
]

def check_zhuyin():
    bad = []
    for text, i, want in ZHUYIN_CHECKS:
        got = zhuyin_of(text)[i][1]
        if got != want:
            bad.append(f"「{text}」的「{text[i]}」應該唸 {want}，現在是 {got}")
    for c, r, _ in ZHUYIN_FIX:
        if r not in (PHONIC.get(c) or []):
            bad.append(f"ZHUYIN_FIX：「{c}」在字型裡沒有 {r} 這個讀音")
    assert not bad, "注音讀音不對：\n  " + "\n  ".join(bad)

def _tone(r):
    if r.startswith("˙"):
        return 0
    for mark, t in (("ˊ", 2), ("ˇ", 3), ("ˋ", 4)):
        if r.endswith(mark):
            return t
    return 1

def _choose(chars):
    """每個位置選定的讀音（None＝不判斷，用字型預設）。
    比對照搬 ime.js 的 autoSelect：依讀音順序、詞條順序，第一個命中就採用。"""
    n = len(chars)
    sel = [None] * n

    def hit(i, c, p):
        pos = p.find("*")
        s0 = i - pos
        if pos < 0 or s0 < 0 or s0 + len(p) > n:
            return None
        return s0 if "".join(chars[s0:s0 + len(p)]) == p.replace("*", c) else None

    fix = {}
    for c, r, pats in ZHUYIN_FIX:
        fix.setdefault(c, []).append((r, pats))
    for table in (fix, POYIN):
        for i, c in enumerate(chars):
            if sel[i] is not None or c not in table:
                continue
            for r, pats in table[c]:
                s0 = next((x for p in pats for x in [hit(i, c, p)] if x is not None), None)
                if s0 is None:
                    continue
                p = next(p for p in pats if hit(i, c, p) == s0)
                for x, pc in enumerate(p):
                    if pc == "*" and sel[s0 + x] is None:
                        sel[s0 + x] = r
                break

    # 一／不 變調：詞庫沒判到的，看下一個字的聲調
    for i, c in enumerate(chars):
        if c not in ("一", "不") or sel[i] is not None or i + 1 >= n or chars[i + 1] not in PHONIC:
            continue
        t = _tone(sel[i + 1] or PHONIC[chars[i + 1]][0])
        if c == "一" and t == 4:
            sel[i] = "ㄧˊ"
        elif c == "一" and t in (1, 2, 3):
            sel[i] = "ㄧˋ"
        elif c == "不" and t == 4:
            sel[i] = "ㄅㄨˊ"
    return sel

def zhuyin_of(text):
    """[(字, 讀音), …]——給回歸斷言和審查報告用。"""
    chars = list(text)
    return [(c, r or (PHONIC.get(c) or [None])[0]) for c, r in zip(chars, _choose(chars))]

# 這些標籤裡的字不插選擇器（積木原始碼、腳本、頁首）；行內標籤當成透明，其他標籤當斷點，
# 不然「<b>重</b>複」會被切開比不到詞，跨段落又可能誤判。
# svg：預先畫好的積木圖（2026-12-12）。積木上的字一個都不能動，選擇器插進去會改到積木。
_IVS_SKIP = {"head", "script", "style", "code", "pre", "title", "textarea", "svg"}
_IVS_INLINE = {"b", "i", "em", "strong", "u", "small", "sup", "sub", "span", "a", "mark", "s"}

def add_ivs(doc):
    parts = re.split(r"(<[^>]*>)", doc)
    stream, skip = [], 0                     # (part 索引, 字元索引, 字)；斷點是 (None, None, "\n")
    for k, part in enumerate(parts):
        if part.startswith("<"):
            m = re.match(r"<\s*(/?)\s*([A-Za-z][A-Za-z0-9]*)", part)
            if not m:
                continue                     # <!doctype>、註解
            closing, name = m.group(1) == "/", m.group(2).lower()
            if name in _IVS_SKIP:
                skip = max(0, skip - 1) if closing else skip + 1
            if name not in _IVS_INLINE:
                stream.append((None, None, "\n"))
            continue
        if not skip:
            stream.extend((k, ci, ch) for ci, ch in enumerate(part))
    put = {}
    for (k, ci, ch), r in zip(stream, _choose([x[2] for x in stream])):
        if k is None or r is None:
            continue
        rs = PHONIC.get(ch) or []
        assert r in rs, f"讀音資料對不上：「{ch}」沒有 {r}（zhuyin/ 跟字型不是同一版？）"
        if rs.index(r):
            put.setdefault(k, {})[ci] = chr(VS_BASE + rs.index(r))
    for k, m in put.items():
        parts[k] = "".join(ch + m.get(i, "") for i, ch in enumerate(parts[k]))
    return "".join(parts)


def page(cur, body, title, lesson_attr=""):
    # 積木全部預先畫好的頁面就不載 MakeCode 渲染器（約 2.2 MB），手機才不會等很久（2026-12-12）
    return add_ivs(head(title, blocks='class="lang-block' in body, blockcss='class="prog mc"' in body) + f'<body{lesson_attr}>' + topbar(focus_btn=True, side_btn=True) +
            '<div class="wrap"><div class="layout">' + sidebar(cur) +
            '<main class="content">' + body + '</main></div></div>\n<script src="' + _asset("app.js") + '"></script></body></html>\n')

# ---- 積木產生器 ----


# ---- MakeCode 官方渲染器（2026-09-13 起課文積木圖一律用這個）----
# 使用者回報教材的 CSS 積木跟 MakeCode 網站長得不一樣（沒有 C 形、六角形、下拉 ▾、5×5 方格…），
# 所以改成把 TypeScript 交給 makecode.microbit.org/--embed 畫，外觀跟編輯器完全一致。
#   mc()  ：片段 → class="lang-block"，不會被包進「當啟動時」
#   mcp() ：完整程式 → class="lang-blocks"，頂層敘述會自動包進「當啟動時」、帽子積木照原樣
# 注意音效一律用 tone_ts()：舊 API music.playTone() 會被畫成「演奏 音階…持續」，跟工具箱不一樣。
# ---- 預先畫好的積木圖（2026-12-12）----
# 使用者用手機開課程頁很慢：MakeCode 渲染器每頁要下載約 2.2 MB，再一塊一塊現場畫。
# 所以改成建置時先畫好：prerender_blocks.py 用瀏覽器跑同一個官方渲染器，把畫出來的 SVG 存進
# blocks/cache.json，這裡直接把 SVG 寫進 HTML。外觀還是 MakeCode 官方畫的，只是提早畫。
# 快取鍵 = 語言 class ＋ 原始碼，程式一改鍵就變，舊圖不會被誤用。
# 找不到的積木照舊輸出原始碼，頁面會退回現場渲染（不會壞），build 結束時會提醒去跑 prerender_blocks.py。
BLOCK_CACHE_PATH = os.path.join(REPO, "blocks", "cache.json")
try:
    with open(BLOCK_CACHE_PATH, encoding="utf-8") as _f:
        BLOCK_CACHE = json.load(_f)
except FileNotFoundError:
    BLOCK_CACHE = {}
if os.environ.get("MB_BLOCK_CACHE") == "off":   # prerender_blocks.py --refresh：全部重畫
    BLOCK_CACHE = {}
BLOCK_MISS = set()

def block_key(cls, src):
    import hashlib
    return hashlib.sha1(f"{cls}\n{src}".encode("utf-8")).hexdigest()[:16]

def _mcblock(cls, src):
    k = block_key(cls, src)
    if k in BLOCK_CACHE:
        return f'<div class="prog mc" data-k="{k}">{BLOCK_CACHE[k]}</div>'
    BLOCK_MISS.add(k)
    return f'<div class="prog mc" data-k="{k}"><pre><code class="{cls}">{esc(src)}</code></pre></div>'

def mc(ts):
    return _mcblock("lang-block", ts)

def player(frames, loop=False, label="▶️ 按一下看它動", repeat=0):
    """小小 LED 播放器：frames = [(圖樣, 停留毫秒), ...]。

    MakeCode 官方模擬器不能嵌在第三方網站（實測 /---run 會回「Oops, wrong arguments」），
    所以自己畫。只有能忠實重現的積木才給播放鍵——寧可少一顆按鈕，也不要演錯的動畫。
    repeat=N：整串播 N 遍就自己停，剛好跟「重複無限次」對照。
    """
    data = json.dumps([[pat, ms] for pat, ms in frames], ensure_ascii=False)
    grid = "".join("<i></i>" for _ in range(25))
    return (f'<div class="ledplay" data-frames="{esc(data)}" data-loop="{1 if loop else 0}"'
            f' data-repeat="{repeat}">'
            f'<span class="leds">{grid}</span>'
            f'<button class="playbtn" type="button">{esc(label)}</button></div>')

def sound_player(notes, label="🔊 按一下聽聲音"):
    """真的會響的小播放器：notes = [(赫茲, 毫秒 或 None), ...]。

    毫秒 None = 一直響到按停——「演奏 音階」就是這樣，正是第 8 課要孩子避開的坑。
    頻率一律取 NOTE_HZ，跟積木上的音名對得起來，不自己另編數字。
    """
    data = json.dumps([[hz, ms] for hz, ms in notes])
    return (f'<div class="soundplay" data-notes="{esc(data)}">'
            f'<button class="playbtn" type="button">{esc(label)}</button></div>')

def mcx(xml):
    """TypeScript 畫不出來的「單獨一塊」（例如 0 = 0、true、變數 x、0 + 0、空的當啟動時）用 Blockly XML。"""
    full = f'<xml xmlns="https://developers.google.com/blockly/xml">{xml}</xml>'
    return _mcblock("lang-blocksxml", full)

def mcp(ts):
    return _mcblock("lang-blocks", ts)

def leds_ts(pattern):
    """把 HEART/STAR… 這種 #/. 圖案轉成 basic.showLeds 的樣板字串。"""
    rows = [r.ljust(5)[:5] for r in pattern.strip("\n").split("\n")]
    grid = "\n".join("    " + " ".join("#" if ch == "#" else "." for ch in r) for r in rows)
    return "basic.showLeds(`\n" + grid + "\n    `)"

# 實測 2026-09-13：頻率 → 下拉顯示的音名；BeatFraction → 拍數
NOTE_HZ = {"低音 C": 131, "低音 D": 147, "低音 E": 165,
           "中音 C": 262, "中音 D": 294, "中音 E": 330, "中音 F": 349, "中音 G": 392,
           "高音 C": 523}
BEAT = {"1 拍": "Whole", "1/2 拍": "Half", "1/4 拍": "Quarter", "1/8 拍": "Eighth", "2 拍": "Double"}

def tone_ts(note="中音 C", beat="1 拍"):
    """= 工具箱「音高（Tone）」區那塊 play tone … for … until done"""
    return (f"music.play(music.tonePlayable({NOTE_HZ[note]}, music.beat(BeatFraction.{BEAT[beat]})), "
            "music.PlaybackMode.UntilDone)")

# ---- 組 TypeScript 的小工具：縮排不影響渲染，只是讓 build.py 好讀 ----
def _body(stmts):
    code = "\n".join(x for x in stmts if x)
    return "\n".join(("    " + ln) if ln else ln for ln in code.split("\n"))

def ts_forever(*b):
    return "basic.forever(function () {\n" + _body(b) + "\n})"

def ts_button(btn, *b):   # btn: "A" / "B" / "AB"
    return f"input.onButtonPressed(Button.{btn}, function () {{\n" + _body(b) + "\n})"

def ts_gesture(g, *b):    # g: "Shake" / "TiltLeft" / "TiltRight" …
    return f"input.onGesture(Gesture.{g}, function () {{\n" + _body(b) + "\n})"

def ts_if(cond, then=(), els=None):
    """then/els 傳 tuple；els=None 就是沒有「否則」的那塊。空 tuple 會畫出空的格子（當佔位用）。"""
    out = f"if ({cond}) {{\n" + _body(then) + "\n}"
    if els is not None:
        out += " else {\n" + _body(els) + "\n}"
    return out

def ts_pin(pin, *b):      # pin: "P0" / "P1" / "P2"
    return f"input.onPinPressed(TouchPin.{pin}, function () {{\n" + _body(b) + "\n})"

def ts_radio_number(*b):
    return "radio.onReceivedNumber(function (receivedNumber) {\n" + _body(b) + "\n})"

def ts_radio_string(*b):
    return "radio.onReceivedString(function (receivedString) {\n" + _body(b) + "\n})"

def ts_repeat(n, *b):
    """重複 N 次 執行（實測：index < N 才是這塊；index <= N 會變成「計次」）"""
    return f"for (let index = 0; index < {n}; index++) {{\n" + _body(b) + "\n}"


# ---- 教學版面元件 ----
def dot(cat): return f'<span class="dot b-{cat}"></span>'

# ---- 抽屜實測資料：makecode-drawers.txt ----
# 學生反應「有些積木找不到」，查出原因有二：一是抽屜標錯（燈光亮度設為其實在「更多」），
# 二是有些積木埋在長抽屜的中後段，不捲根本看不到。
# 這裡把實測結果讀進來，讓 find() 在 build 時自我檢查，並自動補上位置提示。
_DRAWER_IDX = {"basic": 0, "event": 1, "music": 3, "led": 4,
               "radio": 6, "loop": 8, "logic": 9, "math": 11}
_MORE_IDX = {"event": 2, "led": 5, "radio": 7}   # 各抽屜底下的「更多」

def _load_drawers():
    data, cur = {}, None
    path = os.path.join(REPO, "makecode-drawers.txt")
    for line in open(path, encoding="utf-8"):
        line = line.rstrip("\n")
        if line.startswith("#") or not line.strip():
            continue
        if line.startswith("@@@"):
            cur = int(line.split(" ", 2)[1]); data.setdefault(cur, [])
        elif cur is not None:
            data[cur].append(re.sub(r"[\s…‏]+", "", line.replace("~", "")))
    return data

DRAWERS = _load_drawers()

def _keywords(text):
    """把積木名拆成關鍵字，丟掉數字、符號和佔位用的 …"""
    out = []
    for w in re.split(r"[\s()（）]+", text):
        w = re.sub(r"[\s…‏]+", "", w)
        if w and not re.fullmatch(r"[-\d./×+=<>?？\"\'…]+", w):
            out.append(w)
    return out

def _in_drawer(text, idx):
    kw = _keywords(text)
    if not kw:
        return True          # 純符號（例如「<」）無法比對，放行
    return any(all(k in row for k in kw) for row in DRAWERS.get(idx, []))

# 埋得深、孩子容易翻不到的積木，統一在這裡補位置提示。
# key 是 (抽屜, 積木名開頭)，find() 會自動配對，不用每個呼叫點各寫一次。
FIND_HINT = {
    ("math", "隨機取數"):   "要<b>往下捲</b>，大概在第 12 塊",
    ("music", "停止播放"):  "要<b>往下捲</b>，在「音量（Volume）」那一區",
    ("music", "rest"):     "在「音高（Tone）」那一區",
    ("music", "play tone"): "在「音高（Tone）」那一區",
    ("music", "演奏 音階"):  "在「音高（Tone）」那一區",
    ("logic", "且"):        "要<b>往下捲</b>，在「布林值（Boolean）」那一區",
    ("logic", "或"):        "要<b>往下捲</b>，在「布林值（Boolean）」那一區",
    ("logic", "true"):     "要<b>往下捲</b>，在「布林值（Boolean）」那一區",
    ("logic", "="):        "在「比較（Comparison）」那一區",
    ("logic", "<"):        "在「比較（Comparison）」那一區",
    ("event", "溫度感測值"): "要<b>往下捲</b>，大概在第 9 塊",
    ("event", "光線感測值"): "要<b>往下捲</b>，大概在第 7 塊",
    ("radio", "廣播群組設為"): "在「Group」那一區（最上面）",
    ("radio", "廣播發送"):   "在「Send」那一區",
    ("radio", "當收到廣播"):  "在「Receive」那一區",
}

def _hint_for(cat, block_name):
    for (c, prefix), hint in FIND_HINT.items():
        if c == cat and block_name.startswith(prefix):
            return hint
    return ""

def find(cat, block_name, note="", more=False):
    """『去哪找』：色點 ＋ 抽屜名 ＋ 顏色 ＋ 積木名。

    more=True 表示這塊在該抽屜底下的「更多」子抽屜裡（不點開根本看不到）。
    build 時會拿 makecode-drawers.txt 驗證，指錯抽屜直接讓 build 失敗。
    """
    name, color = DRAWER[cat]
    # 變數抽屜要「建立一個變數…」之後才長出積木，所以沒有固定內容可以比對，跳過檢查。
    if cat in _DRAWER_IDX:
        idx = _MORE_IDX[cat] if more else _DRAWER_IDX[cat]
        assert _in_drawer(block_name, idx), (
            f"積木「{block_name}」不在{'「' + name + '→更多」' if more else name}抽屜裡。"
            f"請對照 makecode-drawers.txt 修正，或加上 more=True。")

    extra = f' <span class="fnote">{note}</span>' if note else ''
    hint = _hint_for(cat, block_name)
    hint_html = f'<div class="fhint">🔎 {hint}</div>' if hint else ''
    if more:
        where = (f'去 <b>{esc(name)}</b> 抽屜（{esc(color)}的），'
                 f'再點它下面的 <b class="bname">更多</b>')
        hint_html = ('<div class="fhint">🔎 這塊<b>不在</b> ' + esc(name) +
                     ' 抽屜的第一層，要先點<b>更多</b>才看得到</div>')
    else:
        where = f'去 <b>{esc(name)}</b> 抽屜（{esc(color)}的）'
    return (f'<div class="find">{dot(cat)}{where}，'
            f'找 <b class="bname">{esc(block_name)}</b>{extra}</div>' + hint_html)

def look(text): return f'<div class="look"><b>👀 看一下</b>{text}</div>'

def step(n, title, *chunks):
    return (f'<section class="step" data-k="s{n}">'
            f'<div class="hd"><span class="n">{n}</span><span class="t">{esc(title)}</span>'
            '<span class="sbox"></span></div>'
            '<div class="sbody">' + "".join(chunks) + '</div></section>')

def goal(emoji, text):
    return (f'<div class="goal"><div class="big">{emoji}</div><div>'
            f'<h3>今天只做一件事 🎯</h3><p>{text}</p></div></div>')

def tryit(*items):
    lis = "".join(f'<li>{i}</li>' for i in items)
    return f'<div class="try"><h3>🎮 換你玩</h3><ol>{lis}</ol></div>'

def tip(hd, text): return f'<div class="tip"><span class="hd">{hd}</span>{text}</div>'
def note(hd, text): return f'<div class="note"><span class="hd">{hd}</span>{text}</div>'

def optional(hd, text, cls=""):
    """給孩子的選讀。想知道就點開，不看也不影響做出東西——跟 adult() 的對象不同。

    cls="answer"：積木入門的答案。app.js 只對 .optional.answer 裝「打 answer」的關卡，
    其他選讀（例如第 8 課的音名說明）不會被擋。
    """
    extra = f" {cls}" if cls else ""
    return (f'<details class="optional{extra}"><summary>{hd}</summary>'
            f'<div>{text}</div></details>')

def adult(text):
    """給大人的補充，預設收起來。孩子看的主文只留一句話，細節放這裡。"""
    return f'<details class="adult"><summary>👩‍🏫 給大人</summary><div>{text}</div></details>'


# ---- LED 5x5 螢幕 ----
def leds(pattern, cap=""):
    rows = [r for r in pattern.strip("\n").split("\n")]
    cells = ""
    for r in rows:
        for ch in r.ljust(5)[:5]:
            cells += '<i class="on"></i>' if ch == '#' else '<i></i>'
    capt = f'<span class="led-cap">{esc(cap)}</span>' if cap else ""
    return f'<span class="led-wrap"><span class="leds">{cells}</span>{capt}</span>'

# 實測自 MakeCode 渲染出來的 IconNames.Heart（不是憑印象畫的）
HEART = ".#.#.\n#####\n#####\n.###.\n..#.."
ICON_HAPPY = ".....\n.#.#.\n.....\n#...#\n.###."
ICON_SAD   = ".....\n.#.#.\n.....\n.###.\n#...#"
SMILE = "#...#\n.....\n#...#\n#...#\n.###."
SAD   = "#...#\n.....\n#...#\n.###.\n#...#"
DUCK  = ".##..\n####.\n.####\n.###.\n....."
ARROW = "..#..\n.###.\n#.#.#\n..#..\n..#.."
THREE = ".###.\n....#\n..##.\n....#\n.###."
EMPTY = ".....\n.....\n.....\n.....\n....."
# 入門遊戲用的圖案（猜拳機／反應王）
ROCK  = ".....\n.###.\n.###.\n.###.\n....."
SCISS = "#...#\n.#.#.\n..#..\n.#.#.\n#...#"
PAPER = "#####\n#####\n#####\n#####\n#####"
LEFT  = "##...\n##...\n##...\n##...\n##..."
RIGHT = "...##\n...##\n...##\n...##\n...##"
STAR  = "..#..\n#####\n.###.\n.#.#.\n#...#"
DICE6 = "#...#\n.....\n#...#\n.....\n#...#"
ARROW_L = "..#..\n.#...\n#####\n.#...\n..#.."
ARROW_R = "..#..\n...#.\n#####\n...#.\n..#.."
NOTE  = "...##\n...#.\n...#.\n##.#.\n##..."
CENTER = ".....\n.....\n..#..\n.....\n....."

def final(lesson_id, items):
    out = ['<h2>✅ 我學會了</h2><p>都做到了就點一下，蓋完成章 🎉</p><ul class="check final">']
    for k, t in enumerate(items):
        out.append(f'<li data-k="c{k}"><span class="box"></span><span>{esc(t)}</span></li>')
    out.append('</ul>')
    return "".join(out)

# ================= 「做給我看」：不靠孩子自己說懂 =================
# 2026-10-17 老師回報：孩子問他懂不懂都說懂，考他卻不會；而且小班制，大人沒辦法一直坐在旁邊。
# 自己打勾的「我學會了」等於每次問他懂嗎，所以改成網站自己驗：
#   redo()      ：不看步驟自己重做，提示要打 answer 才開（有開過會記下來）
#   numcheck()  ：看程式、先選有沒有把握、再用想的打出螢幕上的數字。題目由 app.js 隨機出，
#                 頁面上沒有答案可以偷看；常見的錯誤想法會算出特定的錯數字，所以知道他錯在哪。
#                 錯兩次就停下來請他舉手，要老師打 TEACHER_WORD 才能繼續（減速丘不是鎖）。
#   final_auto()：完成清單改成通過考題才自動打勾，⭐ 今天通關、⭐⭐ 下一課開頭的暖身還記得。
# 紀錄存在瀏覽器的 mb_ev_<id>，畫面右下角的色塊讓老師走過去瞄一眼就知道狀況。
TEACHER_WORD = "teacher"

def redo(intro, answer):
    return ('<section class="redo"><h2>🧠 不看步驟，自己再做一次</h2>' + intro
            + optional("🙈 真的卡住了？看完整的程式", answer, cls="answer")
            + '</section>')

def numcheck(cid, kind, program, ask, diags, after_ok=""):
    """diags：{錯誤想法代號: 一句提示}，代號要跟 app.js 的 CHECK_KINDS[kind] 對得上；
    "other" 是對不上任何錯誤想法時的提示。"""
    head = (program + ask + '<div class="seq" aria-label="按按鈕的順序"></div>'
            '<p>最後螢幕上是多少？<b>先用想的</b>，不要按 🤔</p>')
    return _qcheck(cid, kind, head, diags, after_ok,
                   "拿起板子，照上面的順序按一次，看看螢幕是多少 👀")

def _qcheck(cid, kind, head, diags, after_ok="",
            try_txt="拿起板子，把這段程式拼出來做做看，看看螢幕是多少 👀"):
    """通關題的共用版面：head（題目）＋ 先選把握 → 打數字 → 提示／舉手。"""
    fb = "".join(f'<div class="fb no" data-diag="{k}" hidden>{v}</div>' for k, v in diags.items())
    return (f'<section class="qcheck" data-check="{cid}" data-kind="{kind}" data-tw="{TEACHER_WORD}">'
            + head +
            '<div class="conf"><span>先選一個：</span>'
            '<button class="btn ghost" type="button" data-c="sure">😀 我有把握</button>'
            '<button class="btn ghost" type="button" data-c="unsure">🤔 我不確定</button></div>'
            '<div class="ansrow" hidden><input class="ans" type="text" inputmode="numeric" '
            'pattern="[0-9]*" maxlength="2" autocomplete="off" aria-label="打數字">'
            '<button class="btn g go" type="button">確定</button></div>'
            f'<div class="fb ok" hidden>答對了 ⭐{after_ok}</div>'
            + fb +
            f'<div class="fb try" hidden>{try_txt}</div>'
            '<button class="btn ghost nextq" type="button" hidden>換一題 🔄</button>'
            '<div class="fb help" hidden><b>🙋 錯兩次了，舉手請老師過來看一下。</b>'
            '<div class="trow"><input class="tcode" type="password" autocomplete="off" '
            'aria-label="老師暗號"><button class="btn ghost tgo" type="button">老師</button></div></div>'
            '</section>')

def final_auto(items):
    """items：[(文字, 證據 id, 是不是下一課才驗)]。不能自己點，通過考題才會打勾。"""
    out = ['<h2>✅ 我學會了</h2><p>這裡不能自己勾，要<b>答對</b>上面的題目才會亮 ⭐</p>'
           '<ul class="check final auto">']
    for t, ev, later in items:
        cls = ' class="later"' if later else ''
        out.append(f'<li data-ev="{ev}"{cls}><span class="box"></span><span>{t}</span></li>')
    out.append('</ul>')
    return "".join(out)

# 第 4 課的計數器：通關數字和第 5 課的暖身都看這一支
COUNTER_TS = ("let count = 0\n" + ts_button("A", "count += 1", "basic.showNumber(count)")
              + "\n" + ts_button("B", "count = 0", "basic.showNumber(count)"))
# 錯誤想法 → 提示（代號對應 app.js 的 CHECK_KINDS.counter）。只點出觀念，不給答案。
COUNTER_DIAGS = {
    "aset": "你算的好像是：按 A 就<b>變成 1</b>。<br>可是「改變 1」是在原本的數字上<b>再加 1</b> 喔。",
    "bkeep": "你好像<b>忘了 B</b>。<br>按 B 會把盒子裡的數字<b>整個換成 0</b>。",
    "bplus": "按 B <b>不是加 1</b> 喔。<br>「設為 0」是把盒子裡的數字<b>整個換成 0</b>。",
    "other": "一個一個按，每按一下就想：「盒子裡<b>現在</b>是多少？」",
}

def nav(prev=None, next=None):
    left = f'<a class="btn ghost" href="{prev[0]}.html">← {esc(prev[1])}</a>' if prev else '<a class="btn ghost" href="index.html">← 回地圖</a>'
    right = f'<a class="btn g" href="{next[0]}.html">{esc(next[1])} →</a>' if next else ''
    return f'<div class="nav">{left}<span class="sp"></span>{right}</div>'

def nav_for(lid):
    """依課程大綱自動算出上一課／下一課（只連到已開放的課）。"""
    opened = [L for L in LESSONS if L["status"] == "open"]
    ids = [L["id"] for L in opened]
    i = ids.index(lid)
    prev = ("index", "回地圖") if i == 0 else (opened[i-1]["id"], lesson_no(opened[i-1]))
    nxt = None if i == len(opened)-1 else (opened[i+1]["id"], f"{lesson_no(opened[i+1])}：{opened[i+1]['short']}")
    return nav(prev, nxt)

def done_badge():
    return ('<span id="doneBadge" class="eyebrow" style="display:none;background:var(--go-ink);color:#fff;margin-left:8px">🎉 這一課完成！</span>')

def top(lid, label, title):
    L = [x for x in LESSONS if x["id"] == lid][0]
    return (f'<div class="crumb"><a href="index.html">冒險地圖</a> / {lesson_no(L)}</div>'
            f'<span class="eyebrow">{label}</span>' + done_badge() + f'<h1>{title}</h1>')

def write(lid, body, title):
    open(os.path.join(REPO, f"{lid}.html"), "w").write(page(lid, body, title, f' data-lesson="{lid}"'))

# ================= 積木圖鑑的資料表 =================
# 九個抽屜的常用積木，全部實測自 makecode.microbit.org zh-TW（編輯器 v9.0.12）。
# parts 的寫法：純字串＝積木上的文字，("s",x)＝白色方框，("r",x)＝圓角下拉，
#              ("n",cat,[...])＝積木裡面還卡著一塊小積木。
# 積木上的字一律照螢幕，desc（一句話）才用孩子聽得懂的講法。
# id 是給遊戲頁宣告「我用到哪幾塊」用的，改動要同步 GAMES 的 uses（build 時會檢查）。
def B(bid, cat, parts, desc, hat=False, more=False):
    """more=True：這塊在該抽屜底下的「更多」子抽屜裡，圖鑑會標出來。"""
    return dict(id=bid, cat=cat, parts=parts, desc=desc, hat=hat, more=more)



BLOCKS = [
    # ---- 基本（藍色）----
    B("basic.showNumber", "basic", ["顯示數字 ", ("s", "0")], "在螢幕上寫一個數字"),
    B("basic.showLeds", "basic", ["顯示指示燈 ", ("s", "5×5 格子")], "點格子，自己畫一張圖"),
    B("basic.showIcon", "basic", ["顯示圖示 ", ("s", "❤️")], "從現成的小圖裡挑一張"),
    B("basic.showString", "basic", ["顯示文字 ", ("s", "Hello!")], "讓字一個一個滑過去"),
    B("basic.clearScreen", "basic", ["清空畫面"], "把 25 顆燈全部關掉"),
    B("basic.forever", "basic", ["重複無限次"], "裡面的事一直做，不會停", hat=True),
    B("basic.onStart", "basic", [("s", "當啟動時")], "一開機就做裡面的事，只做一次", hat=True),
    B("basic.pause", "basic", ["暫停 ", ("s", "100"), " 毫秒"], "停一下下再做下一件（500 就是半秒）"),
    B("basic.showArrow", "basic", ["顯示箭頭 ", ("n", "math", ["箭頭數字 ", ("r", "北")])], "秀出一個指方向的箭頭"),
    # ---- 輸入（紫紅色）----
    B("event.onButton", "event", ["當按鈕 ", ("r", "A"), " 被按下"], "你按 A，它才做裡面的事", hat=True),
    B("event.onGesture", "event", ["當姿勢 ", ("r", "晃動"), " 發生"], "你搖它、翻它、歪一邊，它就做", hat=True),
    B("event.onPin", "event", ["當引腳 ", ("r", "P0"), " 被按下"], "手碰到金色的孔就做", hat=True),
    B("event.buttonIsPressed", "event", ["按鈕 ", ("r", "A"), " 被按下？"], "回答「現在有沒有在按」"),
    B("event.pinIsPressed", "event", ["引腳 ", ("r", "P0"), " 被按下？"], "回答「金色的孔現在有沒有被碰」"),
    B("event.lightLevel", "event", ["光線感測值"], "它感覺到的亮度（0 全黑、255 很亮）"),
    B("event.temperature", "event", ["溫度感測值 (°C)"], "它感覺到的溫度"),
    # ---- 音效（紅色）----
    B("music.playTone", "music", ["play tone ", ("s", "中音 C"), " for ", ("s", "1 拍"), " ", ("s", "until done")],
      "彈一個音，彈完會自己停。上面是英文，在「音高（Tone）」區第一塊"),
    B("music.ringTone", "music", ["演奏 音階 ", ("s", "中音 C")], "也是彈一個音，但它不會自己停"),
    B("music.rest", "music", ["rest for ", ("s", "1 拍")], "安靜一下下，不出聲"),
    B("music.stopAll", "music", ["停止播放所有音效"], "叫它閉嘴，馬上安靜"),
    # ---- LED（深紫色）----
    B("led.plot", "led", ["點亮 x ", ("s", "0"), " y ", ("s", "0")], "指定一顆燈亮起來"),
    B("led.unplot", "led", ["不點亮 x ", ("s", "0"), " y ", ("s", "0")], "指定一顆燈熄掉"),
    B("led.toggle", "led", ["點的狀態切換 x ", ("s", "0"), " y ", ("s", "0")], "亮的變暗、暗的變亮"),
    B("led.point", "led", ["點的狀態 x ", ("s", "0"), " y ", ("s", "0")], "回答「那顆燈現在亮不亮」"),
    B("led.brightness", "led", ["燈光 亮度設為 ", ("s", "255")], "整片燈調亮或調暗",
      more=True),   # 實測：在 LED 底下的「更多」裡，不在第一層
    # ---- 廣播（粉紅色）----
    B("radio.setGroup", "radio", ["廣播群組設為 ", ("s", "1")], "跟朋友約好同一個暗號"),
    B("radio.sendNumber", "radio", ["廣播發送數字 ", ("s", "0")], "隔空喊一個數字出去"),
    B("radio.sendString", "radio", ["廣播發送文字 ", ("s", " ")], "隔空喊一句話出去"),
    B("radio.onNumber", "radio", ["當收到廣播數字 ", ("r", "receivedNumber")], "聽到別人喊數字就做", hat=True),
    B("radio.onString", "radio", ["當收到廣播文字 ", ("r", "receivedString")], "聽到別人喊話就做", hat=True),
    # ---- 迴圈（綠色）----
    B("loop.repeat", "loop", ["重複 ", ("s", "4"), " 次 執行"], "裡面的事做 4 遍就停"),
    B("loop.while", "loop", ["重複 判斷 ", ("s", "false"), " 執行"], "只要條件還成立，就一直做"),
    B("loop.forIndex", "loop", ["計次 ", ("r", "index"), " 從 0 到 ", ("s", "4"), " 執行"], "從 0 數到 4，一邊數一邊做"),
    # ---- 邏輯（藍綠色）----
    B("logic.if", "logic", ["如果 ", ("s", "　"), " 那麼"], "條件成立才做裡面的事"),
    B("logic.ifElse", "logic", ["如果 ", ("s", "　"), " 那麼 … 否則"], "岔路口：成立走上面，不成立走下面"),
    B("logic.eq", "logic", [("s", "0"), " = ", ("s", "0")], "問「這兩個一樣嗎」"),
    B("logic.lt", "logic", [("s", "0"), " < ", ("s", "0")], "問「左邊比右邊小嗎」"),
    B("logic.and", "logic", [("s", "　"), " 且 ", ("s", "　")], "兩邊都成立，才算成立"),
    B("logic.or", "logic", [("s", "　"), " 或 ", ("s", "　")], "只要一邊成立，就算成立"),
    B("logic.true", "logic", ["true"], "「對」。旁邊還有一塊 false，是「不對」"),
    # ---- 變數（深紅色）----
    B("var.set", "var", ["變數 ", ("s", "x"), " 設為 ", ("s", "0")], "把盒子裡的東西整個換掉"),
    B("var.change", "var", ["變數 ", ("s", "x"), " 改變 ", ("s", "1")], "在原本的數字上再加"),
    B("var.get", "var", [("s", "x")], "圓圓的那塊，就是盒子裡現在裝的數字"),
    # ---- 數學（紫色）----
    B("math.add", "math", [("s", "0"), " + ", ("s", "0")], "加起來"),
    B("math.sub", "math", [("s", "0"), " - ", ("s", "0")], "減掉"),
    B("math.mul", "math", [("s", "0"), " × ", ("s", "0")], "乘起來"),
    B("math.div", "math", [("s", "0"), " / ", ("s", "0")], "除以"),
    B("math.random", "math", ["隨機取數 ", ("s", "0"), " 到 ", ("s", "10")], "抽籤，每次給不一樣的數字"),
]

# 圖鑑、遊戲「用到的積木」卡片的畫法（交給 MakeCode 渲染器）。
# 單獨一個運算式（0 = 0、true、x、0 + 0）TypeScript 畫不出來，實測會變成原始文字，所以改用 XML。
def _num(n):
    return f'<shadow type="math_number"><field name="NUM">{n}</field></shadow>'

def _cmp(op):
    return f'<block type="logic_compare"><field name="OP">{op}</field><value name="A">{_num(0)}</value><value name="B">{_num(0)}</value></block>'

def _arith(op):
    return f'<block type="math_arithmetic"><field name="OP">{op}</field><value name="A">{_num(0)}</value><value name="B">{_num(0)}</value></block>'

BLOCK_VIEW = {
    "basic.showNumber": ("ts", "basic.showNumber(0)"),
    "basic.showLeds": ("ts", leds_ts(EMPTY)),
    "basic.showIcon": ("ts", "basic.showIcon(IconNames.Heart)"),
    "basic.showString": ("ts", 'basic.showString("Hello!")'),
    "basic.clearScreen": ("ts", "basic.clearScreen()"),
    "basic.forever": ("ts", ts_forever()),
    "basic.onStart": ("xml", '<block type="pxt-on-start"></block>'),
    "basic.pause": ("ts", "basic.pause(100)"),
    "basic.showArrow": ("ts", "basic.showArrow(ArrowNames.North)"),
    "event.onButton": ("ts", ts_button("A")),
    "event.onGesture": ("ts", ts_gesture("Shake")),
    "event.onPin": ("ts", ts_pin("P0")),
    "event.buttonIsPressed": ("ts", "input.buttonIsPressed(Button.A)"),
    "event.pinIsPressed": ("ts", "input.pinIsPressed(TouchPin.P0)"),
    "event.lightLevel": ("ts", "input.lightLevel()"),
    "event.temperature": ("ts", "input.temperature()"),
    "music.playTone": ("ts", tone_ts()),
    "music.ringTone": ("ts", "music.ringTone(262)"),
    "music.rest": ("ts", "music.rest(music.beat(BeatFraction.Whole))"),
    "music.stopAll": ("ts", "music.stopAllSounds()"),
    "led.plot": ("ts", "led.plot(0, 0)"),
    "led.unplot": ("ts", "led.unplot(0, 0)"),
    "led.toggle": ("ts", "led.toggle(0, 0)"),
    "led.point": ("ts", "led.point(0, 0)"),
    "led.brightness": ("ts", "led.setBrightness(255)"),
    "radio.setGroup": ("ts", "radio.setGroup(1)"),
    "radio.sendNumber": ("ts", "radio.sendNumber(0)"),
    "radio.sendString": ("ts", 'radio.sendString("")'),
    "radio.onNumber": ("ts", ts_radio_number()),
    "radio.onString": ("ts", ts_radio_string()),
    "loop.repeat": ("ts", ts_repeat(4)),
    "loop.while": ("ts", "while (false) {\n\n}"),
    "loop.forIndex": ("ts", "for (let index = 0; index <= 4; index++) {\n\n}"),
    "logic.if": ("ts", ts_if("true", ())),
    "logic.ifElse": ("ts", ts_if("true", (), ())),
    "logic.eq": ("xml", _cmp("EQ")),
    "logic.lt": ("xml", _cmp("LT")),
    "logic.and": ("xml", '<block type="logic_operation"><field name="OP">AND</field></block>'),
    "logic.or": ("xml", '<block type="logic_operation"><field name="OP">OR</field></block>'),
    "logic.true": ("xml", '<block type="logic_boolean"><field name="BOOL">TRUE</field></block>'),
    "var.set": ("ts", "x = 0"),
    "var.change": ("ts", "x += 1"),
    "var.get": ("xml", '<variables><variable id="vx">x</variable></variables>'
                       '<block type="variables_get"><field name="VAR" id="vx">x</field></block>'),
    "math.add": ("xml", _arith("ADD")),
    "math.sub": ("xml", _arith("MINUS")),
    "math.mul": ("xml", _arith("MULTIPLY")),
    "math.div": ("xml", _arith("DIVIDE")),
    "math.random": ("ts", "randint(0, 10)"),
}

def render_dex_block(b):
    kind, src = BLOCK_VIEW[b["id"]]
    return mcx(src) if kind == "xml" else mc(src)

DEX_CATS = ["basic", "event", "music", "led", "radio", "loop", "logic", "var", "math"]

# ================= 積木圖鑑（blocks.html）=================
def build_blocks():
    total = len(BLOCKS)

    tabs, panels = [], []
    for ci, c in enumerate(DEX_CATS):
        name, color = DRAWER[c]
        items = [(i, b) for i, b in enumerate(BLOCKS) if b["cat"] == c]
        cur = " cur" if ci == 0 else ""
        tabs.append(f'<button class="dextab{cur}" data-cat="{c}">{dot(c)}'
                    f'<span>{esc(name)}</span><span class="cnt">{len(items)}</span></button>')
        cards = []
        for i, b in items:
            more_tag = ('<span class="moretag">📂 在「更多」裡</span>'
                        if b.get("more") else '')
            cards.append(
                f'<div class="dexcard" data-i="{i}" data-cat="{c}">'
                f'<span class="box"></span>'
                f'<div class="bwrap">{render_dex_block(b)}</div>'
                f'<p class="d">{esc(b["desc"])}</p>{more_tag}'
                f'<span class="medal">🏅</span></div>')
        panels.append(f'<div class="dexpanel{cur}" data-cat="{c}">' + "".join(cards) + '</div>')

    opts = "".join(
        f'<button class="qopt" data-cat="{c}">{dot(c)}<span>{esc(DRAWER[c][0])}</span></button>'
        for c in DEX_CATS)

    body = (
        '<div class="crumb"><a href="index.html">冒險地圖</a> / 積木圖鑑</div>'
        '<span class="eyebrow">認識積木</span>'
        '<span id="dexBadge" class="eyebrow" style="display:none;background:var(--go-ink);color:#fff;margin-left:8px">'
        '🎉 全部收集完成！</span>'
        '<h1>🔍 積木圖鑑</h1>'

        + goal("🗂️", f"把 <b>{total} 塊</b>積木看熟，以後上課<b>不用一直找</b>。")

        + note("🧱 還不太認得積木？",
               "這一頁是<b>查東西用</b>的，一次攤開 48 塊。<br>"
               "如果還不熟，先去 <a href=\"learn.html\">積木入門</a> 一塊一塊看，那邊有帶著做。")

        + '<p>micro:bit 的積木放在<b>九個抽屜</b>裡。</p>'
        '<p>每個抽屜有自己的<b>顏色</b>。顏色記起來，就找得很快 🎨</p>'

        + '<div class="bar101"><div class="fill" id="p101fill"></div>'
        '<span class="txt">收集了 <b id="p101">0</b> / ' + str(total) + ' 塊</span></div>'

        + '<div class="modes">'
        '<button class="mode cur" id="modeDex">📖 翻圖鑑</button>'
        '<button class="mode" id="modeQuiz">🎯 來考考我</button>'
        '</div>'

        # ---- 圖鑑 ----
        + '<section class="dex" id="dex">'
        + '<div class="dextabs">' + "".join(tabs) + '</div>'
        + note("👆 怎麼玩", "點一下卡片，就表示「這塊我看過了」✅<br>"
                           "九個抽屜都翻一翻，再去玩「來考考我」。")
        + "".join(panels)
        + '</section>'

        # ---- 測驗 ----
        + '<section class="quiz" id="quiz" hidden>'
        '<div class="qhead">這塊積木在<b>哪一個抽屜</b>？</div>'
        '<div class="qblock" id="qblock"></div>'
        '<div class="quizopts">' + opts + '</div>'
        '<div class="qmsg" id="qmsg"></div>'
        '<button class="btn g" id="qnext" style="display:none">下一題 →</button>'
        '</section>'

        + '<div class="nav"><a class="btn ghost" href="index.html">← 回地圖</a>'
        '<span class="sp"></span>'
        '<a class="btn g" href="l0.html">準備篇：送進板子 →</a></div>'
    )
    open(os.path.join(REPO, "blocks.html"), "w").write(
        page("blocks", body, "積木圖鑑：認識所有積木", ' data-lesson="blocks"'))

# ================= 積木入門（learn.html）=================
# 圖鑑是「已經認得積木的人拿來查」的；這條路是「還不認得」的孩子一塊一塊走。
# 每一塊 = 一張步驟卡，所以專注模式（一次只展開一塊）和打勾進度自動就有。
# play 欄位：None 代表不給播放鍵（我們沒把握忠實重現，例如跑馬燈文字、聲音、數字字形）。
LEARN = [
    ("basic.onStart", "一開機就做一次裡面的事。所有程式都從它開始。", None,
     "開一個新專案，看看畫面上是不是已經有它了。",
     "找到那塊寫著「當啟動時」的積木 → 打勾 ✅"),

    ("basic.showIcon", "從現成的小圖裡挑一張，畫在 25 顆燈上。",
     ([(EMPTY, 250), (HEART, 1600)], False),
     "把它拖進「當啟動時」裡面，點圖案選<b>愛心</b>。",
     "假的那台亮出一顆愛心 ❤️"),

    ("basic.showLeds", "自己點格子畫圖——想畫什麼都可以。",
     ([(SMILE, 1600)], False),
     "拖進「當啟動時」，在積木上的格子點出一張笑臉。",
     "假的那台出現你畫的圖 😊"),

    ("basic.clearScreen", "把 25 顆燈全部關掉，畫面變黑。",
     ([(HEART, 900), (EMPTY, 900)], True),
     "放在「顯示圖示」的<b>下面</b>。",
     "圖案亮一下就被擦掉了"),

    ("basic.pause", "停在現在的畫面一下下，再做下一件事。<b>500 就是半秒</b>。",
     ([(HEART, 1000), (EMPTY, 250)], True),
     "放在「顯示圖示」和「清空畫面」<b>中間</b>，數字改成 <code>500</code>。",
     "圖案會<b>停一下</b>才被擦掉"),

    ("basic.forever", "裡面的事<b>一直做、不會停</b>。做動畫都靠它。",
     ([(SMILE, 500), (SAD, 500)], True),
     "把兩張圖和兩個「暫停」放進去。",
     "兩張圖<b>一直輪流</b>換 🎞️"),

    ("basic.showNumber", "在燈上寫一個數字。", None,
     "拖進「當啟動時」，把 <code>0</code> 改成你的年紀。",
     "數字出現在假的那台上 🔢"),

    ("basic.showString", "讓字<b>一個一個滑過去</b>（要用英文字母）。", None,
     "拖進「當啟動時」，把 <code>Hello!</code> 改成你的名字。",
     "名字一個字母一個字母滑過去 ➡️"),

    ("event.onButton", "你<b>按 A</b>，它才做裡面的事。平常就乖乖等你。",
     ([(EMPTY, 1), (HEART, 1500)], False, "🅰️ 按按鈕看看"),
     "拖到<b>空白的地方</b>，不用放進「當啟動時」。裡面放一個「顯示圖示」。",
     "點 A → 圖案跳出來"),

    ("event.onGesture", "你<b>搖它</b>，它才做裡面的事。",
     ([(EMPTY, 1), (SMILE, 1500)], False, "🤸 搖一搖看看"),
     "拖到空白的地方，裡面放一個「顯示圖示」。",
     "搖一搖（假的那台按 SHAKE）→ 圖案跳出來"),

    ("math.random", "抽籤 🎰 每次給你一個<b>不一定</b>的數字。", None,
     "先拖到空白的地方放著，把 <code>10</code> 改成 <code>6</code>。",
     "積木上寫著「隨機取數 0 到 6」"),

    ("var.set", "把盒子裡的數字<b>整個換掉</b>。", None,
     "先按「建立一個變數…」做一個叫 <code>x</code> 的盒子，再把這塊拖進「當啟動時」。",
     "畫面沒變化——這一步是在做準備，是正常的 👍"),

    ("var.change", "在盒子<b>原本的數字上再加</b>。加 <code>-1</code> 就是減 1。", None,
     "放進一頂「當按鈕 A 被按下」的帽子裡。",
     "點 A 還沒反應，因為還沒叫它秀出來"),

    ("var.get", "圓圓的那塊，就是<b>盒子裡現在的數字</b>。它可以塞進別的積木的白框框。", None,
     "把它<b>拖進</b>「顯示數字」的白色框框裡。",
     "點 A → 1、2、3⋯⋯它記住了！"),

    ("logic.ifElse", "一個<b>岔路口</b>：條件成立走上面，不成立走下面。每次<b>只走一條</b>。", None,
     "要挑<b>有「否則」</b>的那一塊（抽屜裡有兩塊很像的）。",
     "架子搭好了，裡面還空空的"),

    # ---- 第二階：第 6～10 課會遇到的 ----
    ("loop.repeat", "裡面的事<b>做幾遍就停</b>。跟「重複無限次」不一樣，它<b>數得完</b>。",
     ([(HEART, 380), (EMPTY, 260)], False, "▶️ 看它做 4 遍就停", 4),
     "拖進「當啟動時」，<code>4</code> 先不用改。",
     "亮 <b>4 下就停了</b>，不會一直閃"),

    ("logic.if", "只有一條路：條件成立才做裡面的事，<b>不成立就跳過</b>。", None,
     "抽屜裡有兩塊很像，這次挑<b>沒有「否則」</b>的那一塊。",
     "架子搭好了，六角形的洞還空著"),

    ("logic.eq", "問一句：<b>這兩個一樣嗎？</b>一樣就回答「是」。", None,
     "把它拖進「如果」的<b>六角形洞</b>裡。",
     "六角形的洞剛剛好被塞滿 ✅"),

    ("logic.lt", "問一句：<b>左邊比右邊小嗎？</b>點中間的選單還可以換成 <b>&gt;</b>。", None,
     "拖出來放旁邊，點一下中間的選單，看看有哪些可以換。",
     "選單裡有 ＝、＜、＞ 可以挑"),

    ("basic.showArrow", "在燈上畫一個<b>指方向的箭頭</b>：北是上、南是下、西是左、東是右。", None,
     "拖進「當啟動時」，選單選<b>西</b>（就是左邊）。",
     "假的那台出現一個指左邊的箭頭 ⬅️"),

    ("event.lightLevel", "圓圓的一塊，回答<b>現在有多亮</b>：<b>0</b> 是全黑、<b>255</b> 是很亮。", None,
     "把它拖進「顯示數字」的白色框框裡。",
     "用手<b>蓋住板子</b>，數字就變小 🌑"),

    ("event.temperature", "圓圓的一塊，回答<b>現在幾度</b>（攝氏）。", None,
     "把它拖進「顯示數字」的白色框框裡。",
     "秀出室溫，大概二十幾度 🌡️"),

    ("music.playTone", "彈一個音，<b>彈完會自己停</b>。上面是英文，認得 <b>中音 C</b> 就對了。",
     ("sound", [(NOTE_HZ["中音 C"], 700)], "🔊 按一下聽「叮」一聲"),
     "在<b>音高（Tone）</b>那一區拿<b>第一塊</b>（長長的英文那塊），什麼都不用改。",
     "「叮」一聲<b>就停了</b> 🎵"),

    ("music.ringTone", "也是彈一個音，但它<b>不會自己停</b>，會一直叫下去。",
     ("sound", [(NOTE_HZ["中音 C"], None)], "🔊 按一下（它不會自己停！）"),
     "這塊<b>先別用</b>。認得它比較短、寫中文就好——很多人會拿錯成這塊。",
     "按下去<b>一直響</b>，要按「讓它閉嘴」才停 🔇"),

    ("radio.setGroup", "先<b>對頻道</b>。兩台要講話，號碼<b>得一樣</b>，不然聽不到。", None,
     "放進「當啟動時」，<b>兩台</b>板子都要放，號碼設一樣的。",
     "畫面沒變化——這一步是在做準備，正常 👍"),

    ("radio.sendNumber", "把一個數字<b>喊出去</b>，附近同頻道的板子都聽得到。", None,
     "放進一頂「當按鈕 A 被按下」的帽子裡。",
     "自己這台看不出變化，要另一台才看得到 📡"),

    ("radio.onNumber", "一頂<b>耳朵帽子</b>：聽到數字就做裡面的事，"
     "<code>receivedNumber</code> 就是聽到的那個數字。", None,
     "拖到空白的地方，裡面放「顯示數字」，再把 <code>receivedNumber</code> 拖進白框框。",
     "要<b>兩台</b>：一台按 A，另一台亮出數字（假的那台會自動變兩台）🎉"),

    # ---- 第三階：遊戲區和第 11、12 課會用到的 ----
    ("led.plot", "指定<b>一顆</b>燈亮起來。<b>x</b> 是左右第幾個、<b>y</b> 是上下第幾排（都從 0 數）。",
     ([(EMPTY, 250), (CENTER, 1600)], False),
     "拖進「當啟動時」，<code>x</code> 和 <code>y</code> 都打 <code>2</code>。",
     "正中央亮起一顆燈 💡"),

    ("led.unplot", "指定一顆燈<b>熄掉</b>。跟「點亮」剛好相反。",
     ([(CENTER, 900), (EMPTY, 900)], True),
     "放在「點亮 x 2 y 2」的<b>下面</b>，中間夾一塊「暫停 500」。",
     "燈亮一下就被關掉了"),

    ("led.toggle", "那顆燈<b>亮的變暗、暗的變亮</b>。一塊就能做閃爍。",
     ([(CENTER, 600), (EMPTY, 600)], True),
     "放進「重複無限次」，後面加一塊「暫停 500」。",
     "正中央那顆<b>一閃一閃</b> ✨"),

    ("led.point", "圓圓的<b>問句</b>：那顆燈<b>現在亮不亮</b>？回答「是」或「不是」。", None,
     "把它拖進「如果」的六角形洞裡。",
     "六角形的洞被塞滿了，但還看不出效果"),

    ("led.brightness", "整片燈<b>調亮或調暗</b>。<b>0</b> 最暗、<b>255</b> 最亮。", None,
     "放在「顯示圖示」的<b>前面</b>，數字改成 <code>64</code>。",
     "圖案變得<b>比較暗</b>（要看真的板子才明顯）"),

    ("math.add", "兩個數字<b>加起來</b>。", None,
     "把它拖進「顯示數字」的白框框，兩邊打 <code>2</code> 和 <code>3</code>。",
     "螢幕上出現 <b>5</b>"),

    ("math.sub", "左邊<b>減掉</b>右邊。", None,
     "拖進「顯示數字」，打 <code>10</code> 減 <code>3</code>。",
     "螢幕上出現 <b>7</b>"),

    ("math.mul", "兩個數字<b>乘起來</b>（<b>×</b> 念做「乘」）。", None,
     "拖進「顯示數字」，打 <code>3</code> 乘 <code>4</code>。",
     "螢幕上出現 <b>12</b>"),

    ("math.div", "左邊<b>除以</b>右邊（<b>/</b> 念做「除以」）。", None,
     "拖進「顯示數字」，打 <code>10</code> 除以 <code>2</code>。",
     "螢幕上出現 <b>5</b>"),

    ("logic.and", "<b>兩邊都成立</b>才算成立。像「下雨<b>而且</b>沒帶傘」。", None,
     "拖進「如果」的洞裡，兩邊各塞一個問句。",
     "要<b>兩件事同時成立</b>，裡面的事才會做"),

    ("logic.or", "<b>只要一邊成立</b>就算成立。像「按 A <b>或</b>按 B 都可以」。", None,
     "跟「且」一樣拖進「如果」，兩邊各塞一個問句。",
     "<b>其中一個</b>成立就會做"),

    ("logic.true", "<b>「對」</b>。旁邊還有一塊 <code>false</code>，是「不對」。", None,
     "先拖出來放旁邊，點一下選單看看可以換成 <code>false</code>。",
     "選單裡有 true 和 false 兩種"),

    ("loop.while", "<b>只要條件還成立，就一直做</b>。條件一不成立就停。", None,
     "拖進「當啟動時」，把一塊「＜」塞進六角形的洞。",
     "架子搭好了，裡面還空空的"),

    ("loop.forIndex", "從 <b>0 數到 4</b>，一邊數一邊做。<code>index</code> 就是現在數到幾。", None,
     "拖進「當啟動時」，裡面放「顯示數字」，把 <code>index</code> 拖進白框框。",
     "螢幕依序出現 0、1、2、3、4 🔢"),

    ("event.onPin", "<b>手碰到金色的孔</b>（P0）它才做。要另一隻手按著 <b>GND</b> 才有反應。",
     ([(EMPTY, 1), (HEART, 1500)], False, "🖐 摸摸看"),
     "拖到空白的地方，裡面放一個「顯示圖示」。",
     "碰一下 P0 → 圖案跳出來"),

    ("event.buttonIsPressed", "圓圓的<b>問句</b>：<b>現在</b>有沒有在按 A？回答「是」或「不是」。", None,
     "把它拖進「如果」的六角形洞裡。",
     "跟「當按鈕 A 被按下」不一樣——這塊是<b>問現在</b>，不是等你按"),

    ("event.pinIsPressed", "圓圓的問句：<b>現在</b>金色的孔有沒有被碰到？", None,
     "把它拖進「如果」的六角形洞裡。",
     "六角形的洞剛好被塞滿 ✅"),

    ("music.rest", "<b>安靜一下下</b>，不出聲。用來在兩個音中間空一拍。",
     ("sound", [(NOTE_HZ["中音 C"], 500), (0, 500), (NOTE_HZ["中音 E"], 500)], "🔊 叮—(停)—叮"),
     "夾在兩塊 <b>play tone</b> 中間。",
     "兩聲中間<b>空了一下</b> 🎵"),

    ("music.stopAll", "<b>叫它閉嘴</b>，馬上安靜。聲音停不下來時就用這塊。", None,
     "放進一頂「當按鈕 A 被按下」的帽子裡。",
     "之後聲音一直響的時候，點 A 就會停 🔇"),

    ("radio.sendString", "把一句<b>話</b>喊出去（英文字母）。跟「發送數字」是兄弟。", None,
     "放進「當按鈕 A 被按下」，打 <code>HI</code>。",
     "自己這台看不出變化，要另一台才看得到 📡"),

    ("radio.onString", "一頂<b>耳朵帽子</b>：聽到話就做，<code>receivedString</code> 就是聽到的那句。", None,
     "拖到空白的地方，裡面放「顯示文字」，把 <code>receivedString</code> 拖進框框。",
     "要<b>兩台</b>：一台按 A，另一台滑出 HI 🎉"),
]

LEARN_NAME = {
    "basic.onStart":     ("當啟動時", "當啟動時"),
    "basic.showIcon":    ("顯示圖示", "顯示圖示"),
    "basic.showLeds":    ("顯示指示燈", "顯示指示燈"),
    "basic.clearScreen": ("清空畫面", "清空畫面"),
    "basic.pause":       ("暫停 100 毫秒", "暫停 100 毫秒"),
    "basic.forever":     ("重複無限次", "重複無限次"),
    "basic.showNumber":  ("顯示數字", "顯示數字"),
    "basic.showString":  ("顯示文字", "顯示文字"),
    "event.onButton":    ("當按鈕 A 被按下", "當按鈕 A 被按下"),
    "event.onGesture":   ("當姿勢 晃動 發生", "當姿勢 晃動 發生"),
    "math.random":       ("隨機取數", "隨機取數 0 到 10"),
    "var.set":           ("變數 x 設為", None),
    "var.change":        ("變數 x 改變", None),
    "var.get":           ("圓圓的 x", None),
    "logic.ifElse":      ("如果…那麼…否則", "如果 … 那麼 … 否則"),
    "loop.repeat":       ("重複 4 次", "重複 4 次 執行"),
    "logic.if":          ("如果…那麼", "如果 … 那麼"),
    "logic.eq":          ("＝（一樣嗎）", "="),
    "logic.lt":          ("＜（比較小）", "<"),
    "basic.showArrow":   ("顯示箭頭", "顯示箭頭"),
    "event.lightLevel":  ("光線感測值", "光線感測值"),
    "event.temperature": ("溫度感測值", "溫度感測值 (°C)"),
    "music.playTone":    ("play tone（會自己停）", "play tone 中音 C for 1 拍 until done"),
    "music.ringTone":    ("演奏 音階（不會停）", "演奏 音階 中音 C"),
    "radio.setGroup":    ("廣播群組設為", "廣播群組設為 1"),
    "radio.sendNumber":  ("廣播發送數字", "廣播發送數字 0"),
    "radio.onNumber":    ("當收到廣播數字", "當收到廣播數字 receivedNumber"),
    "led.plot":              ("點亮 x y", "點亮 x 0 y 0"),
    "led.unplot":            ("不點亮 x y", "不點亮 x 0 y 0"),
    "led.toggle":            ("點的狀態切換", "點的狀態切換 x 0 y 0"),
    "led.point":             ("點的狀態（問句）", "點的狀態 x 0 y 0"),
    "led.brightness":        ("燈光 亮度設為", "燈光 亮度設為 255"),
    "math.add":              ("＋（加）", "+"),
    "math.sub":              ("－（減）", "-"),
    "math.mul":              ("×（乘）", "×"),
    "math.div":              ("／（除）", "/"),
    "logic.and":             ("且", "且"),
    "logic.or":              ("或", "或"),
    "logic.true":            ("true（對）", "true"),
    "loop.while":            ("重複 判斷", "重複 判斷 false 執行"),
    "loop.forIndex":         ("計次 從 0 到 4", "計次 從 0 到 4 執行"),
    "event.onPin":           ("當引腳 P0 被按下", "當引腳 P0 被按下"),
    "event.buttonIsPressed": ("按鈕 A 被按下？", "按鈕 A 被按下？"),
    "event.pinIsPressed":    ("引腳 P0 被按下？", "引腳 P0 被按下？"),
    "music.rest":            ("rest（休息一下）", "rest for 1 拍"),
    "music.stopAll":         ("停止播放所有音效", "停止播放所有音效"),
    "radio.sendString":      ("廣播發送文字", "廣播發送文字"),
    "radio.onString":        ("當收到廣播文字", "當收到廣播文字 receivedString"),
}

# 沒有播放鍵的積木，預設說「要配別的積木才看得到」；理由不一樣的在這裡各別講清楚，
# 免得孩子以為是網頁壞了。尤其「顯示箭頭」——我們沒有可信的箭頭圖樣，寧可不畫。
LEARN_NOPLAY = {
    "basic.showArrow": ("🧭 箭頭長什麼樣，這頁不畫給你看",
                        "我們手上<b>沒有可靠的箭頭圖樣</b>，不想畫錯騙你——"
                        "到 MakeCode 選一個方向按一下，真的那台就會秀給你看。"),
    "event.lightLevel": ("🔢 它給的是<b>數字</b>，不是圖",
                         "所以這裡沒有播放鍵。等一下把它塞進「顯示數字」就看得到了。"),
    "event.temperature": ("🔢 它給的是<b>數字</b>，不是圖",
                          "所以這裡沒有播放鍵。等一下把它塞進「顯示數字」就看得到了。"),
    "radio.setGroup": ("📡 廣播要<b>兩台</b>才看得出效果",
                       "真的板子要兩台，所以這裡沒有播放鍵。<br>不過<b>畫面上「假的那台」用到廣播就會自動變成兩台</b>，第 10 課就會玩到 👍"),
    "radio.sendNumber": ("📡 廣播要<b>兩台</b>才看得出效果",
                         "真的板子要兩台，所以這裡沒有播放鍵。<br>不過<b>畫面上「假的那台」用到廣播就會自動變成兩台</b>，第 10 課就會玩到 👍"),
    "radio.onNumber": ("📡 廣播要<b>兩台</b>才看得出效果",
                       "真的板子要兩台，所以這裡沒有播放鍵。<br>不過<b>畫面上「假的那台」用到廣播就會自動變成兩台</b>，第 10 課就會玩到 👍"),
    "led.brightness": ("🔅 中間的亮度，這頁的假螢幕畫不出來",
                       "它只有<b>亮</b>和<b>暗</b>兩種，演不出「比較暗」——"
                       "這個要看真的板子才明顯，我們不假裝。"),
    "led.point": ('❓ 圓圓的問句，答案是「是／不是」', '它不會在燈上畫東西，要配「如果」才看得出效果。'),
    "event.buttonIsPressed": ('❓ 圓圓的問句，答案是「是／不是」', '它不會在燈上畫東西，要配「如果」才看得出效果。'),
    "event.pinIsPressed": ('❓ 圓圓的問句，答案是「是／不是」', '它不會在燈上畫東西，要配「如果」才看得出效果。'),
    "math.add": ('🔢 算出來的是<b>數字</b>，不是圖', '要配「顯示數字」才看得到。'),
    "math.sub": ('🔢 算出來的是<b>數字</b>，不是圖', '要配「顯示數字」才看得到。'),
    "math.mul": ('🔢 算出來的是<b>數字</b>，不是圖', '要配「顯示數字」才看得到。'),
    "math.div": ('🔢 算出來的是<b>數字</b>，不是圖', '要配「顯示數字」才看得到。'),
    "music.stopAll": ("🔇 要先有聲音在響，才看得出它的用處",
                      "上面「演奏 音階」那張按下去不會自己停，這塊就是用來停它的。"),
    "radio.sendString": ('📡 廣播要<b>兩台</b>才看得出效果', '真的板子要兩台，所以這裡沒有播放鍵。<br>不過<b>畫面上「假的那台」用到廣播就會自動變成兩台</b>，第 10 課就會玩到 👍'),
    "radio.onString": ('📡 廣播要<b>兩台</b>才看得出效果', '真的板子要兩台，所以這裡沒有播放鍵。<br>不過<b>畫面上「假的那台」用到廣播就會自動變成兩台</b>，第 10 課就會玩到 👍'),
}

# 「換你做」的答案：做完應該長什麼樣，預設收起來（先自己拼，再對答案）。
# 只放真的有東西可拼的卡——像「當啟動時」「挑有否則的那塊」「＜ 點選單看看」，
# 答案會跟卡片最上面那塊一模一樣，放了只是多一次點擊。
LEARN_ANSWER = {
    "basic.showIcon":    mcp("basic.showIcon(IconNames.Heart)"),
    "basic.showLeds":    mcp(leds_ts(SMILE)),
    "basic.clearScreen": mcp("basic.showIcon(IconNames.Heart)\nbasic.clearScreen()"),
    "basic.pause":       mcp("basic.showIcon(IconNames.Heart)\nbasic.pause(500)\nbasic.clearScreen()"),
    "basic.forever":     mcp(ts_forever("basic.showIcon(IconNames.Happy)", "basic.pause(500)",
                                        "basic.showIcon(IconNames.Sad)", "basic.pause(500)")),
    "basic.showNumber":  mcp("basic.showNumber(8)"),
    "basic.showString":  mcp('basic.showString("TOM")'),
    "event.onButton":    mcp(ts_button("A", "basic.showIcon(IconNames.Heart)")),
    "event.onGesture":   mcp(ts_gesture("Shake", "basic.showIcon(IconNames.Happy)")),
    "math.random":       mc("randint(0, 6)"),
    "var.set":           mcp("let x = 0"),
    "var.change":        mcp(ts_button("A", "x += 1")),
    "var.get":           mcp(ts_button("A", "x += 1", "basic.showNumber(x)")),
    "loop.repeat":       mcp(ts_repeat(4)),
    "logic.eq":          mc(ts_if("0 == 0", ())),
    "basic.showArrow":   mcp("basic.showArrow(ArrowNames.West)"),
    "event.lightLevel":  mcp("basic.showNumber(input.lightLevel())"),
    "event.temperature": mcp("basic.showNumber(input.temperature())"),
    "radio.setGroup":    mcp("radio.setGroup(1)"),
    "radio.sendNumber":  mcp(ts_button("A", "radio.sendNumber(1)")),
    "radio.onNumber":    mcp(ts_radio_number("basic.showNumber(receivedNumber)")),
    "led.plot":              mcp("led.plot(2, 2)"),
    "led.unplot":            mcp("led.plot(2, 2)\nbasic.pause(500)\nled.unplot(2, 2)"),
    "led.toggle":            mcp(ts_forever("led.toggle(2, 2)", "basic.pause(500)")),
    "led.point":             mc(ts_if("led.point(2, 2)", ("basic.showIcon(IconNames.Yes)",))),
    "led.brightness":        mcp("led.setBrightness(64)\nbasic.showIcon(IconNames.Heart)"),
    "math.add":              mcp("basic.showNumber(2 + 3)"),
    "math.sub":              mcp("basic.showNumber(10 - 3)"),
    "math.mul":              mcp("basic.showNumber(3 * 4)"),
    "math.div":              mcp("basic.showNumber(10 / 2)"),
    "logic.and":             mc(ts_if("input.buttonIsPressed(Button.A) && input.buttonIsPressed(Button.B)", ())),
    "logic.or":              mc(ts_if("input.buttonIsPressed(Button.A) || input.buttonIsPressed(Button.B)", ())),
    "loop.while":            mcp("while (0 < 5) {\n\n}"),
    "loop.forIndex":         mcp("for (let index = 0; index <= 4; index++) {\n    basic.showNumber(index)\n}"),
    "event.onPin":           mcp(ts_pin("P0", "basic.showIcon(IconNames.Heart)")),
    "event.buttonIsPressed": mc(ts_if("input.buttonIsPressed(Button.A)", ("basic.showIcon(IconNames.Heart)",))),
    "event.pinIsPressed":    mc(ts_if("input.pinIsPressed(TouchPin.P0)", ("basic.showIcon(IconNames.Heart)",))),
    "music.rest":            mcp(tone_ts() + "\nmusic.rest(music.beat(BeatFraction.Whole))\n" + tone_ts("中音 E")),
    "music.stopAll":         mcp(ts_button("A", "music.stopAllSounds()")),
    "radio.sendString":      mcp(ts_button("A", 'radio.sendString("HI")')),
    "radio.onString":        mcp(ts_radio_string("basic.showString(receivedString)")),
}

STAGE2_FROM = "loop.repeat"      # 從這一塊開始是第二階
# 這兩塊開新專案就在畫面上，不能叫孩子去抽屜找（他會翻不到而卡住）。
LEARN_NOFIND = {
    "basic.onStart":  "<b>不用去抽屜找</b>——開一個新專案，它<b>本來就在畫面上</b>",
    "basic.forever":  "<b>不用去抽屜找</b>——它跟「當啟動時」一樣，開新專案就在畫面上"
                      "（它是<b>基本</b>抽屜的積木，<b>藍色</b>的）",
}

STAGE3_FROM = "led.plot"         # 從這一塊開始是第三階

# ================= 積木入門的通關題庫（2026-10-17）=================
# 積木圖只能在頁面載入時由 MakeCode 畫，JS 沒辦法臨時換程式，所以每章在這裡先出好幾個變體，
# 頁面上一次只秀一個，「換一題」再換另一個。
# 每個變體同時算出「正確答案」和「每一種錯誤想法會算出的數字」：孩子打錯時，
# 對到哪一種錯誤想法就只亮那一句提示（跟第 4 課的通關數字同一套，見 numcheck）。
# 種子固定，所以每次 build 出來的題目都一樣，git diff 才看得懂。

# ---- 小小直譯器：同一份程式（tuple 寫法）既能畫成積木，也能「照錯誤想法」跑一遍 ----
# 敘述：("set",v,e) ("chg",v,e) ("show",e) ("if",c,then,els|None) ("rep",n,body)
#       ("while",c,body) ("for",n,body)  ← 計次 從 0 到 n
#       ("plot",x,y) ("unplot",x,y) ("toggle",x,y)
# 運算：整數 | 變數名 | (op,a,b)，op 是 + - * /
# 條件：("==",a,b) ("<",a,b) (">",a,b) ("and",c1,c2) ("or",c1,c2)
def _ts_e(e):
    if isinstance(e, int):
        return str(e)
    if isinstance(e, str):
        return e
    op, a, b = e
    wrap = lambda x: f"({_ts_e(x)})" if isinstance(x, tuple) else _ts_e(x)
    return f"{wrap(a)} {op} {wrap(b)}"

def _ts_c(c):
    op, a, b = c
    if op in ("and", "or"):
        return f"{_ts_c(a)} {'&&' if op == 'and' else '||'} {_ts_c(b)}"
    return f"{_ts_e(a)} {op} {_ts_e(b)}"

def _ts_prog(prog, declared=None):
    declared = set() if declared is None else declared
    out = []
    for st in prog:
        k = st[0]
        if k == "set":
            out.append(("let " if st[1] not in declared else "") + f"{st[1]} = {_ts_e(st[2])}")
            declared.add(st[1])
        elif k == "chg":
            out.append(f"{st[1]} += {_ts_e(st[2])}")
        elif k == "show":
            out.append(f"basic.showNumber({_ts_e(st[1])})")
        elif k == "if":
            out.append(ts_if(_ts_c(st[1]), (_ts_prog(st[2], declared),),
                             None if st[3] is None else (_ts_prog(st[3], declared),)))
        elif k == "rep":
            out.append(ts_repeat(st[1], _ts_prog(st[2], declared)))
        elif k == "while":
            out.append(f"while ({_ts_c(st[1])}) {{\n" + _body((_ts_prog(st[2], declared),)) + "\n}")
        elif k == "for":
            out.append(f"for (let index = 0; index <= {st[1]}; index++) {{\n"
                       + _body((_ts_prog(st[2], declared),)) + "\n}")
        elif k in ("plot", "unplot", "toggle"):
            out.append(f"led.{k}({st[1]}, {st[2]})")
    return "\n".join(out)

# 錯誤想法（mode）：
#   setadd   以為「設為」是加上去        changeset 以為「改變」是整個換掉
#   flip     如果的條件看反了            always    沒有否則的「如果」，裡面一定會做
#   once     重複／重複判斷只做一次      forn      計次 0 到 n 以為只做 n 次（漏了 0）
#   le       把 ＜ 當成 ≦               andor     把「且」當成「或」   orand  把「或」當成「且」
#   subadd / divmul / muladd  把 － 看成 ＋、／看成 ×、× 看成 ＋
#   nounplot 以為「不點亮」沒作用        toggleon  以為「切換」一定是點亮
#   dup      同一顆點兩次算兩顆
def _run(prog, modes=()):
    env, leds, shown = {}, [], [None]
    def ev(e):
        if isinstance(e, int):
            return e
        if isinstance(e, str):
            return env.get(e, 0)
        op, a, b = e
        if op == "-" and "subadd" in modes: op = "+"
        if op == "/" and "divmul" in modes: op = "*"
        if op == "*" and "muladd" in modes: op = "+"
        x, y = ev(a), ev(b)
        return {"+": x + y, "-": x - y, "*": x * y, "/": x // y}[op]
    def cond(c):
        op, a, b = c
        if op == "and" and "andor" in modes: op = "or"
        elif op == "or" and "orand" in modes: op = "and"
        if op == "and": return cond(a) and cond(b)
        if op == "or": return cond(a) or cond(b)
        x, y = ev(a), ev(b)
        if op == "<": return x <= y if "le" in modes else x < y
        if op == ">": return x > y
        return x == y
    def run(body):
        for st in body:
            k = st[0]
            if k == "set":
                env[st[1]] = env.get(st[1], 0) + ev(st[2]) if "setadd" in modes else ev(st[2])
            elif k == "chg":
                env[st[1]] = ev(st[2]) if "changeset" in modes else env.get(st[1], 0) + ev(st[2])
            elif k == "show":
                shown[0] = ev(st[1])
            elif k == "if":
                ok = cond(st[1])
                if "flip" in modes: ok = not ok
                if st[3] is None and "always" in modes: ok = True
                run(st[2] if ok else (st[3] or ()))
            elif k == "rep":
                for _ in range(1 if "once" in modes else st[1]):
                    run(st[2])
            elif k == "while":
                n = 0
                while cond(st[1]) and n < 50:
                    run(st[2]); n += 1
                    if "once" in modes: break
            elif k == "for":
                for i in range(st[1] if "forn" in modes else st[1] + 1):
                    env["index"] = i; run(st[2])
            elif k == "plot":
                if "dup" in modes or (st[1], st[2]) not in leds: leds.append((st[1], st[2]))
            elif k == "unplot":
                if "nounplot" not in modes: leds[:] = [p for p in leds if p != (st[1], st[2])]
            elif k == "toggle":
                if (st[1], st[2]) not in leds:
                    leds.append((st[1], st[2]))
                elif "toggleon" not in modes:      # toggleon：已經亮的也當成「點亮」，維持亮著
                    leds[:] = [p for p in leds if p != (st[1], st[2])]
    run(prog)
    return {"show": shown[0], "leds": len(leds)}

def _variant(prog_html, ask, want, wrong, chips=None):
    """wrong：[(錯誤想法代號, 會算出的數字)]。跟正確答案一樣的不算錯（這題分不出來），
    兩種錯誤想法算出同一個數字時只留第一種，提示才不會講錯。"""
    seen, keep = {want}, []
    for code, v in wrong:
        if v is None or v in seen:
            continue
        seen.add(v); keep.append((code, v))
    assert keep, f"這一題沒有任何錯誤想法分得出來：{ask}"
    assert 0 <= want <= 99 and all(0 <= v <= 99 for _, v in keep), "答案要是 0～99 的整數（孩子只能打兩位數）"
    return dict(prog=prog_html, ask=ask, want=want, wrong=keep, chips=chips)

def _sim_variant(prog, ask, metric, modes, chips=None):
    want = _run(prog)[metric]
    return _variant(mcp(_ts_prog(prog)), ask, want,
                    [(m, _run(prog, (m,))[metric]) for m in modes], chips)

def _chip(label, cls):
    return f'<span class="key {cls}">{label}</span>'

CHIP = {"A": _chip("A", "kA"), "B": _chip("B", "kB"), "S": _chip("🤸", "kS"),
        "P0": _chip("P0", "kP"), "P1": _chip("P1", "kP")}

ASK_SHOW = "最後螢幕上是多少？<b>先用想的</b>，不要按 🤔"
ASK_LEDS = "最後有<b>幾顆燈</b>亮著？<b>先用想的</b> 🤔"
GENERIC = "一塊一塊往下看，每做完一塊就想：「螢幕<b>現在</b>長怎樣？」"

# ---- 每一章的題目 ----
def _pat(rng, n):
    cells = rng.sample(range(25), n)
    return "\n".join("".join("#" if r * 5 + c in cells else "." for c in range(5)) for r in range(5)), set(cells)

def q_screen(rng):
    """第 1 章：顯示指示燈／暫停／清空 → 最後幾顆亮。"""
    out, shapes = [], [
        ["P", "pause", "Q"], ["P", "pause", "clear"], ["P", "pause", "clear", "pause", "Q"],
        ["P", "pause", "Q", "pause", "clear"], ["P", "pause", "Q"], ["P", "pause", "clear", "pause", "Q"]]
    for shape in shapes:
        while True:
            p, ps = _pat(rng, rng.randint(2, 6))
            q, qs = _pat(rng, rng.randint(2, 6))
            if len(ps) != len(qs) and not ps <= qs:
                break
        ts, screen, first, union, noclear, seen_first = [], set(), None, set(), set(), False
        for b in shape:
            if b == "pause":
                ts.append("basic.pause(500)")
            elif b == "clear":
                ts.append("basic.clearScreen()"); screen = set()
            else:
                cells = ps if b == "P" else qs
                ts.append(leds_ts(p if b == "P" else q)); screen = set(cells); noclear = set(cells)
                union |= cells
                if not seen_first: first, seen_first = len(cells), True
        out.append(_variant(mcp("\n".join(ts)), ASK_LEDS, len(screen),
                            [("noclear", len(noclear)), ("stack", len(union)), ("first", first)]))
    return out

DIAG_SCREEN = {
    "stack": "新的圖會<b>整個換掉</b>舊的圖，不會疊在一起喔。",
    "noclear": "「清空畫面」會把燈<b>全部關掉</b>喔。",
    "first": "後面的積木<b>也會做</b>！最後螢幕上是<b>最後那一張</b>。",
    "other": GENERIC + "做完再數一數亮的燈。",
}

def q_events(rng):
    """第 2 章：當啟動時／按 A／按 B／搖一搖各顯示一個數字，照操作順序 → 最後是多少。"""
    out = []
    for _ in range(6):
        s, a, b, c = rng.sample(range(1, 10), 4)
        while True:
            acts = [rng.choice("ABS") for _ in range(rng.randint(2, 3))]
            if acts[0] != acts[-1]:
                break
        val = {"A": a, "B": b, "S": c}
        ts = ("basic.showNumber(%d)\n" % s + ts_button("A", f"basic.showNumber({a})") + "\n"
              + ts_button("B", f"basic.showNumber({b})") + "\n"
              + ts_gesture("Shake", f"basic.showNumber({c})"))
        out.append(_variant(mcp(ts), "開機之後，照順序做這幾件事（🤸 是搖一搖）。" + ASK_SHOW,
                            val[acts[-1]], [("start", s), ("topdown", c), ("first", val[acts[0]])],
                            chips=[CHIP[x] for x in acts]))
    return out

DIAG_EVENTS = {
    "start": "「當啟動時」只在<b>開機</b>做一次。按按鈕、搖一搖，會去做<b>那頂帽子</b>裡的事。",
    "topdown": "帽子積木<b>不會自己跑</b>，要等你按、等你搖，才會做裡面的事。",
    "first": "每做一件事，螢幕就<b>換一次</b>。要看的是<b>最後</b>那一件。",
    "other": "一件一件來：做這件事時，是哪一頂帽子在動？它秀出哪個數字？",
}

def q_vars(rng):
    """第 3 章：設為／改變／如果…否則 → 最後是多少。"""
    out = []
    for i in range(6):
        a, b, c = rng.randint(1, 4), rng.randint(1, 3), rng.randint(2, 5)
        if i % 2 == 0:
            prog = [("set", "x", a), ("chg", "x", b), ("chg", "x", c), ("show", "x")]
            if i == 4:
                prog = [("set", "x", a), ("chg", "x", b), ("set", "x", 1), ("chg", "x", 1), ("show", "x")]
        else:
            t = a + b if i != 3 else a + b + 1
            p, q = rng.sample(range(1, 10), 2)
            prog = [("set", "x", a), ("chg", "x", b),
                    ("if", ("==", "x", t), [("show", p)], [("show", q)])]
        modes = ["setadd", "changeset", "flip"] if i % 2 == 0 else ["flip", "setadd", "changeset"]
        out.append(_sim_variant(prog, ASK_SHOW, "show", modes))
    return out

DIAG_VARS = {
    "setadd": "「設為」是把盒子裡的數字<b>整個換掉</b>，不是加上去喔。",
    "changeset": "「改變」是在原本的數字上<b>再加</b>，不是整個換掉喔。",
    "flip": "條件<b>成立</b>走「那麼」，<b>不成立</b>才走「否則」。先算出盒子裡是多少，再比一比。",
    "other": "一塊一塊往下看，每做完一塊就想：「盒子裡<b>現在</b>是多少？」",
}

def q_loops(rng):
    """第 4 章：重複 N 次、如果（沒有否則）、＝／＜ → 最後是多少。"""
    out = []
    for i in range(6):
        n, k = rng.randint(2, 4), rng.randint(1, 2)
        if i % 2 == 0:
            prog = [("set", "x", 0), ("rep", n, [("chg", "x", k)]), ("show", "x")]
        else:
            a = rng.randint(1, 6)
            b = a + rng.randint(1, 3) if i != 3 else a - 1
            op = "<" if i != 5 else "=="
            if op == "==": b = a
            prog = [("set", "x", a), ("if", (op, "x", b), [("chg", "x", 5)], None), ("show", "x")]
            if i == 3:
                prog = [("set", "x", a), ("if", ("<", "x", b), [("chg", "x", 5)], None), ("show", "x")]
        out.append(_sim_variant(prog, ASK_SHOW, "show", ["once", "flip", "always"]))
    return out

DIAG_LOOPS = {
    "once": "「重複 N 次」會把裡面的事做 <b>N 遍</b>，不是只做一次喔。",
    "flip": "先比一比：條件<b>成立</b>才做「如果」裡面的事。",
    "always": "條件<b>不成立</b>的時候，「如果」裡面的事會被<b>跳過</b>。",
    "other": "一塊一塊往下看，每做完一塊就想：「盒子裡<b>現在</b>是多少？」",
}

def q_sense(rng):
    """第 5 章：光線／溫度＋如果否則、play tone 跟帽子一起算聲數。"""
    out = []
    for i, (sensor, op, th, situ, val) in enumerate([
            ("input.lightLevel()", "<", 100, "用手把板子<b>整個蓋住</b>", 5),
            ("input.lightLevel()", "<", 100, "拿到<b>大太陽</b>底下", 250),
            ("input.temperature()", ">", 30, "放在<b>冷氣房</b>（大約 22 度）", 22),
            ("input.temperature()", ">", 30, "大熱天放在<b>外面</b>（大約 35 度）", 35)]):
        p, q = rng.sample(range(1, 10), 2)
        ts = ts_forever(ts_if(f"{sensor} {op} {th}", (f"basic.showNumber({p})",), (f"basic.showNumber({q})",)))
        ok = val < th if op == "<" else val > th
        out.append(_variant(mcp(ts), f"{situ}，螢幕上是多少？<b>先用想的</b> 🤔",
                            p if ok else q, [("flip", q if ok else p)]))
    for _ in range(2):
        s, k, n = rng.randint(1, 2), rng.randint(1, 3), rng.randint(2, 3)
        ts = "\n".join([tone_ts()] * s) + "\n" + ts_button("A", *([tone_ts("中音 E")] * k))
        out.append(_variant(mcp(ts), f"開機之後，按 A <b>{n} 下</b>。總共響了<b>幾聲</b>？<b>先用想的</b> 🤔",
                            s + k * n, [("nostart", k * n), ("once", s + k), ("blocks", s + k)]))
    return out

DIAG_SENSE = {
    "flip": "<b>光線</b>：越暗數字越<b>小</b>、越亮越<b>大</b>。<b>溫度</b>：就是現在幾度。先想它是多少，再比一比。",
    "nostart": "別忘了<b>開機</b>的時候，「當啟動時」裡的聲音也會響喔。",
    "once": "每按<b>一下</b> A，帽子裡的聲音就會<b>從頭再響一次</b>。",
    "other": "一個一個算：開機響幾聲？每按一下 A 又響幾聲？",
}

def _two(label_a, ts_a, label_b, ts_b):
    return (f'<div class="two"><div><p class="who">{label_a}</p>{mcp(ts_a)}</div>'
            f'<div><p class="who">{label_b}</p>{mcp(ts_b)}</div></div>')

def q_radio(rng):
    """第 6 章：兩台的群組、發送數字、收到數字 → 乙台最後是多少。"""
    out = []
    for i in range(6):
        g1 = rng.randint(1, 5)
        g2 = g1 if i % 2 == 0 else g1 + rng.randint(1, 3)
        n, k = rng.sample(range(1, 10), 2)
        ta = f"radio.setGroup({g1})\n" + ts_button("A", f"radio.sendNumber({n})")
        body = "basic.showNumber(receivedNumber)" if i < 4 else f"basic.showNumber({k})"
        tb = f"radio.setGroup({g2})\nbasic.showNumber(0)\n" + ts_radio_number(body)
        heard = g1 == g2
        shown = (n if i < 4 else k) if heard else 0
        wrong = [("nogroup", n if i < 4 else k), ("nohear", 0), ("recv", n)]
        out.append(_variant(_two("甲板子", ta, "乙板子", tb),
                            "按<b>甲板子</b>的 A。<b>乙板子</b>的螢幕上是多少？<b>先用想的</b> 🤔",
                            shown, wrong))
    return out

DIAG_RADIO = {
    "nogroup": "兩台的<b>群組號碼</b>要一樣才聽得到。號碼不一樣，乙就<b>聽不到</b>，還是開機的 0。",
    "nohear": "兩台的群組號碼<b>一樣</b>，乙<b>聽得到</b>喔！聽到之後會做耳朵帽子裡的事。",
    "recv": "看清楚耳朵帽子裡面：它秀的是 <code>receivedNumber</code>，還是一個固定的數字？",
    "other": "先看兩台的群組號碼一不一樣，再看乙的耳朵帽子裡做什麼。",
}

def q_plot(rng):
    """第 7 章：點亮／不點亮／切換 → 最後幾顆亮。"""
    out = []
    for i in range(6):
        cells = rng.sample([(x, y) for x in range(5) for y in range(5)], 3)
        a, b, c = cells
        prog = [("plot",) + a, ("plot",) + b]
        prog += [[("plot",) + a, ("unplot",) + b],
                 [("toggle",) + a, ("plot",) + c],
                 [("plot",) + c, ("unplot",) + a, ("unplot",) + c],
                 [("toggle",) + c, ("toggle",) + b],
                 [("unplot",) + a, ("toggle",) + a, ("plot",) + b],
                 [("plot",) + a, ("toggle",) + b, ("unplot",) + c]][i]
        out.append(_sim_variant(prog, ASK_LEDS, "leds", ["nounplot", "toggleon", "dup"]))
    return out

DIAG_PLOT = {
    "nounplot": "「不點亮」會把那顆燈<b>關掉</b>喔。",
    "toggleon": "「切換」是<b>亮的變暗、暗的變亮</b>。先看那顆燈<b>現在</b>亮不亮。",
    "dup": "同一顆燈點<b>兩次</b>，還是只有<b>一顆</b>亮。看看 x、y 是不是一樣。",
    "other": "一塊一塊往下看，記住每一顆燈<b>現在</b>亮不亮，最後再數一數。",
}

def q_math(rng):
    """第 8 章：＋－×／ → 螢幕上是多少。"""
    out = []
    for i in range(6):
        if i == 0:   a, b = rng.randint(6, 9), rng.randint(2, 4); e = ("-", a, b)
        elif i == 1: b, c = rng.randint(2, 3), rng.randint(2, 4); e = ("/", b * c, b)
        elif i == 2: a, b = rng.randint(3, 4), rng.randint(3, 4); e = ("*", a, b)
        elif i == 3: a, b, c = rng.randint(2, 4), rng.randint(2, 3), rng.randint(1, 2); e = ("-", ("+", a, b), c)
        elif i == 4: a, b = rng.randint(2, 3), rng.randint(2, 3); e = ("*", ("+", a, 1), b)
        else:        b = rng.randint(2, 3); e = ("/", ("+", b * 2, b * 2), b)
        prog = [("show", e)]
        out.append(_sim_variant(prog, "螢幕上是多少？<b>先用想的</b>，可以拿紙算 ✏️", "show",
                                ["subadd", "divmul", "muladd"]))
    return out

DIAG_MATH = {
    "subadd": "<b>－</b> 是<b>減掉</b>，不是加喔。",
    "divmul": "<b>／</b> 是<b>除以</b>（分成幾份），不是乘喔。",
    "muladd": "<b>×</b> 是<b>乘</b>（幾個幾），不是加喔。",
    "other": "有兩層的話，先算<b>裡面</b>那一塊，再算外面。",
}

def q_logic(rng):
    """第 9 章：計次、重複判斷、且／或 → 最後是多少。"""
    out = []
    for i in range(6):
        if i in (0, 3):
            n = rng.randint(2, 4)
            prog = [("set", "x", 0), ("for", n, [("chg", "x", 1)]), ("show", "x")]
        elif i in (1, 4):
            k = rng.randint(1, 2); n = k * rng.randint(2, 3)
            prog = [("set", "x", 0), ("while", ("<", "x", n), [("chg", "x", k)]), ("show", "x")]
        else:
            x = rng.randint(2, 8)
            p, q = rng.sample(range(1, 10), 2)
            if i == 2:   # 且：一邊成立一邊不成立 → 不成立
                c = ("and", (">", "x", x - 1), ("<", "x", x - 1))
            else:        # 或：一邊成立 → 成立
                c = ("or", (">", "x", x + 1), ("<", "x", x + 1))
            prog = [("set", "x", x), ("if", c, [("show", p)], [("show", q)])]
        out.append(_sim_variant(prog, ASK_SHOW, "show", ["forn", "once", "le", "andor", "orand"]))
    return out

DIAG_LOGIC = {
    "forn": "「計次 從 0 到 4」會跑 0、1、2、3、4，是 <b>5 次</b>喔——<b>0 也算一次</b>。",
    "once": "「重複 判斷」會<b>一直做</b>，做到條件<b>不成立</b>才停。",
    "le": "＜ 是<b>比較小</b>。<b>一樣大</b>的時候不算比較小，就停了。",
    "andor": "「且」要<b>兩邊都成立</b>才算成立。",
    "orand": "「或」只要<b>其中一邊成立</b>就算成立。",
    "other": "一塊一塊往下看，每做完一塊就想：「盒子裡<b>現在</b>是多少？」",
}

def q_touch(rng):
    """第 10 章：當引腳 P0 被按下數次數、按鈕／引腳被按下？的問句。"""
    out = []
    for _ in range(3):
        while True:
            acts = [rng.choice(["P0", "P1"]) for _ in range(rng.randint(3, 5))]
            if 0 < acts.count("P0") < len(acts):
                break
        ts = "let x = 0\n" + ts_pin("P0", "x += 1", "basic.showNumber(x)")
        out.append(_variant(mcp(ts), "照順序碰金色的孔（另一隻手按著 GND）。" + ASK_SHOW,
                            acts.count("P0"), [("anypin", len(acts)), ("once", 1)],
                            chips=[CHIP[x] for x in acts]))
    for i in range(3):
        p, q = rng.sample(range(1, 10), 2)
        cond = "input.buttonIsPressed(Button.A)" if i != 1 else "input.pinIsPressed(TouchPin.P0)"
        ts = ts_forever(ts_if(cond, (f"basic.showNumber({p})",), (f"basic.showNumber({q})",)))
        if i == 0:
            ask, want, wrong = "<b>按住 A 不放</b>，螢幕上是多少？", p, [("flip", q)]
        elif i == 1:
            ask, want, wrong = "碰一下 P0 就<b>放開</b>，等一下螢幕上是多少？", q, [("stay", p)]
        else:
            ask, want, wrong = "按一下 A 就<b>放開</b>，等一下螢幕上是多少？", q, [("stay", p)]
        out.append(_variant(mcp(ts), ask + "<b>先用想的</b> 🤔", want, wrong))
    return out

DIAG_TOUCH = {
    "anypin": "這頂帽子只聽 <b>P0</b>。碰 P1 的時候，它<b>不會</b>做事。",
    "once": "每碰<b>一下</b> P0，盒子就<b>再加 1</b>。",
    "flip": "「按鈕 A 被按下？」是在問<b>現在</b>：按著的時候答案是「是」，走上面。",
    "stay": "這是在<b>一直問「現在」</b>：放開之後答案變成「不是」，就會走「否則」。",
    "other": "先想：<b>現在</b>有沒有按著？有的話走上面，沒有走下面。",
}

def q_talk(rng):
    """第 11 章：play tone／rest 數聲音、發送文字／收到文字數字母。"""
    out = []
    for _ in range(3):
        while True:
            seq = [rng.choice("TR") for _ in range(rng.randint(4, 6))]
            if seq.count("R") >= 1 and seq.count("T") >= 2:
                break
        rest = "music.rest(music.beat(BeatFraction.Whole))"
        ts = "\n".join(tone_ts() if x == "T" else rest for x in seq)
        out.append(_variant(mcp(ts), "開機之後，總共響了<b>幾聲</b>？<b>先用想的</b> 🤔",
                            seq.count("T"), [("restcount", len(seq))]))
    words = ["HI", "CAT", "DOG", "SUN", "GO", "YES"]
    for i in range(3):
        w = words[rng.randrange(len(words))]
        g1 = rng.randint(1, 5); g2 = g1 if i != 1 else g1 + 1
        ta = f"radio.setGroup({g1})\n" + ts_button("A", f'radio.sendString("{w}")')
        tb = f"radio.setGroup({g2})\n" + ts_radio_string("basic.showString(receivedString)")
        heard = g1 == g2
        out.append(_variant(_two("甲板子", ta, "乙板子", tb),
                            "按<b>甲板子</b>的 A。<b>乙板子</b>會滑過<b>幾個英文字母</b>？（沒有就打 0）",
                            len(w) if heard else 0, [("nogroup", len(w)), ("nohear", 0)]))
    return out

DIAG_TALK = {
    "restcount": "rest 是<b>安靜一下</b>，不會出聲，所以<b>不算</b>一聲。",
    "nogroup": "兩台的<b>群組號碼</b>要一樣才聽得到喔。",
    "nohear": "兩台的群組號碼<b>一樣</b>，乙<b>聽得到</b>！聽到之後會把那句話滑過去。",
    "other": "一塊一塊看：哪幾塊會出聲？哪幾塊是安靜的？",
}

# ---- 章節表：每章從哪一塊開始（照 LEARN 的順序切）、題目、提示 ----
LEARN_CHAPTERS = [
    dict(first="basic.onStart",     em="🖼️", title="畫面", sub="畫圖、擦掉、停一下",           q=q_screen, diags=DIAG_SCREEN),
    dict(first="basic.showNumber",  em="🔢", title="數字、文字、按鈕", sub="秀數字、按按鈕、搖一搖", q=q_events, diags=DIAG_EVENTS),
    dict(first="math.random",       em="📦", title="抽籤和盒子", sub="抽籤、盒子、岔路口",       q=q_vars,   diags=DIAG_VARS),
    dict(first="loop.repeat",       em="🔁", title="重複和問句", sub="做幾遍、問一句、比大小",       q=q_loops,  diags=DIAG_LOOPS),
    dict(first="event.lightLevel",  em="🌡️", title="會感覺、會出聲", sub="多亮、幾度、叮一聲",   q=q_sense,  diags=DIAG_SENSE),
    dict(first="radio.setGroup",    em="📡", title="廣播", sub="對頻道、喊出去、聽到了",             q=q_radio,  diags=DIAG_RADIO),
    dict(first="led.plot",          em="💡", title="一顆一顆點燈", sub="點一顆、關一顆、切換",     q=q_plot,   diags=DIAG_PLOT),
    dict(first="math.add",          em="➕", title="算數", sub="加、減、乘、除",             q=q_math,   diags=DIAG_MATH),
    dict(first="logic.and",         em="🔀", title="且、或、迴圈", sub="而且、或是、一直做",     q=q_logic,  diags=DIAG_LOGIC),
    dict(first="event.onPin",       em="🖐", title="碰一碰、按住", sub="碰金色的孔、按住不放",     q=q_touch,  diags=DIAG_TOUCH),
    dict(first="music.rest",        em="📨", title="休息、閉嘴、傳話", sub="安靜、閉嘴、傳一句話", q=q_talk,   diags=DIAG_TALK),
]
STAGE_OF_CHAPTER = {1: ("🧱", "第一階"), 4: ("🎵", "第二階"), 7: ("🎮", "第三階")}

def _chapter_blocks():
    """[(章號, 章資料, [LEARN 的那幾筆])]"""
    starts = [next(i for i, row in enumerate(LEARN) if row[0] == ch["first"]) for ch in LEARN_CHAPTERS]
    assert starts == sorted(starts) and starts[0] == 0, "LEARN_CHAPTERS 的 first 要照 LEARN 的順序"
    ends = starts[1:] + [len(LEARN)]
    return [(n, ch, LEARN[a:b]) for n, (ch, a, b) in enumerate(zip(LEARN_CHAPTERS, starts, ends), 1)]

def _enc(obj):
    import base64
    return base64.b64encode(json.dumps(obj, separators=(",", ":")).encode()).decode()

def poolcheck(cid, n, intro, after_ok=""):
    """第 n 章的通關題（cid 是紀錄的 id：learnN 或暖身的 learnNw）。"""
    ch = LEARN_CHAPTERS[n - 1]
    seed = sum(map(ord, cid)) * 7919
    variants = ch["q"](random.Random(seed))
    for v in variants:
        bad = [c for c, _ in v["wrong"] if c not in ch["diags"]]
        assert not bad, f"第 {n} 章的錯誤想法 {bad} 沒有寫提示（DIAG_*）"
    vs = "".join(
        f'<div class="qv" data-v="{_enc({"w": v["want"], "d": v["wrong"]})}" hidden>'
        + v["prog"]
        + (f'<div class="seq">{"".join(v["chips"])}</div>' if v["chips"] else "")
        + f'<p>{v["ask"]}</p></div>'
        for v in variants)
    return _qcheck(cid, "pool", intro + vs, ch["diags"], after_ok)

def _learn_card(i, row):
    """一塊積木 = 一張步驟卡（專注模式、打勾進度都沿用 step()）。"""
    bid, oneline, play, todo, look_txt = row
    b = _block_by_id(bid)
    title, findname = LEARN_NAME[bid]
    body = render_dex_block(b) + f'<p>{oneline}</p>'
    if play and play[0] == "sound":
        body += sound_player(play[1], play[2])
    elif play:
        frames, loop = play[0], play[1]
        label = play[2] if len(play) > 2 else "▶️ 按一下看它動"
        repeat = play[3] if len(play) > 3 else 0
        body += player(frames, loop, label, repeat)
    else:
        hd, txt = LEARN_NOPLAY.get(bid, (
            "👀 這塊要配別的積木才看得到",
            "它自己不會在燈上畫東西，所以這裡沒有播放鍵——"
            "等一下到 MakeCode 拼起來就看得到了。"))
        body += note(hd, txt)
    if bid in LEARN_NOFIND:
        body += '<div class="find">' + dot(b["cat"]) + LEARN_NOFIND[bid] + '</div>'
    elif findname:
        body += find(b["cat"], findname, more=b.get("more", False))
    else:
        body += ('<div class="find">' + dot("var") +
                 '去 <b>變數</b> 抽屜（深紅色的）——'
                 '要先按<b>「建立一個變數…」</b>做一個盒子，這些積木才會出現</div>')
    body += f'<p><b>換你做：</b>{todo}</p>'
    if bid in LEARN_ANSWER:
        body += optional("🙈 偷看答案", LEARN_ANSWER[bid], "answer")
    body += look(look_txt)
    return step(i, title, body)

# 原本 48 塊全在 learn.html 一頁，太長（2026-10-17 使用者回報）。
# 現在 learn.html 是章節目錄，每章一頁 learnN.html，章末通關題、下一章開頭暖身（⭐⭐）。
STAGE_TEXT = {
    1: "最常用的一批：畫圖、數字、按鈕、盒子。",
    4: "第一階都認識了 🎉 這一批會在<b>第 6～10 課</b>遇到：數得完的迴圈、問句、感測值、聲音和廣播。",
    7: "最後一批 🏁 這些多半是<b>做遊戲</b>才用得到的：一顆一顆點燈、算數、且／或，還有兩台對講。",
}
LEARN_NOTES = (
    note("💡 旁邊開著 MakeCode 一起做",
         "網址 <code>makecode.microbit.org</code>，按<b>「新增專案」</b>。<br>"
         "一邊看這頁、一邊在那邊拖，學得最快。")
    + note("📖 這裡會用到兩個說法",
           "<b>「假的那台」</b>＝畫面左邊那台<b>假的 micro:bit</b>，"
           "不用真的板子也能先看效果（大人叫它模擬器）。<br>"
           "<b>「帽子」</b>＝上面<b>沒有缺口</b>的積木，只能放最上面，像戴一頂帽子。"))

LEARN_ADULT = adult(
    "通關題每次挑一個不一樣的程式，孩子要<b>先用想的</b>打出數字。打錯的數字會對到常見的錯誤想法，"
    "只給那一句提示、不公布答案，再換一題。錯兩次會停下來請他舉手："
    f"你看過之後，在框框裡打 <code>{TEACHER_WORD}</code> 就能繼續。<br>"
    "⭐⭐ 要等<b>下一章開頭</b>的暖身題答對才會亮——隔一段時間還記得，才是真的會了。<br>"
    "右下角的小圓點：🟢 順利、🟡 錯過、🔴 在等你過去、🟣 說有把握卻答錯。")

def build_learn():
    chapters = _chapter_blocks()
    total = len(chapters)
    for n, ch, rows in chapters:
        lid = f"learn{n}"
        warm = ""
        if n > 1:
            warm = ('<h2>🔥 暖身：還記得上一章嗎？</h2>'
                    + poolcheck(f"learn{n-1}w", n - 1,
                                '<p>這是<b>上一章</b>學過的積木。<b>不用拼</b>，看著它想就好。</p>',
                                after_ok=f"　第 {n-1} 章拿到 ⭐⭐"))
        prev = ("learn", "回目錄") if n == 1 else (f"learn{n-1}", f"第 {n-1} 章")
        nxt = (f"learn{n+1}", f"第 {n+1} 章：{chapters[n][1]['title']}") if n < total \
            else ("l0", "準備篇：送進板子")
        later = "⭐⭐ 下一章開頭還記得（暖身題）" if n < total else "⭐⭐ 準備篇開頭還記得（暖身題）"
        body = (
            '<div class="crumb"><a href="index.html">冒險地圖</a> / '
            f'<a href="learn.html">積木入門</a> / 第 {n} 章</div>'
            f'<span class="eyebrow">積木入門 · 第 {n} 章</span>' + done_badge()
            + f'<h1>{ch["em"]} {ch["title"]}</h1>'
            + warm
            + goal(ch["em"], f"這一章認識 <b>{len(rows)} 塊</b>積木，<b>一次一塊</b>。")
            + (LEARN_NOTES if n == 1 else "")
            + "".join(_learn_card(i, row) for i, row in enumerate(rows, 1))
            + '<h2>🎯 通關題</h2>'
            + poolcheck(lid, n, '<p>這一章的積木都認識了嗎？看看這段程式：</p>')
            + LEARN_ADULT
            + final_auto([("⭐ 通關題答對了", lid, False), (later, f"{lid}w", True)])
            + nav(prev, nxt)
        )
        open(os.path.join(REPO, f"{lid}.html"), "w").write(
            page(lid, body, f"積木入門 第 {n} 章：{ch['title']}", f' data-lesson="{lid}"'))

    # ---- 目錄：跟首頁、101 遊戲區同一套卡片（.lesson），每階一個小標 ----
    cards = []
    for n, ch, rows in chapters:
        if n in STAGE_OF_CHAPTER:
            if cards: cards.append('</div>')
            em, t = STAGE_OF_CHAPTER[n]
            cards.append(f'<h2>{em} {t}</h2><p>{STAGE_TEXT[n]}</p><div class="grid">')
        cards.append(f'<a class="lesson chcard" href="learn{n}.html" data-ev="learn{n}" data-ev2="learn{n}w">'
                     f'<span class="no">第 {n} 章 · {len(rows)} 塊</span><span class="em">{ch["em"]}</span>'
                     f'<h3>{ch["title"]}</h3><p>{ch["sub"]}</p>'
                     '<span class="stars"><i class="s1">⭐ 通關</i><i class="s2">⭐⭐ 還記得</i></span></a>')
    cards.append('</div>')
    body = (
        '<div class="crumb"><a href="index.html">冒險地圖</a> / 積木入門</div>'
        '<span class="eyebrow">一次認識一塊</span>'
        '<h1>🧱 積木入門</h1>'
        + goal("🧱", f"把最常用的 <b>{len(LEARN)} 塊</b>積木分成 <b>{total} 章</b>，一章一章認識。")
        + '<p>每一章最後有一題<b>通關題</b>，答對拿 <b>⭐ 通關</b>；'
        '<b>下一章開頭</b>還答得出來，再拿 <b>⭐⭐ 還記得</b>。</p>'
        + "".join(cards)
        + '<div class="goal win"><div class="big">🎉</div><div>'
        f'<h3>{len(LEARN)} 塊都認識了！</h3>'
        '<p>這些就是<b>接下來</b>幾課會一直用到的積木。<br>'
        '之後忘記哪一塊長怎樣，去 <a href="blocks.html">積木圖鑑</a> 查就好。<br>'
        '準備好就從<b>準備篇</b>開始闖關 🚀</p></div></div>'
        + '<div class="nav"><a class="btn ghost" href="index.html">← 回地圖</a>'
        '<span class="sp"></span>'
        '<a class="btn g" href="learn1.html">第 1 章：畫面 →</a></div>'
    )
    open(os.path.join(REPO, "learn.html"), "w").write(
        page("learn", body, "積木入門：一次認識一塊", ' data-lesson="learn"'))

# ================= 首頁 =================
def _led_cells(pattern):
    """5×5 圖樣 → 25 個 <i>（亮的加 .on）。首頁那塊大 micro:bit 用。"""
    rows = [r.ljust(5)[:5] for r in pattern.strip("\n").split("\n")]
    return "".join(f'<i{" class=\"on\"" if ch == "#" else ""}></i>' for r in rows for ch in r)

def hero_board():
    """首頁主視覺：一塊可以按的 micro:bit（2026-12-12）。
    按 A 出現笑臉、按 B 出現哭臉，跟第 3 課「按鈕魔法」做的事一模一樣，
    孩子在首頁就先摸到「按按鈕 → 燈會變」。圖樣用上面實測過的 ICON_HAPPY／ICON_SAD／HEART。
    A、B 是真的 <button>：鍵盤也按得到，報讀軟體也唸得出來。邏輯在 app.js 的 .mbhero 區塊。"""
    faces = {k: "".join("1" if ch == "#" else "0" for ch in v.replace("\n", ""))
             for k, v in (("idle", HEART), ("a", ICON_HAPPY), ("b", ICON_SAD))}
    data = esc(json.dumps(faces))
    pins = "".join(f'<span class="pin{" big" if big else ""}"><b>{t}</b></span>'
                   for t, big in (("0", 1), ("", 0), ("1", 1), ("", 0), ("2", 1), ("", 0), ("3V", 1), ("", 0), ("GND", 1)))
    return ('<div class="mbhero">'
            f'<div class="mbboard" data-faces="{data}">'
            '<span class="mblogo" aria-hidden="true"></span>'
            '<button class="mbbtn" type="button" data-k="a" aria-label="按 A 按鈕：出現笑臉">A</button>'
            f'<div class="mbleds" role="img" aria-label="micro:bit 的 25 顆燈">{_led_cells(HEART)}</div>'
            '<button class="mbbtn" type="button" data-k="b" aria-label="按 B 按鈕：出現哭臉">B</button>'
            f'<div class="mbpins" aria-hidden="true">{pins}</div>'
            '</div>'
            '<p class="mbhint" aria-live="polite">👆 按按看 <b>A</b> 和 <b>B</b>！</p>'
            '</div>')

def build_index():
    # 冒險地圖：一站一課，沿著彎彎的小路往下走。做完的站蓋 ⭐，第一個還沒做的是「下一站」（app.js）。
    # .lesson[data-lesson] 不能改，app.js 靠它找完成狀態。
    stops = []
    for i, L in enumerate(LESSONS):
        no = lesson_no(L)
        side = "l" if i % 2 == 0 else "r"
        mark = "準備" if L["id"] == "l0" else str(i)
        inner = (f'<span class="no">{no}</span><span class="em">{L["em"]}</span>'
                 f'<h3>{esc(L["short"])}</h3><p>{esc(L["sub"])}</p>')
        if L["status"] == "open":
            card = f'<a class="lesson" href="{L["id"]}.html" data-lesson="{L["id"]}">{inner}</a>'
        else:
            card = f'<div class="lesson soon">{inner}</div>'
        stops.append(f'<li class="stop {side}" data-stop="{L["id"]}"><span class="pinno" aria-hidden="true">{mark}</span>{card}</li>')
    trail = ('<ol class="trail" aria-label="13 站冒險路線">'
             '<li class="trail-end start" aria-hidden="true"><span>🚩 出發！</span></li>'
             + "".join(stops) +
             '<li class="trail-end goal-end" aria-hidden="true"><span>🏆 終點：你是小小創客了！</span></li></ol>')
    how = ''.join(f'<div class="howcard"><span class="hn">{n}</span><span class="em">{e}</span><b>{t}</b><span>{d}</span></div>'
                  for n, e, t, d in (
                      ("1", "🗄️", "找抽屜", "有<b>顏色小圓點</b>告訴你積木在哪個抽屜"),
                      ("2", "🧩", "拼起來", "照著圖拼，拼完<b>長這個樣子</b>就對了"),
                      ("3", "👀", "看螢幕", "看到<b>該亮的燈</b>，打勾、往下一步")))
    body = (
        '<section class="hero">'
        '<div class="hero-tx">'
        '<span class="eyebrow">給小小創客的第一堂程式課</span>'
        '<h1>micro:bit<br><span class="hl">積木冒險</span></h1>'
        '<p class="lead"><span class="nw">micro:bit 是一塊<b>真的小電腦</b>，</span><span class="nw">只有餅乾那麼大。</span>'
        '<span class="nw">它會<b>亮燈</b>、會<b>唱歌</b>，</span><span class="nw">還<b>感覺得到你在搖它</b>。</span>'
        '<span class="nw">你只要<b>拖積木</b>，</span><span class="nw">就能叫它做事！</span></p>'
        '<div class="cta-row"><a class="btn p big" id="ctaGo" href="l0.html">🚀 <span class="ctat">從準備篇出發</span></a>'
        '<a class="btn ghost big" href="learn.html">🧱 先認識積木</a></div>'
        '</div>'
        + hero_board() +
        '</section>'
        '<h2 class="sec"><span class="secno">①</span>怎麼玩？一次只做一小步</h2>'
        f'<div class="how">{how}</div>'
        '<h2 class="sec"><span class="secno">②</span>裝備區：認識積木 ＆ 做遊戲</h2>'
        '<div class="tools">'
        '<a class="bigcard learn" href="learn.html"><span class="em">🧱</span>'
        '<span class="tx"><b>積木入門</b>'
        f'<span>還不太認得積木？<b>一次認識一塊</b>，共 {len(LEARN)} 塊。'
        '看它動一次、自己拖一次 ✅</span></span>'
        '<span class="go">從這裡開始 →</span></a>'
        '<a class="bigcard" href="blocks.html"><span class="em">🔍</span>'
        '<span class="tx"><b>積木圖鑑</b>'
        f'<span>把 {len(BLOCKS)} 塊積木看熟，上課就不用一直找。'
        '翻完再玩「這塊在哪個抽屜？」🎯</span></span>'
        '<span class="go">開始 →</span></a>'
        '<a class="bigcard game" href="101.html"><span class="em">🎮</span>'
        '<span class="tx"><b>101 遊戲區</b>'
        f'<span>用積木做出 {len(GAMES)} 個<b>真的能玩</b>的小遊戲。'
        '前面幾個<b>不用變數也不用座標</b> 👍</span></span>'
        '<span class="go">開始 →</span></a>'
        '</div>'
        '<h2 class="sec"><span class="secno">③</span>冒險地圖：一站一站闖</h2>'
        '<p class="lead" style="margin-top:0">從<b>準備篇</b>出發，做完一站就蓋一顆 ⭐。</p>'
        + trail +
        '<footer>micro:bit 積木冒險 · 為小小創客打造 · 用 MakeCode 積木從零開始</footer>'
    )
    open(os.path.join(REPO, "index.html"), "w").write(add_ivs(
        head("micro:bit 積木冒險 · 給小朋友的第一堂程式課") + '<body class="home">' + topbar() +
        '<div class="wrap">' + body + '</div>\n<script src="' + _asset("app.js") + '"></script></body></html>\n'))

# ================= 準備篇 =================
def build_l0():
    body = (
        top("l0", "準備篇", "🔌 把程式送進 micro:bit") +
        '<h2>🔥 暖身：還記得積木入門的最後一章嗎？</h2>'
        + poolcheck("learn11w", 11, '<p>這是積木入門<b>第 11 章</b>學過的積木。<b>不用拼</b>，看著它想就好。</p>',
                    after_ok="　積木入門第 11 章拿到 ⭐⭐") +
        goal("❤️", "讓<b>真的</b> micro:bit 亮出一顆愛心。") +

        step(1, "打開 MakeCode 網站",
             '<p>打開瀏覽器，網址打 <code>makecode.microbit.org</code>。</p>'
             + look("看到一個有很多彩色積木的網站。")) +

        step(2, "開一個新專案",
             '<p>按左上角的 <b>「新增專案」</b>。</p>'
             '<p>會跳出一個小視窗問名字，隨便打（例如 <code>hello</code>）。</p>'
             '<p>再按 <b>「創建」</b>。</p>'
             + look('中間出現兩塊積木：<b>「當啟動時」</b>和<b>「重複無限次」</b>。<br>'
                    '右邊有一台 micro:bit 的圖 🖥️ 那是<b>電腦裡的假 micro:bit</b>，'
                    '後面都叫它<b>「假的那台」</b>。')
             + adult("「假的那台」就是模擬器。手邊沒有實體板子也能上完整套教材，"
                     "只有第 12 課（香蕉鋼琴）需要真板子和鱷魚夾。")) +

        step(3, "找出「顯示圖示」這塊積木",
             find("basic", "顯示圖示")
             + '<p>先<b>不要</b>拖，找到它就好。</p>'
             + look("在藍色的<b>基本</b>抽屜裡看到它了嗎？看到就打勾 ✅")) +

        step(4, "把它拖進「當啟動時」裡面",
             '<p>用滑鼠<b>拖</b>到「當啟動時」的<b>凹槽裡面</b>。</p>'
             '<p>會「喀」一聲卡住。</p>'
             + mcp("basic.showIcon(IconNames.Heart)")
             + look("積木卡進去了，跟上面那張圖一樣。")
             + adult("拖放對小手不容易。訣竅：<b>不要放太準</b>——只要拖到凹槽<b>附近</b>，"
                     "出現一條灰色的影子線就可以放手，它會自己吸過去。<br>"
                     "拼錯了想丟掉：把積木拖到右下角的<b>垃圾桶</b>，或按鍵盤 Delete。")) +

        step(5, "點圖案，選一顆愛心",
             '<p>積木上那個圖案是<b>選單</b>。點它一下。</p>'
             '<p>會跳出好多小圖，選<b>愛心</b>。</p>'
             + look("假的那台亮出一顆愛心 ❤️")
             + leds(HEART, "假的那台會長這樣")) +

        step(6, "把真的 micro:bit 接上電腦",
             '<p>拿 USB 線，一頭插 micro:bit，一頭插電腦。</p>'
             + look("電腦上會多出一個隨身碟，名字叫 <code>MICROBIT</code>。")) +

        step(7, "按「下載」，程式就飛過去了",
             '<p>按畫面<b>左下角</b>那顆大大的 <b>「下載」</b>。</p>'
             + note("會發生兩種情況之一",
                    "🅰️ 跳出視窗問你要連哪一台 → 選 <b>micro:bit</b>，按<b>連線</b>。<br>"
                    "🅱️ 直接下載一個檔案 → 把那個檔案<b>拖進</b> <code>MICROBIT</code> 那個隨身碟。")
             + look("板子<b>背面</b>有一顆黃燈會一直閃。<b>閃完</b>，正面就亮出愛心了 🎉")
             + adult("情況 🅰️ 只有 Chrome／Edge 才有（WebUSB），第一次要手動配對一次，"
                     "之後就記住了。Safari 只會走 🅱️。<br>"
                     "黃燈閃完前不要拔線。")) +

        tryit("把愛心換成<b>笑臉</b>，再按一次「下載」。",
              "拔掉 USB 線，接<b>電池盒</b>——沒接電腦它也會亮！") +

        note("💡 記住這一招",
             "以後<b>每一課</b>做完，都是按<b>「下載」</b>把程式送進板子。<br>"
             "如果懶得接線，只看<b>假的那台</b>也可以玩。") +

        final("l0", [
            "我會開新專案（新增專案 → 創建）",
            "我會把積木拖進「當啟動時」裡面",
            "我會按「下載」把程式送進真的 micro:bit",
        ]) + nav_for("l0")
    )
    write("l0", body, "準備篇：把程式送進 micro:bit")

# ================= 第 1 課 =================
def build_l1():
    body = (
        top("l1", "第 1 課", "🔤 認識 micro:bit ＆ 我的第一支程式") +
        goal("🔤", "讓 micro:bit 顯示<b>圖案</b>、<b>你的名字</b>，還有<b>數字</b>。") +

        '<h2>micro:bit 身上有什麼？</h2>'
        '<div class="note">'
        '💡 正面有 <b>25 顆紅色小燈</b>，排成 5 排、每排 5 顆。<br>'
        '🅰️🅱️ 兩顆按鈕，一顆叫 <b>A</b>、一顆叫 <b>B</b>。<br>'
        '🤸 它<b>感覺得到</b>你在搖它、天黑了、變熱了。<br>'
        '🔊 它還會<b>唱歌</b>。</div>'
        + leds(HEART, "25 顆燈排出愛心") +

        step(1, "先讓它亮一顆愛心",
             find("basic", "顯示圖示")
             + '<p>拖進「當啟動時」裡面，圖案選<b>愛心</b>。</p>'
             + mcp("basic.showIcon(IconNames.Heart)")
             + look("假的那台亮出愛心 ❤️")) +

        step(2, "換一個圖案玩玩",
             '<p>點積木上的<b>圖案</b>，選一個<b>笑臉</b>。</p>'
             + mcp("basic.showIcon(IconNames.Happy)")
             + look("愛心變成笑臉 😀")
             + leds(ICON_HAPPY, "笑臉")) +

        step(3, "拖一塊「顯示文字」下來",
             find("basic", "顯示文字", "（積木上本來寫 <code>Hello!</code>）")
             + '<p>拖到<b>「顯示圖示」的下面</b>，貼著它放。</p>'
             + mcp('basic.showIcon(IconNames.Happy)\nbasic.showString("Hello!")')
             + look("先笑臉，再跑出 <code>Hello!</code> ➡️")) +

        step(4, "把它改成你的名字",
             '<p>點 <code>Hello!</code> 那一格，打上你的名字。</p>'
             + note("🔤 要用<b>英文字母</b>", "例如 <code>LILY</code>。中文字它顯示不出來。")
             + mcp('basic.showIcon(IconNames.Happy)\nbasic.showString("LILY")')
             + look("笑臉之後，名字一個字母一個字母<b>滑過去</b> ➡️")) +

        step(5, "最後加一個數字",
             find("basic", "顯示數字")
             + '<p>放在最下面，把 <code>0</code> 改成你的<b>年紀</b>。</p>'
             + mcp('basic.showIcon(IconNames.Happy)\nbasic.showString("LILY")\nbasic.showNumber(7)')
             + look("笑臉 → 名字 → 數字，一個接一個出現。")
             + adult("這一課的觀念是<b>順序</b>：積木由上往下，一個做完才做下一個。<br>"
                     "「換你玩」的第一題就是在驗收這件事——換順序，出來的東西就換順序。"
                     "讓他先<b>猜</b>會變怎樣，再動手驗證。")) +

        tryit("把三塊積木的<b>順序換一換</b>，先<b>猜猜看</b>會變怎樣，再試。",
              "按<b>「下載」</b>，讓真的 micro:bit 也跟大家打招呼 👋") +

        final("l1", [
            "我知道 micro:bit 有 25 顆燈和 A、B 兩顆按鈕",
            "我會用「顯示圖示」換不同的圖案",
            "我讓它顯示了我的名字和數字",
        ]) + nav_for("l1")
    )
    write("l1", body, "第 1 課：認識 micro:bit")

# ================= 第 2 課 =================
def build_l2():
    body = (
        top("l2", "第 2 課", "🎨 LED 畫畫板") +
        goal("🎨", "把 25 顆燈當<b>畫布</b>，畫出自己的圖，再讓它<b>動起來</b>。") +

        '<p>25 顆燈就是你的畫紙。</p>'
        '<p>每一顆可以<b>亮</b>，也可以<b>不亮</b>。</p>'
        + leds(SMILE, "笑臉") + leds(DUCK, "小鴨") + leds(ARROW, "箭頭") +

        step(1, "拖出畫畫板",
             find("basic", "顯示指示燈", "（積木上有 5×5 的小格子）")
             + note("⚠️ 它在「基本」抽屜（藍色）",
                    "<b>不在</b> LED 抽屜裡，去 LED 抽屜找會找不到。")
             + '<p>把它拖進 <b>「當啟動時」</b> 裡面。</p>'
             + mcp(leds_ts(EMPTY))
             + look("假的那台整個黑黑的。還沒點格子，所以是對的 👍")) +

        step(2, "點格子，畫一個笑臉",
             '<p><b>點</b>一格 → 亮。<b>再點</b>一次 → 暗。</p>'
             '<p>照著下面這張，把該亮的點亮：</p>'
             + leds(SMILE, "照這樣點")
             + look("假的那台出現笑臉 😊")) +

        step(3, "找到藍色的「重複無限次」",
             '<p>它<b>一開始就在畫面上</b>了，不用去抽屜找。</p>'
             + mcp(ts_forever())
             + tip("🔁 它會做什麼", "把積木放進去，它就會<b>一直做、不停下來</b>。")
             + look("找到那塊藍色的了嗎？找到就打勾 ✅")
             + adult("這一步不動手，只是先認位置。下一步要往裡面放東西，"
                     "先確認孩子指得出那塊藍色積木，再往下走。<br>"
                     "它是<b>基本</b>抽屜的積木（藍色），不是迴圈抽屜的綠色積木——"
                     "這點常被講錯，孩子會照顏色去找。")) +

        step(4, "放第一張圖進去：笑臉",
             '<p>再拖<b>一塊</b>「顯示指示燈」，放進 <b>「重複無限次」</b> 裡面。</p>'
             '<p>點格子，畫<b>笑臉</b>。</p>'
             + mcp(ts_forever(leds_ts(SMILE)))
             + look("笑臉一直亮著，沒有變化。對的 👍")) +

        step(5, "放第二張圖：哭臉",
             '<p>再拖<b>一塊</b>「顯示指示燈」，放在<b>笑臉的下面</b>。</p>'
             '<p>這次畫<b>哭臉</b>。</p>'
             + mcp(ts_forever(leds_ts(SMILE), leds_ts(SAD)))
             + look("兩張圖換<b>超快</b>，糊成一團 😵 下一步修好它 👇")) +

        step(6, "在笑臉後面加一塊「暫停」",
             find("basic", "暫停 100 毫秒")
             + '<p>放在<b>笑臉的下面</b>，把 <code>100</code> 改成 <code>500</code>。</p>'
             + mcp(ts_forever(leds_ts(SMILE), "basic.pause(500)", leds_ts(SAD)))
             + tip("⏱️ 500 是多久", "<b>500 就是半秒</b>，眨一下眼睛那麼久。")
             + look("笑臉會<b>停一下</b>了，哭臉還是一閃就過。")) +

        step(7, "在哭臉後面也加一塊",
             '<p>再拖一塊「暫停」，放在<b>哭臉的下面</b>，也改成 <code>500</code>。</p>'
             + mcp(ts_forever(leds_ts(SMILE), "basic.pause(500)", leds_ts(SAD), "basic.pause(500)"))
             + look("笑臉、哭臉、笑臉、哭臉⋯⋯換表情了 🎞️")
             + adult("積木上寫的是「毫秒」，1000 毫秒 = 1 秒。"
                     "孩子只要記住「500 是半秒」就夠了，不用背單位換算。<br>"
                     "動畫 = 圖片 + 停一下 + 換下一張。這是這一課真正的重點，"
                     "可以問他：「把停一下拿掉會怎樣？」讓他自己拔掉試試。")) +

        tryit("把 <code>500</code> 改成 <code>150</code>，看它變多快。",
              "畫一個<b>你自己想的圖案</b>（星星、貓咪都可以）。") +

        final("l2", [
            "我知道畫面是 5 排 × 5 個，每顆燈可以亮或不亮",
            "我會用「顯示指示燈」點格子畫圖",
            "我用「暫停」讓兩張圖輪流換，做出動畫",
        ]) + nav_for("l2")
    )
    write("l2", body, "第 2 課：LED 畫畫板")

# ================= 第 3 課 =================
def build_l3():
    body = (
        top("l3", "第 3 課", "🅰️ 按鈕魔法") +
        goal("🪄", "按 <b>A</b> 出現笑臉，按 <b>B</b> 出現哭臉。") +

        '<p>前面兩課的程式，一開機就自己跑。</p>'
        '<p>這一課不一樣：micro:bit 會<b>乖乖等你</b>，你<b>按下去</b>它才動。</p>'

        + step(1, "拿一頂「帽子」出來",
               find("event", "當按鈕 A 被按下")
               + '<p>拖到畫面<b>空白的地方</b>放著就好，<b>不用</b>放進「當啟動時」。</p>'
               + mcp(ts_button("A"))
               + tip("🎩 為什麼叫帽子",
                     "它的上面<b>沒有缺口</b>，只能放在最上面，像一頂帽子。<b>帽子裡面夾什麼，就做什麼。</b>")
               + look("畫面上多了一塊紫紅色的積木，裡面空空的。")) +

        step(2, "帽子底下放一個笑臉",
             find("basic", "顯示圖示")
             + '<p>拖進帽子裡面，圖案選<b>笑臉</b>。</p>'
             + mcp(ts_button("A", "basic.showIcon(IconNames.Happy)"))
             + look("在假的那台上，用滑鼠<b>點 A 按鈕</b> → 笑臉跳出來 😀")
             + leds(ICON_HAPPY, "按 A")) +

        step(3, "再拖一頂帽子，改成 B",
             '<p>再拖一塊 <b>「當按鈕 A 被按下」</b> 出來。</p>'
             '<p>點積木上的 <b>A</b>，選單裡改成 <b>B</b>。</p>'
             + mcp(ts_button("B"))
             + look("現在有<b>兩頂</b>帽子：一頂 A、一頂 B。")) +

        step(4, "B 的帽子裡放哭臉",
             '<p>拖一塊「顯示圖示」進去，圖案選<b>哭臉</b>。</p>'
             + mcp(ts_button("B", "basic.showIcon(IconNames.Sad)"))
             + look("點 A → 笑臉；點 B → 哭臉。")
             + leds(ICON_SAD, "按 B")
             + adult("兩頂帽子不會打架——micro:bit 同時記住兩個規則，按哪顆就做哪件事。<br>"
                     "這是「事件」的核心：程式不是從頭跑到尾，而是<b>等你觸發</b>。")) +

        step(5, "再拉一頂，改成 A+B",
             '<p>再拖一頂帽子，點按鈕的選單，選 <b>A+B</b>。</p>'
             + mcp(ts_button("AB"))
             + look("第三頂帽子出現了。")) +

        step(6, "裡面放愛心",
             '<p>放一塊「顯示圖示」，選<b>愛心</b>。</p>'
             + mcp(ts_button("AB", "basic.showIcon(IconNames.Heart)"))
             + look("<b>兩顆一起按</b> → 愛心 ❤️")
             + leds(HEART, "A＋B 一起按")) +

        tryit("讓按 <b>A</b> 顯示你的<b>名字</b>（用「顯示文字」）。",
              "按<b>「下載」</b>，用<b>真的</b>手指按板子上的 A 和 B 試試看 👆") +

        final("l3", [
            "我知道「帽子積木」就是「當…的時候，就做…」",
            "我做了 A 和 B 兩頂帽子，做不同的事",
            "我試過 A＋B 一起按",
        ]) + nav_for("l3")
    )
    write("l3", body, "第 3 課：按鈕魔法")

# ================= 第 4 課 =================
def build_l4():
    body = (
        top("l4", "第 4 課", "🔢 神奇計數器") +
        goal("🔢", "每按一下 A 就<b>加 1</b>，數字顯示在螢幕上。") +

        '<p>要記住「按了幾下」，需要一個<b>小盒子</b> 📦。</p>'
        '<p>盒子裡裝一個數字。</p>'
        '<p>可以<b>看</b>裡面是多少，也可以<b>換掉</b>它。</p>'
        + adult("程式裡這種盒子叫「變數」。孩子這一課只要抓住「盒子裝一個數字」的畫面就夠了，"
                "「變數」這個詞不用背，之後自然會接上。")

        + step(1, "打開變數抽屜",
               f'<div class="find">{dot("var")}去 <b>變數</b> 抽屜（深紅色的）</div>'
               + note("🔍 它在<b>很下面</b>",
                      "抽屜由上往下數：基本、輸入、音效、LED、廣播、迴圈、邏輯、"
                      "<b>變數</b>、數學。<br>"
                      "上面的<b>音效</b>也是紅色的，別點錯——變數在<b>倒數第二個</b>。")
               + '<p>最上面有一顆按鈕：<b>「建立一個變數…」</b>。</p>'
               + look("看到那顆按鈕了嗎？看到就打勾 ✅")) +

        step(2, "做一個盒子，名字叫 count",
             '<p>按下 <b>「建立一個變數…」</b>。</p>'
             '<p>打上 <code>count</code>，按<b>確定</b>。</p>'
             + look("抽屜裡多出<b>三塊</b>新積木，上面都有 <code>count</code>。")
             + adult("<code>count</code> 是英文「數數」。用英文是因為 MakeCode 的變數名不吃中文，"
                     "打不出來時可以改用 <code>n</code> 之類的短名字，不影響學習。")) +

        step(3, "開機先把盒子歸零",
             find("var", "變數 count 設為 0")
             + '<p>拖進 <b>「當啟動時」</b> 裡面。</p>'
             '<p>數字<b>不用改</b>，就留 <code>0</code>。</p>'
             + mcp("let count = 0")
             + tip("📦 「設為 0」是什麼", "把盒子裡的東西<b>整個換成</b> 0。")
             + look("畫面<b>沒有變化</b>。這一步是在做準備，是正常的 👍")) +

        step(4, "拉一頂 A 的帽子",
             '<p>去 <b>輸入</b> 抽屜，拿 <b>「當按鈕 A 被按下」</b>（第 3 課學過）。</p>'
             '<p>放在空白的地方。</p>'
             + mcp(ts_button("A"))
             + look("畫面上多了一頂空空的帽子。")) +

        step(5, "帽子裡放「加一個」",
             find("var", "變數 count 改變 1")
             + '<p>拖進帽子裡。</p>'
             + mcp(ts_button("A", "count += 1"))
             + look("點 A <b>還是沒反應</b>。因為還沒叫它秀出來，下一步 👇")) +

        step(6, "放一塊「顯示數字」",
             find("basic", "顯示數字")
             + '<p>放在「改變 1」的<b>下面</b>。</p>'
             + mcp(ts_button("A", "count += 1", "basic.showNumber(0)"))
             + look("點 A → 一直出現 <b>0</b>。快好了，再一步 👇")) +

        step(7, "把圓圓的 count 拖進白框框",
             '<p>回 <b>變數</b> 抽屜，最下面有一塊<b>圓圓的</b> <b class="bname">count</b>。</p>'
             '<p>把它<b>拖進</b>「顯示數字」的白色框框裡。</p>'
             + mcp(ts_button("A", "count += 1", "basic.showNumber(count)"))
             + look("點 A → <b>1</b>，再點 → <b>2</b>，再點 → <b>3</b>⋯⋯它記住了！")
             + ""
             + adult("圓形積木要「塞進」白框框，這個拖放動作對小手是難的。"
                     "如果對不準，可以先把「顯示數字」拉到空白處放大空間，塞好再拖回帽子裡。")) +

        step(8, "再拉一頂 B 的帽子",
             '<p>做法跟第 4 步一樣，但把 <b>A</b> 改成 <b>B</b>。</p>'
             + mcp(ts_button("B"))
             + look("畫面上有<b>兩頂</b>帽子了。")) +

        step(9, "B 的帽子裡放「設為 0」",
             '<p>再拖一塊 <b>「變數 count 設為 0」</b> 進去。</p>'
             + mcp(ts_button("B", "count = 0"))
             + look("點 A 幾下讓數字變大，再點 B——螢幕<b>沒反應</b>。再一步就好 👇")) +

        step(10, "最後放一塊「顯示數字 count」",
             '<p>跟第 6、7 步一樣：放「顯示數字」，再把圓圓的 <code>count</code> 塞進去。</p>'
             + mcp(ts_button("B", "count = 0", "basic.showNumber(count)"))
             + note("✨ 這一課最重要的一件事",
                    "「<b>改變 1</b>」＝ 在原本的數字上<b>再加 1</b>（3 變 4）。<br>"
                    "「<b>設為 0</b>」＝ <b>整個換成</b> 0。")
             + look("數字亂跳之後，點 B → 回到 <b>0</b> 🎉")
             + adult("「改變」vs「設為」是這課唯一的觀念，其他都是操作。<br>"
                     "驗收方式：問他「如果我想一次加 5，要改哪裡？」"
                     "答得出來改「改變」後面那個數字，就是懂了。")) +

        redo('<p>把剛剛拼的積木<b>全部拖到垃圾桶</b> 🗑️，只留「當啟動時」。</p>'
             '<p>上面的步驟<b>不要看</b>，自己再拼一次計數器：A 加 1，B 回到 0。</p>'
             + look("點 A 會出現 1、2、3，點 B 會回到 0，就成功了。"),
             mcp(COUNTER_TS)) +

        '<h2>🔢 通關數字</h2>'
        + numcheck("l4", "counter", mcp(COUNTER_TS),
                   '<p>上面是你剛剛做的計數器。按按鈕的順序是：</p>',
                   COUNTER_DIAGS, after_ok="　拿板子照順序按一次，看看是不是真的這樣 👀")
        + adult("自己重做是在看他是不是<b>真的記得</b>，不是照著步驟搬；看提示要打 <code>answer</code>，"
                "有打開過會記下來。<br>"
                "通關數字每次都不一樣，答案不在頁面上。打錯的數字會對到常見的錯誤想法，"
                "只給那一句提示、不公布答案，再換一題。"
                "錯兩次會停下來請他舉手：你看過之後，在框框裡打 <code>" + TEACHER_WORD + "</code> 就能繼續。<br>"
                "右下角的小圓點：🟢 順利、🟡 錯過或看過提示、🔴 在等你過去、"
                "🟣 說有把握卻答錯（就是「說懂但不會」）。") +

        tryit("把「改變 <code>1</code>」改成「改變 <code>2</code>」，看每按一下跳多少。",
              "做一個<b>比分板</b>：A 加 1 分，B 改成「改變 <code>-1</code>」變成減 1 分。") +

        final_auto([
            ("⭐ 通關數字答對了", "l4", False),
            ("⭐⭐ 下一課開頭還記得（第 5 課的暖身題）", "l4w", True),
        ]) + nav_for("l4")
    )
    write("l4", body, "第 4 課：神奇計數器")

# ================= 第 5 課 =================
def build_l5():
    body = (
        top("l5", "第 5 課", "🔁 重複的力量") +
        '<h2>🔥 暖身：還記得上一課嗎？</h2>'
        + numcheck("l4w", "counter", mcp(COUNTER_TS),
                   '<p>這是第 4 課的計數器。<b>不用拼</b>，看著它想就好。按按鈕的順序是：</p>',
                   COUNTER_DIAGS, after_ok="　第 4 課拿到 ⭐⭐")
        + adult("隔一次上課再考同一個觀念，才看得出他是真的記得，還是上次剛看過所以答得出來。"
                "答對會點亮第 4 課的 ⭐⭐；答錯的話，下課前帶他回第 4 課的最後一步看一下。") +
        goal("⭐", "讓星星<b>閃 4 次</b>，再讓 micro:bit <b>自己數數</b>。") +

        '<p>想讓星星閃 4 次，要拼 4 遍一樣的積木嗎？太累了 🥱</p>'
        '<p>只要拼<b>一次</b>，再跟 micro:bit 說「<b>做 4 遍</b>」就好。</p>'

        + step(1, "拿出「重複 4 次」",
               find("loop", "重複 4 次 執行")
               + '<p>拖進 <b>「當啟動時」</b> 裡面。</p>'
               + mcp(ts_repeat(4))
               + look("裡面空空的，還沒事情發生。")) +

        step(2, "第一塊：放星星",
             find("basic", "顯示指示燈", "（在格子上<b>自己畫</b>星星）")
             + note("⭐ 為什麼不用「顯示圖示」",
                    "「顯示圖示」的選單裡<b>沒有星星</b>，所以要自己點格子畫。")
             + '<p>拖進 <b>「重複 4 次」</b> 裡面，照下面這樣點格子：</p>'
             + leds(STAR, "照這樣點 ✨")
             + mcp(ts_repeat(4, leds_ts(STAR)))
             + look("星星亮著，<b>不會閃</b>。對的，還沒做完 👍")) +

        step(3, "第二塊：停一下",
             find("basic", "暫停 100 毫秒", "（把 <code>100</code> 改成 <code>300</code>）")
             + '<p>放在<b>星星的下面</b>。</p>'
             + mc(ts_repeat(4, leds_ts(STAR), "basic.pause(300)"))
             + look("看起來還是一樣。再兩塊就成功 👇")) +

        step(4, "第三塊：把燈關掉",
             find("basic", "清空畫面", "（燈<b>全部關掉</b>）")
             + '<p>放在「暫停」的<b>下面</b>。</p>'
             + mc(ts_repeat(4, leds_ts(STAR), "basic.pause(300)", "basic.clearScreen()"))
             + look("星星開始<b>閃</b>了，但閃得很怪。最後一塊 👇")
             + leds(EMPTY, "暗 🌑")) +

        step(5, "第四塊：暗的時候也停一下",
             '<p>再拖一塊 <b>「暫停」</b>，放在最下面，也改成 <code>300</code>。</p>'
             + mcp(ts_repeat(4, leds_ts(STAR), "basic.pause(300)", "basic.clearScreen()", "basic.pause(300)"))
             + look("星星<b>亮、暗、亮、暗</b>⋯⋯閃完 <b>4 遍</b>就停下來 ✋")
             + adult("這四塊是一個完整的節奏：亮 → 等 → 暗 → 等。<br>"
                     "如果他覺得「為什麼要停兩次」，讓他把最後一塊拔掉再看一次，"
                     "自己發現「暗的時間太短，看起來就沒閃」。")) +

        step(6, "跟「重複無限次」比一比",
             '<p>這一步<b>不用動手</b>，看懂就好 😊</p>'
             + '<p>「重複 4 次」：做完 4 遍就<b>停</b> ✋</p>'
             + mc(ts_repeat(4))
             + '<p>「重複無限次」：<b>一直做</b>，不會停 ♾️</p>'
             + mc(ts_forever())
             + look("看得懂就打勾 ✅")
             + adult("什麼時候用哪一個：閃 3 下、跳 5 下這種<b>算得出次數</b>的，用「重複 N 次」；"
                     "心跳燈、時鐘這種<b>一直不停</b>的，用「重複無限次」。<br>"
                     "可以問他：「聖誕燈要用哪一個？」")) +

        step(7, "換個玩法：讓它自己數數",
             '<p>把第 4 課那個盒子 <code>count</code> 拿出來用。</p>'
             '<p>（盒子不見了就去 <b>變數</b> 抽屜再做一個。）</p>'
             + mcp("let count = 0\n" + ts_repeat(5, "count += 1", "basic.showNumber(count)", "basic.pause(300)"))
             + look("螢幕自己跑出 <b>1、2、3、4、5</b>——你完全沒按按鈕 ✨")
             + adult("這一步是把第 4 課（盒子）和這一課（重複）接起來，"
                     "是後面第 9、11 課的地基。如果他做得很吃力，可以只做到第 6 步，"
                     "這一步下次上課再補。")) +

        tryit("把星星改成<b>閃 10 次</b>。",
              "把「暫停」改成 <code>100</code>，看它閃得多快。") +

        final("l5", [
            "我知道「重複」可以少拼很多積木",
            "我會用「重複 N 次 執行」做閃爍",
            "我分得出「重複 N 次（會停）」和「重複無限次（不停）」",
        ]) + nav_for("l5")
    )
    write("l5", body, "第 5 課：重複的力量")

# ================= 第 6 課 =================
def build_l6():
    body = (
        top("l6", "第 6 課", "🎲 搖一搖骰子") +
        goal("🎲", "<b>搖一搖</b> micro:bit，它就跳出 <b>1～6</b> 的點數。") +

        '<p>骰子好玩，是因為<b>每次都不一定</b>。</p>'
        '<p>電腦也會這一招，叫做<b>抽籤</b> 🎰——你跟它要一個 1 到 6，它每次<b>隨便</b>給你一個。</p>'

        + step(1, "拿出抽籤積木",
               find("math", "隨機取數 0 到 10")
               + '<p>先拖到<b>空白的地方</b>放著。把 <code>0</code> 改成 <code>1</code>，'
                 '<code>10</code> 改成 <code>6</code>。</p>'
               + mc("randint(1, 6)")
               + look("積木上寫著「隨機取數 <b>1</b> 到 <b>6</b>」。")) +

        step(2, "拿一頂「搖一搖」的帽子",
             find("event", "當姿勢 晃動 發生")
             + '<p>拖到空白的地方，<b>什麼都不用改</b>。</p>'
             + mcp(ts_gesture("Shake"))
             + look("畫面多了一頂紫紅色的帽子。")
             + adult("積木上的「姿勢」＝你怎麼拿它：搖、翻過來、歪一邊，它都分得出來。"
                     "下拉選單裡還有「正面朝上」「左側偏低」等等，第 7 課會玩到。")) +

        step(3, "帽子裡放「顯示數字」",
             find("basic", "顯示數字")
             + '<p>拖進帽子裡面。</p>'
             + mcp(ts_gesture("Shake", "basic.showNumber(0)"))
             + look("搖一搖（假的那台按 <b>SHAKE</b>）→ 一直出現 <b>0</b>。")) +

        step(4, "把抽籤積木塞進白框框",
             '<p>把第 1 步那塊<b>紫色的「隨機取數」</b>，'
             '<b>拖進</b>「顯示數字」的白色框框裡。</p>'
             '<p>它們會<b>合體</b>變成一塊。</p>'
             + mcp(ts_gesture("Shake", "basic.showNumber(randint(1, 6))"))
             + look("搖一搖 → 跳出一個數字！再搖會<b>變別的</b> 🎲")
             + "") +

        step(5, "做一個盒子記住點數",
             '<p>去 <b>變數</b> 抽屜，建立一個新盒子叫 <code>dice</code>。</p>'
             '<p>把 <b>「變數 dice 設為」</b> 放進帽子裡，'
             '再把<b>抽籤積木</b>搬進它的框框。</p>'
             + mcp(ts_gesture("Shake", "dice = randint(1, 6)", "basic.showNumber(dice)"))
             + '<p>再把「顯示數字」裡面換成圓圓的 <code>dice</code>。</p>'
             + look("搖一搖 → 一樣跳數字。看起來沒變，但它<b>記住</b>了 📦")
             + adult("為什麼要多一個盒子：等一下要「判斷是不是 6」，"
                     "必須先把搖到的數字存下來，不然抽一次就跑掉了。")) +

        step(6, "拿出「如果…那麼…否則」",
             find("logic", "如果 … 那麼 … 否則")
             + note("⚠️ 「否則」不是另外一塊",
                    "抽屜裡有<b>兩塊</b>長得很像的。<br>要挑<b>有「否則」</b>的那一塊。")
             + '<p>拖進帽子裡，放在「設為」的<b>下面</b>。</p>'
             + mc(ts_if("true", (), ()))
             + look("架子搭好了，裡面還空空的。")) +

        step(7, "填上條件：dice = 6",
             '<p>去 <b>邏輯</b> 抽屜，拿那塊 <b class="bname">=</b> 積木。</p>'
             '<p>放進「如果」後面，左邊塞圓圓的 <code>dice</code>、右邊打 <code>6</code>。</p>'
             + mc(ts_if("dice == 6", (), ()))
             + look("條件填好了，但兩條路還是空的。")) +

        step(8, "兩條路各放一樣東西",
             '<p><b>那麼</b> 裡面放 <b>「顯示圖示」</b>，選<b>愛心</b>。</p>'
             '<p><b>否則</b> 裡面放 <b>「顯示數字 dice」</b>。</p>'
             + mcp(ts_gesture("Shake", "dice = randint(1, 6)",
                            ts_if("dice == 6", ("basic.showIcon(IconNames.Heart)",), ("basic.showNumber(dice)",))))
             + tip("🛣️ 「如果／否則」是什麼",
                   "一個<b>岔路口</b>。搖到 6 走上面，其他走下面。每次<b>只走一條</b>。")
             + look("一直搖。搖到 <b>6</b> → 愛心 ❤️，其他 → 顯示點數。")
             + adult("「只走一條」是這一課的核心。可以問他：「搖到 3 的時候，"
                     "會不會也出現愛心？」讓他自己說出「不會，因為走另一條路」。")) +

        tryit("改成<b>抽籤機</b>：把「隨機取數」改成 <b>1 到 100</b>。",
              "用「顯示指示燈」畫出真的骰子點點（下面是 6 點的樣子）。" + leds(DICE6, "六點")) +

        final("l6", [
            "我知道電腦可以「抽籤」，每次給不一樣的數字",
            "我會用「當姿勢 晃動 發生」做搖一搖",
            "我知道「如果…那麼…否則」是同一塊積木",
        ]) + nav_for("l6")
    )
    write("l6", body, "第 6 課：搖一搖骰子")

# ================= 第 7 課 =================
def build_l7():
    body = (
        top("l7", "第 7 課", "🦸 micro:bit 的超能力") +
        goal("🦸", "做一支<b>溫度計</b>，再做一個會自己亮的<b>小夜燈</b>。") +

        '<p>你有皮膚，感覺得到冷熱。</p>'
        '<p>你有眼睛，感覺得到亮暗。</p>'
        '<p>micro:bit 身上也有<b>會感覺的小零件</b> 👂</p>'
        '<div class="note">🌡️ 知道<b>幾度</b>　　💡 知道<b>亮不亮</b>　　🤸 知道<b>有沒有歪一邊</b></div>'
        '<p>它會把感覺到的東西，變成一個<b>數字</b>給你用。</p>'

        + step(1, "拉一頂 A 的帽子，放「顯示數字」",
               '<p>帽子跟「顯示數字」都學過了，先把它們拼好。</p>'
               + mcp(ts_button("A", "basic.showNumber(0)"))
               + look("點 A → 出現 <b>0</b>。")) +

        step(2, "換成「它感覺到的溫度」",
             find("event", "溫度感測值 (°C)", "（圓圓的那種積木，在<b>輸入</b>抽屜）")
             + '<p><b>拖進</b>「顯示數字」的白色框框裡。</p>'
             + mcp(ts_button("A", "basic.showNumber(input.temperature())"))
             + look("點 A → 跳出<b>現在幾度</b> 🌡️")
             + tip("🔥 試試看",
                   "下載到真的板子，<b>手指壓住板子</b>暖一下再按 A——數字會變大！")
             + adult("積木上寫「溫度感測值」，講給孩子聽就說「它感覺到的溫度」。"
                     "圓形積木＝一個數字，可以塞進任何白框框，這個概念第 4 課已經鋪過。")) +

        step(3, "小夜燈：找到「重複無限次」",
             '<p>小夜燈要<b>一直</b>盯著房間亮不亮。</p>'
             '<p>畫面上那塊藍色的 <b>「重複無限次」</b> 就是拿來做這個的。</p>'
             + mcp(ts_forever())
             + look("找到那塊藍色的就打勾 ✅")) +

        step(4, "裡面放「如果…那麼…否則」",
             find("logic", "如果 … 那麼 … 否則", "（要有「否則」的那塊）")
             + '<p>拖進「重複無限次」裡面。</p>'
             + mcp(ts_forever(ts_if("true", (), ())))
             + look("架子搭好了，裡面還空空的。")) +

        step(5, "填條件：比 50 還暗",
             find("logic", "<", "（念做「小於」，在邏輯抽屜）")
             + find("event", "光線感測值", "（<b>0</b> 是全黑，<b>255</b> 是很亮）")
             + '<p>把它們拼成 <b>「光線感測值 &lt; 50」</b>，放到「如果」後面。</p>'
             + mc(ts_if("input.lightLevel() < 50", (), ()))
             + tip("🔍 「&lt;」念做「小於」", "整句是「現在<b>比 50 還暗</b>」。")
             + look("條件填好了，兩條路還是空的。")) +

        step(6, "暗就亮星星，亮就關掉",
             '<p><b>那麼</b> 裡面放「顯示指示燈」，點格子畫一顆<b>星星</b>（第 5 課畫過）。</p>'
             '<p><b>否則</b> 裡面放 <b>「清空畫面」</b>。</p>'
             + mcp(ts_forever(ts_if("input.lightLevel() < 50", (leds_ts(STAR),), ("basic.clearScreen()",))))
             + look("用手<b>蓋住</b>板子 → 星星亮 ✨；<b>放開</b> → 熄掉。")
             + leds(STAR, "變暗 → 夜燈亮")
             + adult("如果太晚亮或一直亮著，把 <code>50</code> 調大或調小。"
                     "室內光線差異很大，這個數字本來就要現場試——"
                     "讓孩子自己試出「他家的數字」，比給他標準答案好。")) +

        step(7, "拉一頂「往左歪」的帽子",
             find("event", "當姿勢 晃動 發生")
             + '<p>拖出來，點 <b>晃動</b> 的選單，改成 <b>「左側偏低」</b>。</p>'
             + mcp(ts_gesture("TiltLeft"))
             + look("多了一頂帽子，上面寫著「左側偏低」。")
             + adult("「左側偏低」就是往左邊歪。選單裡還有右側偏低、正面朝上、背面朝上、"
                     "標誌朝上、自由掉落——都可以讓他玩玩看。")) +

        step(8, "裡面放向左的箭頭",
             find("basic", "顯示箭頭", "（基本抽屜的<b>最後一塊</b>）")
             + '<p>放進帽子裡，點<b>北</b>的選單，改成<b>西</b>（西就是左邊）。</p>'
             + note("🧭 為什麼不用「顯示圖示」", "「顯示圖示」的選單裡<b>沒有箭頭</b>，要用這塊。")
             + mcp(ts_gesture("TiltLeft", "basic.showArrow(ArrowNames.West)"))
             + look("把板子<b>往左歪</b> → 箭頭指左 ⬅️")) +

        step(9, "再做一頂「往右歪」的",
             '<p>做法一模一樣：帽子改成 <b>「右側偏低」</b>，箭頭改成<b>東</b>（東就是右邊）。</p>'
             + mcp(ts_gesture("TiltRight", "basic.showArrow(ArrowNames.East)"))
             + look("往左歪 → 指左；往右歪 → 指右。像方向盤 🚗")) +

        tryit("把夜燈的 <code>50</code> 改成 <code>100</code> 或 <code>20</code>，找出最好用的數字。",
              "做一個<b>怕熱的臉</b>：溫度大於 30 就哭臉 😢，不然就笑臉 😀。") +

        final("l7", [
            "我知道 micro:bit 感覺得到冷熱、亮暗、有沒有歪",
            "我會把「溫度感測值」「光線感測值」塞進別的積木裡",
            "我做出了會自己亮的小夜燈",
        ]) + nav_for("l7")
    )
    write("l7", body, "第 7 課：micro:bit 的超能力")

# ================= 第 8 課 =================
def build_l8():
    body = (
        top("l8", "第 8 課", "🎵 音樂盒") +
        goal("🎹", "按按鈕就發出聲音，做一台自己的<b>小鋼琴</b>。") +

        '<p>前面都在玩「<b>看</b>」的。這一課換「<b>聽</b>」的 🎤</p>'
        + note("🔊 聽得到聲音嗎",
               "<b>假的那台</b>直接就有聲音 🔈<br>"
               "真的板子：<b>新款</b>有內建小喇叭；<b>舊款</b>要用鱷魚夾接耳機。") +

        step(1, "先拉一頂 A 的帽子",
             '<p>去 <b>輸入</b> 抽屜，拿 <b>「當按鈕 A 被按下」</b>（第 3 課學過）。</p>'
             '<p>放在空白的地方。</p>'
             + mcp(ts_button("A"))
             + look("畫面上多了一頂空空的帽子。")) +

        step(2, "找出會發出聲音的積木",
             '<p>去 <b>音效</b> 抽屜（紅色的）。</p>'
             + note("🔎 抽屜裡有<b>分區</b>，看標題找",
                    "最上面那區是「<b>旋律（Melody）</b>」——<b>不是</b>我們要的。<br>"
                    "往下一點點，第二區叫「<b>音高（Tone）</b>」，"
                    "我們要的是那一區的<b>第一塊</b>。")
             + note("⚠️ 這塊積木上面是<b>英文字</b>",
                    "不用看懂，認得上面有 <b>中音 C</b> 就對了：")
             + mc(tone_ts())
             + note("🚫 別拿錯成這兩塊",
                    "① 旋律區那塊<b>也很長</b>，但上面寫的是 <b>melody</b>，不是我們要的。<br>"
                    "② 下面那塊比較短、寫中文的「演奏 音階」，"
                    "聲音<b>不會停</b>，會一直叫。")
             + mc("music.ringTone(262)")
             + look("找到「音高（Tone）」區的第一塊就打勾 ✅")
             + adult("MakeCode 上游改過這塊積木的英文原文，繁體中文翻譯因此失效，"
                     "編輯器只好顯示英文 <code>play tone … until done</code>，我們改不了。<br>"
                     "短的那塊中文「演奏音階」是 ringTone，播了不會自己停，"
                     "小孩很容易照中文字挑到它。看到聲音停不下來，就是拿錯了。")) +

        step(3, "把它拖進帽子裡",
             '<p>什麼都<b>不用改</b>，直接放進去。</p>'
             + mcp(ts_button("A", tone_ts()))
             + look("點 A → 「叮」一聲！你的第一個琴鍵完成了 🎵")) +

        step(4, "做第二個琴鍵：B",
             '<p>再做一頂 <b>B</b> 的帽子，裡面一樣放那塊<b>長長的英文積木</b>。</p>'
             + mcp(ts_button("B", tone_ts()))
             + look("點 A 和點 B，聲音<b>一模一樣</b>。下一步來換音 👇")) +

        step(5, "把 B 的音換掉",
             '<p>點積木上的 <b>中音 C</b>，選單會打開。</p>'
             '<p><b>一個一個點點看</b>，用<b>耳朵</b>挑一個你喜歡的 👂</p>'
             + '<p>下面只是一個<b>例子</b>，你挑的音可以不一樣：</p>'
             + mcp(ts_button("B", tone_ts("中音 E")))
             + note("👂 不用看懂那些字",
                    "選單上寫「中音 C」「中音 D」那些是<b>音的名字</b>。<br>"
                    "<b>不用管它</b>，點下去聽聽看，好聽就用。")
             + optional("🎼 想知道音的名字嗎？（可以不看）",
                        "中音 C＝<b>Do</b>、中音 D＝<b>Re</b>、中音 E＝<b>Mi</b>、"
                        "中音 F＝<b>Fa</b>、中音 G＝<b>So</b>。<br>"
                        "上面還有<b>高音</b>（比較尖），下面有<b>低音</b>（比較低沉）。")
             + look("點 A 一個音、點 B 另一個音——兩個琴鍵完成 🎹")) +

        step(6, "做一頂 A+B 的帽子",
             '<p>再拉一頂帽子，把按鈕改成 <b>A+B</b>。</p>'
             '<p>裡面先放<b>一塊</b>，音留 <b>中音 C</b>。</p>'
             + mcp(ts_button("AB", tone_ts()))
             + look("兩顆一起按 → 響一聲。")) +

        step(7, "再疊四塊，變成一小段曲子",
             '<p>在下面<b>一塊一塊</b>加上去，每一塊都<b>挑一個不一樣的音</b>。</p>'
             '<p>每加一塊就<b>按一次</b>聽聽看，自己排出好聽的順序 🎶</p>'
             + mcp(ts_button("AB", tone_ts("中音 C"), tone_ts("中音 D"), tone_ts("中音 E"),
                                  tone_ts("中音 F"), tone_ts("中音 G")))
             + look("兩顆一起按 → <b>五個音一個接一個</b>唱出來 🎶")
             + leds(NOTE, "唱歌囉")
             + adult("一次疊五塊對孩子太多。請他每加一塊就按一次，"
                     "聽到多一個音再加下一塊——這樣他會自己發現「積木由上往下一個一個做」。")) +

        step(8, "把音變長或變短",
             '<p>點積木上的 <b>1 拍</b>，選單裡改成 <b>1/2 拍</b>。</p>'
             + mc(tone_ts("中音 C", "1/2 拍") + "\n" + tone_ts("中音 D", "2 拍"))
             + tip("⏱️ 「拍」是聲音的長短",
                   "<b>1/2 拍</b>＝短短的，<b>1 拍</b>＝普通，<b>2 拍</b>＝長長的。")
             + look("同樣的音，聽起來變短或變長了。")) +

        tryit("把小鋼琴的音<b>換成你喜歡的</b>。",
              "一邊唱歌一邊<b>顯示圖示</b>，做一支 MV 🎬") +

        final("l8", [
            "我知道聲音的積木在「音效」抽屜（紅色）",
            "我找得到那塊長長的英文積木，也知道別拿錯短的那塊",
            "我把好幾個音排在一起，變成一小段曲子",
        ]) + nav_for("l8")
    )
    write("l8", body, "第 8 課：音樂盒")

# ================= 第 9 課（綜合專題）=================
def build_l9():
    body = (
        top("l9", "第 9 課 · 大魔王關", "🏆 電子寵物大挑戰") +
        goal("🐣", "養一隻<b>電子寵物</b>。它會<b>肚子餓</b>，你要<b>餵它、陪它玩</b>。") +

        '<div class="pill" style="justify-content:flex-start">'
        '<span>💡 圖示</span><span>🅰️ 按鈕</span><span>📦 變數</span>'
        '<span>🔁 重複無限次</span><span>🤔 如果／否則</span>'
        '<span>🤸 搖一搖</span><span>🎵 聲音</span></div>'
        '<p class="lead">這一關會用到<b>前面每一課</b>的本領。慢慢來，一塊一塊拼。</p>'

        + step(1, "做一個盒子裝寵物的心情",
               '<p>去 <b>變數</b> 抽屜，建立一個盒子叫 <code>happy</code>。</p>'
               '<p>裡面的數字<b>越大，牠越開心</b>。</p>'
               + look("抽屜裡多出寫著 <code>happy</code> 的新積木。")) +

        step(2, "開機先給牠 5 分心情",
             '<p>把 <b>「變數 happy 設為」</b> 拖進 <b>「當啟動時」</b>，數字改成 <code>5</code>。</p>'
             + mcp("let happy = 5")
             + look("畫面沒變化，是正常的 👍")) +

        step(3, "開機露出笑臉",
             '<p>在下面加一塊「顯示圖示」，選<b>笑臉</b>。</p>'
             + mcp("let happy = 5\nbasic.showIcon(IconNames.Happy)")
             + look("一開始就笑笑的 😀")) +

        step(4, "拉一頂 A 的帽子（餵牠吃東西）",
             '<p>去 <b>輸入</b> 抽屜拿 <b>「當按鈕 A 被按下」</b>，放空白處。</p>'
             + mcp(ts_button("A"))
             + look("多了一頂空帽子。")) +

        step(5, "吃東西 → 心情加 1",
             '<p>放一塊 <b>「變數 happy 改變 1」</b> 進帽子裡。</p>'
             + mcp(ts_button("A", "happy += 1"))
             + look("點 A 還沒反應。再加兩塊就有了 👇")) +

        step(6, "吃東西 → 露出好吃的表情",
             '<p>加一塊「顯示圖示」，挑一張<b>吐舌頭的臉</b>——跟下面積木上的<b>小圖一樣</b>那張。</p>'
             + mcp(ts_button("A", "happy += 1", "basic.showIcon(IconNames.Silly)"))
             + look("點 A → 換成吐舌頭的臉 😛")) +

        step(7, "吃東西 → 加一聲「叮」",
             '<p>去 <b>音效</b> 抽屜，拿那塊<b>長長的英文積木</b>（第 8 課那塊）。</p>'
             '<p>放在最上面，拍數改成 <b>1/2 拍</b>。</p>'
             + mcp(ts_button("A", tone_ts("中音 C", "1/2 拍"), "happy += 1",
                             "basic.showIcon(IconNames.Silly)"))
             + look("點 A → 「叮」一聲 ＋ 吐舌頭的臉 😛")) +

        step(8, "拉一頂「搖一搖」的帽子（陪牠玩）",
             '<p>拿 <b>「當姿勢 晃動 發生」</b>，放空白處。</p>'
             + mcp(ts_gesture("Shake"))
             + look("現在有<b>三頂</b>帽子了。")) +

        step(9, "陪玩 → 加心情、換表情",
             '<p>裡面放 <b>「變數 happy 改變 1」</b> 和一張<b>戴墨鏡的酷臉</b>——照下面積木上的小圖挑。</p>'
             + mcp(ts_gesture("Shake", "happy += 1", "basic.showIcon(IconNames.Fabulous)"))
             + look("搖一搖 → 戴墨鏡的酷臉 😎")) +

        step(10, "讓牠會肚子餓：先放「暫停」",
             '<p>用畫面上的 <b>「重複無限次」</b>。</p>'
             '<p>裡面放一塊「暫停」，數字改成 <code>5000</code>（五秒）。</p>'
             + mcp(ts_forever("basic.pause(5000)"))
             + look("什麼都沒發生，是正常的 👍")) +

        step(11, "每五秒餓一點",
             '<p>下面加 <b>「變數 happy 改變」</b>，數字打 <code>-1</code>。</p>'
             + note("➖ 「改變 -1」是什麼", "就是<b>減 1</b>。前面加一個減號就好。")
             + mcp(ts_forever("basic.pause(5000)", "happy += -1"))
             + look("表情還沒變，因為還沒叫它看心情。最後一步 👇")) +

        step(12, "心情低就變難過",
             '<p>下面加一塊 <b>「如果…那麼…否則」</b>。</p>'
             '<p>條件是 <b>happy &gt; 3</b>：<b>那麼</b> 放笑臉，<b>否則</b> 放哭臉。</p>'
             + mcp(ts_forever("basic.pause(5000)", "happy += -1",
                             ts_if("happy > 3", ("basic.showIcon(IconNames.Happy)",), ("basic.showIcon(IconNames.Sad)",))))
             + look("放著不管 → 牠會變<b>難過</b> 😢。餵牠或搖牠 → 又<b>開心</b> 😀")
             + leds(ICON_HAPPY, "有照顧") + leds(ICON_SAD, "太久沒理")
             + adult("這一課的重點不是新積木，是<b>四塊帽子同時在跑</b>："
                     "開機、按 A、搖一搖、重複無限次。<br>"
                     "孩子最常卡在「為什麼不用把它們接在一起」——"
                     "可以指著畫面說：每一頂帽子都是一個獨立的規則，"
                     "就像寵物同時會被餵、會肚子餓、會有表情。<br>"
                     "12 步很長，分兩次上完完全可以，做到第 9 步就是一隻能餵能玩的寵物了。")) +

        tryit("<b>會生病</b>：happy 太低（小於 2）就顯示骷髏 💀。",
              "<b>幫牠取名字</b>：開機時先用「顯示文字」跑出寵物的名字。") +

        final("l9", [
            "我用一個變數（happy）當寵物的心情",
            "我用按鈕和搖一搖照顧牠",
            "我用「重複無限次」讓牠會肚子餓",
            "我用「如果…那麼…否則」讓牠換表情",
        ]) +

        '<div class="goal win"><div class="big">🎉</div><div>'
        '<h3>基礎篇完成，太厲害了！</h3>'
        '<p>從讓一顆燈亮起來，到養出一隻會撒嬌的電子寵物。<br>'
        '燈、按鈕、盒子、重複、抽籤、判斷、感覺、聲音——<b>這些都是真的程式設計本領</b>！<br>'
        '休息一下，準備好就進<b>進階篇</b>：隔空連線、小遊戲，還有香蕉鋼琴 🍌</p></div></div>'

        + nav_for("l9")
    )
    write("l9", body, "第 9 課：電子寵物大挑戰")

# ================= 第 10 課 =================
def build_l10():
    body = (
        top("l10", "第 10 課 · 進階篇", "📡 廣播雙人連線") +
        goal("📡", "讓<b>兩台</b> micro:bit <b>隔空聊天</b>，不用任何電線。") +

        '<p>廣播就像<b>對講機</b> 📻：一台<b>喊</b>，另一台<b>聽到</b>。</p>'
        '<p>兩台要先講好<b>同一個暗號</b> 🔑，才聽得到對方。</p>'
        + note("💻 只有一台也能玩",
               "只要用到<b>廣播</b>積木，假的那台會自動<b>變成兩台</b>，可以看它們互傳訊息！") +

        step(1, "先講好暗號",
             find("radio", "廣播群組設為 1")
             + note("⚠️ 抽屜叫「廣播」，不是「無線電」", "粉紅色的那個抽屜。")
             + '<p>拖進 <b>「當啟動時」</b> 裡面，數字保持 <code>1</code>。</p>'
             + mcp("radio.setGroup(1)")
             + tip("🔑 暗號是什麼",
                   "只有<b>同一個號碼</b>的 micro:bit 聽得到彼此。"
                   "想跟朋友玩不被別人吵，就約好一個祕密號碼。")
             + look("畫面上出現<b>兩台</b>假的 micro:bit 了！")) +

        step(2, "拉一頂 A 的帽子",
             '<p>去 <b>輸入</b> 抽屜拿 <b>「當按鈕 A 被按下」</b>，放空白處。</p>'
             + mcp(ts_button("A"))
             + look("多了一頂空帽子。")) +

        step(3, "按 A 就喊一聲",
             find("radio", "廣播發送數字 0")
             + '<p>放進帽子裡，把 <code>0</code> 改成 <code>7</code>。</p>'
             + mcp(ts_button("A", "radio.sendNumber(7)"))
             + look("點 A 還沒反應——因為<b>還沒人在聽</b>。下一步 👇")) +

        step(4, "拉一頂「聽到了」的帽子",
             find("radio", "當收到廣播數字 receivedNumber", "（這是一頂<b>帽子</b>）")
             + '<p>拖到空白的地方，<b>什麼都不用改</b>。</p>'
             + mcp(ts_radio_number())
             + look("多了一頂粉紅色的帽子。")) +

        step(5, "聽到就跳出愛心",
             '<p>裡面放一塊「顯示圖示」，選<b>愛心</b>。</p>'
             + mcp(ts_radio_number("basic.showIcon(IconNames.Heart)"))
             + look("在<b>其中一台</b>點 A → <b>另一台</b>跳出愛心 ❤️ 隔空傳情 💌")
             + leds(HEART, "收到訊息")) +

        step(6, "再加一聲「叮」",
             '<p>愛心下面加一塊<b>長長的英文音效積木</b>（第 8 課那塊）。</p>'
             + mcp(ts_radio_number("basic.showIcon(IconNames.Heart)", tone_ts()))
             + look("收到訊息 → 愛心 ＋ 「叮」一聲 🔔")
             + adult("兩台都要下載<b>同一個程式</b>，因為每一台都同時是「喊的人」和「聽的人」。<br>"
                     "孩子常問「為什麼自己按 A 自己沒反應」——因為喊的那台只負責喊，"
                     "接收的帽子是給<b>對方</b>觸發的。")) +

        tryit("用<b>不同數字</b>代表不同意思：收到 1 顯示笑臉、收到 2 用「顯示指示燈」畫星星（用「如果／否則」）。",
              "有兩塊真板子的話，兩台都<b>下載同一個程式</b>，就能互相傳訊息了 📡") +

        final("l10", [
            "我知道兩台 micro:bit 要用同一個「暗號」（群組）",
            "我會用「廣播發送數字」喊話",
            "我會用「當收到廣播數字」接話",
        ]) + nav_for("l10")
    )
    write("l10", body, "第 10 課：廣播雙人連線")

# ================= 第 11 課 =================
def build_l11():
    body = (
        top("l11", "第 11 課 · 進階篇", "🎮 LED 小遊戲：燈光快停") +
        goal("🎯", "一顆燈<b>來回跑</b>，你要抓準時機按 A，讓它停在<b>正中間</b>。") +

        '<p>25 顆燈，每一顆都有自己的<b>位置</b>，用兩個數字說：</p>'
        '<div class="note"><b>x</b>＝左右<b>第幾個</b>（0～4）　　<b>y</b>＝上下<b>第幾排</b>（0～4）</div>'

        + step(1, "先點亮正中間那一顆",
               find("led", "點亮 x 0 y 0")
               + '<p>拖進「當啟動時」，兩個數字都改成 <code>2</code>。</p>'
               + mcp("led.plot(2, 2)")
               + look("<b>正中央</b>那一顆燈亮起來。")
               + leds(CENTER, "x=2, y=2 → 正中央")) +

        step(2, "做兩個盒子",
             '<p>去 <b>變數</b> 抽屜，建立<b>兩個</b>盒子：</p>'
             '<p>📦 <code>x</code>＝燈現在在<b>左右第幾個</b></p>'
             '<p>📦 <code>dir</code>＝<b>往哪邊跑</b>（<code>1</code> 往右、<code>-1</code> 往左）</p>'
             + look("抽屜裡多出 <code>x</code> 和 <code>dir</code> 的積木。")) +

        step(3, "開機時先設定好",
             '<p>在 <b>「當啟動時」</b> 裡放兩塊「設為」：<code>x</code> 設為 <code>0</code>、'
             '<code>dir</code> 設為 <code>1</code>。</p>'
             + mcp("let x = 0\nlet dir = 1")
             + look("畫面沒變化，是正常的 👍")) +

        step(4, "讓燈畫出來、再擦掉",
             '<p>在 <b>「重複無限次」</b> 裡放兩塊：先 <b>「清空畫面」</b>，'
             '再 <b>「點亮 x y」</b>。</p>'
             '<p>x 的框框塞圓圓的 <code>x</code>，y 打 <code>2</code>。</p>'
             + mcp(ts_forever("basic.clearScreen()", "led.plot(x, 2)"))
             + look("最<b>左邊</b>中間那顆燈亮著，還不會動。")) +

        step(5, "讓它動起來",
             '<p>下面再加兩塊：<b>「暫停 200 毫秒」</b>，'
             '然後 <b>「變數 x 改變」</b>，框框裡塞圓圓的 <code>dir</code>。</p>'
             + mcp(ts_forever("basic.clearScreen()", "led.plot(x, 2)", "basic.pause(200)", "x += dir"))
             + look("燈往右邊跑⋯⋯然後<b>跑出畫面不見了</b> 😅 下一步修好它 👇")) +

        step(6, "跑到最右邊就轉頭",
             '<p>加一塊 <b>「如果…那麼」</b>——這次用<b>沒有</b>「否則」的那塊。</p>'
             '<p>條件 <b>x &gt; 3</b>，裡面放 <b>「變數 dir 設為 -1」</b>。</p>'
             + mcp(ts_forever("basic.clearScreen()", "led.plot(x, 2)", "basic.pause(200)",
                              "x += dir", ts_if("x > 3", ("dir = -1",))))
             + look("燈跑到右邊會<b>轉頭往回跑</b>，但跑到左邊又不見了。")) +

        step(7, "跑到最左邊也轉頭",
             '<p>再加一塊一樣的，條件改成 <b>x &lt; 1</b>，裡面放 '
             '<b>「變數 dir 設為 1」</b>。</p>'
             + mcp(ts_forever("basic.clearScreen()", "led.plot(x, 2)", "basic.pause(200)", "x += dir",
                             ts_if("x > 3", ("dir = -1",)), ts_if("x < 1", ("dir = 1",))))
             + look("燈像乒乓球一樣<b>左右彈來彈去</b> 🏓")
             + adult("這是這套教材最難的一步。<code>dir</code> 存的是「方向」，"
                     "碰到邊就把方向反過來——這個想法比積木本身難。<br>"
                     "可以用手在桌上來回走給他看，走到桌邊就轉身，"
                     "邊走邊說「現在 dir 是往右／現在改成往左」。")) +

        step(8, "拉一頂 A 的帽子，加上判斷",
             '<p>做一頂 <b>A</b> 的帽子，裡面放 <b>有「否則」</b> 的那塊。</p>'
             '<p>條件是 <b>x = 2</b>（正中間）。</p>'
             + mcp(ts_button("A", ts_if("x == 2", (), ())))
             + look("架子好了，兩條路還空著。")) +

        step(9, "贏了笑臉，輸了哭臉",
             '<p><b>那麼</b> 放<b>笑臉</b> ＋ 一個<b>音</b>（音效抽屜那塊長長的英文積木）。</p>'
             '<p><b>否則</b> 放<b>哭臉</b>。</p>'
             + mcp(ts_button("A", ts_if("x == 2", ("basic.showIcon(IconNames.Happy)", tone_ts("中音 G")),
                                               ("basic.showIcon(IconNames.Sad)",))))
             + look("燈跑到正中間<b>那一瞬間</b>按 A → 笑臉＋歡呼 🎉 按錯 → 哭臉 😢")) +

        tryit("把「暫停 <code>200</code>」改小，燈跑更快、更難抓。",
              "加<b>分數</b>：贏了就 <code>score</code> 改變 1，再用「顯示數字」秀出來。") +

        final("l11", [
            "我知道每顆燈有 x（左右第幾個）和 y（上下第幾排）",
            "我用變數＋重複無限次讓燈自己跑，碰邊就轉頭",
            "我做出了有輸有贏的小遊戲",
        ]) + nav_for("l11")
    )
    write("l11", body, "第 11 課：LED 小遊戲")

# ================= 第 12 課（最終關）=================
def build_l12():
    def touch(pin, n, num):
        return mcp(ts_pin(pin, tone_ts(n, "1/2 拍"), f"basic.showNumber({num})"))
    body = (
        top("l12", "第 12 課 · 最終關", "🍌 觸摸香蕉鋼琴") +
        goal("🎹", "用<b>香蕉</b>當琴鍵！手一碰就發出聲音 🍌🎵") +

        '<p>看 micro:bit 最下面那一排<b>金色的大孔</b>，上面寫著 <b>0、1、2、3V、GND</b>。</p>'
        '<p>其中 <b>P0、P1、P2</b> 很特別——它們知道<b>有沒有被碰到</b>。</p>'

        + step(1, "拉一頂「碰到 P0」的帽子",
               find("event", "當引腳 P0 被按下", "（在<b>輸入</b>抽屜裡）")
               + note("⚠️ 積木上寫「被<b>按下</b>」", "不是「被觸碰」，別找錯了。")
               + '<p>拖到空白的地方。</p>'
               + mcp(ts_pin("P0"))
               + look("多了一頂帽子，上面寫著 <b>P0</b>。")) +

        step(2, "第一個琴鍵：放一個音",
             '<p>裡面放<b>音效抽屜那塊長長的英文積木</b>，拍數改 <b>1/2 拍</b>。</p>'
             '<p>再放一塊「顯示數字」，打 <code>1</code>。</p>'
             + touch("P0", "中音 C", "1")
             + look("在假的那台上，<b>點一下 P0 那個金色的孔</b> → 響一聲 🎵")) +

        step(3, "第二個琴鍵：P1",
             '<p>再拖一頂一樣的帽子，點 <b>P0</b> 的選單改成 <b>P1</b>。</p>'
             '<p>裡面的音改成 <b>中音 E</b>，數字打 <code>3</code>。</p>'
             + touch("P1", "中音 E", "3")
             + look("點 P1 那個孔 → <b>不一樣</b>的音 🎵")) +

        step(4, "第三個琴鍵：P2",
             '<p>做法一樣，選單改 <b>P2</b>，音改 <b>中音 G</b>，數字打 <code>5</code>。</p>'
             + touch("P2", "中音 G", "5")
             + look("三個孔各一個音——三個琴鍵完成 🎹")
             + leds(NOTE, "碰一下就唱歌")) +

        step(5, "夾上香蕉",
             '<p>用<b>鱷魚夾</b>，一端夾 <b>P0</b>，另一端夾一根<b>香蕉</b> 🍌</p>'
             + look("線接好了，但還不會響。下一步是關鍵 👇")) +

        step(6, "手要捏住 GND",
             '<p>再用一條線夾住 <b>GND</b>。</p>'
             '<p>你的手<b>捏住它不要放</b>，另一隻手去<b>碰香蕉</b>。</p>'
             + tip("💡 沒有香蕉也行",
                   "鋁箔紙、金屬湯匙、濕海綿、朋友的手⋯⋯只要<b>會導電</b>都行。")
             + look("碰香蕉 → 發出聲音 🍌🎵")
             + adult("最常見的失敗原因就是<b>手放掉了 GND</b>。<br>"
                     "電要繞一圈才會通：板子 → 香蕉 → 手 → GND → 回到板子。"
                     "手鬆開，圈就斷了。<br>"
                     "另外香蕉太乾也可能不靈，換一根或改用濕海綿。")) +

        tryit("三個音<b>換成你喜歡的</b>，彈一小段旋律。",
              "用不同<b>水果</b>當琴鍵，看哪一種最好彈。") +

        final("l12", [
            "我知道 P0、P1、P2 這三個金色的孔感覺得到被碰",
            "我會用「當引腳 被按下」讓碰觸發出聲音",
            "我知道手要一直捏著 GND，才彈得出聲音",
        ]) +

        '<div class="goal win final-win"><div class="big">🏆</div><div>'
        '<h3>全部闖關成功！你是 micro:bit 大師 🎓</h3>'
        '<p>從第一顆亮起來的燈，一路到會連線、會玩遊戲、還會彈香蕉鋼琴。<br>'
        '你已經學會了<b>真正的程式設計</b>。<br><br>'
        '最棒的還在後面：現在換你<b>發明自己的作品</b>——想做什麼，就用積木把它拼出來吧！🌟</p></div></div>'

        + nav_for("l12")
    )
    write("l12", body, "第 12 課：觸摸香蕉鋼琴")

# ================= 101 遊戲區 =================
# 每個遊戲宣告自己用到哪幾塊積木（BLOCKS 的 id）。build 時會檢查 id 都存在，
# 並算出所有遊戲合起來的涵蓋率——「用盡可能多的積木」才是可驗證的，不是喊口號。
GAMES = [
    # tier="easy"：完全不用變數、不用 x/y 座標、不用音名。給還沒準備好的孩子先玩。
    dict(id="e3", em="🧭", title="歪歪指路", sub="板子歪哪邊，箭頭就指哪邊", tier="easy",
         uses=[
             # 基本關
             "event.onGesture", "basic.showArrow",
             # 加料關
             "basic.clearScreen", "basic.showLeds", "math.random", "logic.ifElse",
             "logic.eq",
         ]),
    dict(id="e4", em="💡", title="小夜燈", sub="天黑就自己亮，變亮就熄掉", tier="easy",
         uses=[
             # 基本關
             "basic.forever", "logic.ifElse", "logic.lt", "event.lightLevel",
             "basic.showIcon", "basic.clearScreen",
             # 加料關
             "basic.showNumber", "basic.showLeds", "led.brightness",
         ]),
    dict(id="e1", em="✌️", title="猜拳機", sub="搖一搖，隨機出石頭、剪刀或布", tier="easy",
         uses=[
             # 基本關
             "event.onGesture", "basic.showLeds", "math.random", "logic.eq", "logic.ifElse",
             # 加料關
             "basic.showIcon", "basic.pause", "basic.clearScreen", "music.playTone",
             "basic.onStart", "var.set", "var.change", "var.get", "basic.showNumber",
         ]),
    dict(id="e2", em="⚡", title="反應王", sub="燈在左邊按 A、右邊按 B，看你多快", tier="easy",
         uses=[
             # 基本關
             "basic.onStart", "basic.showString", "basic.forever", "math.random",
             "logic.eq", "logic.ifElse", "basic.showLeds", "basic.pause",
             "event.buttonIsPressed", "basic.showIcon", "basic.clearScreen",
             # 加料關
             "music.playTone", "event.onGesture", "var.set", "var.change", "var.get",
             "basic.showNumber",
         ]),
    dict(id="e5", em="🔢", title="按按計數器", sub="按一下加一，幫你數東西", tier="easy",
         uses=[
             # 基本關
             "basic.onStart", "var.set", "event.onButton", "var.change",
             "basic.showNumber", "var.get",
             # 加料關
             "logic.if", "logic.eq", "basic.showIcon", "event.onGesture",
         ]),
    dict(id="g1", em="⭐", title="接星星", sub="星星掉下來，左右跑去接住它", tier="main",
         uses=[
             # 基本關
             "basic.onStart", "basic.forever", "basic.clearScreen", "basic.pause",
             "basic.showNumber", "led.plot", "var.set", "var.change", "var.get",
             "math.random", "event.onButton", "logic.if", "logic.ifElse",
             "logic.eq", "logic.lt", "music.playTone",
             # 加料關
             "event.onGesture", "basic.showIcon", "basic.showString", "basic.showLeds",
             "basic.showArrow", "loop.repeat", "loop.forIndex", "event.lightLevel",
             "math.sub", "math.mul",
         ]),
    dict(id="g2", em="🔨", title="打地鼠", sub="地鼠冒出來，在左邊按 A、右邊按 B", tier="main",
         uses=[
             "basic.onStart", "basic.forever", "basic.clearScreen", "basic.pause",
             "basic.showNumber", "led.plot", "led.unplot", "var.set", "var.change",
             "var.get", "math.random", "logic.ifElse", "logic.lt", "music.playTone",
             "event.buttonIsPressed",
             # 加料關
             "loop.while", "logic.true", "logic.or", "led.toggle", "music.rest",
             "event.onPin", "event.pinIsPressed", "led.brightness", "math.add",
         ]),
    dict(id="g3", em="🪨", title="躲石頭", sub="石頭一直掉，左右閃開，活越久分越高", tier="main",
         uses=[
             "basic.onStart", "basic.clearScreen", "basic.pause", "basic.showNumber",
             "basic.showIcon", "led.plot", "led.point", "var.set", "var.change",
             "var.get", "math.random", "event.onButton", "logic.if", "logic.and",
             "logic.eq", "loop.while", "music.ringTone", "music.stopAll",
             # 加料關
             "radio.setGroup", "radio.sendNumber", "radio.onNumber",
             "radio.sendString", "radio.onString", "event.temperature", "loop.repeat",
         ]),
]

def _block_by_id(bid):
    for b in BLOCKS:
        if b["id"] == bid:
            return b
    raise KeyError(f"GAMES 裡的 uses 用到不存在的積木 id：{bid}")

def game_by_id(gid):
    return [g for g in GAMES if g["id"] == gid][0]

def covered_ids():
    out = set()
    for g in GAMES:
        out |= set(g["uses"])
    return out

def game_top(gid, label, title):
    G = game_by_id(gid)
    return (f'<div class="crumb"><a href="index.html">冒險地圖</a> / '
            f'<a href="101.html">101 遊戲區</a> / {esc(G["title"])}</div>'
            f'<span class="eyebrow">{esc(label)}</span>' + done_badge() + f'<h1>{title}</h1>')

def stage(emoji, title, text):
    """基本關／加料關 的分隔標題。"""
    return (f'<div class="stage"><span class="em">{emoji}</span>'
            f'<span class="t">{esc(title)}</span><span class="d">{text}</span></div>')

def uses_section(gid):
    """自動列出這個遊戲用到的積木，重用圖鑑的渲染。"""
    G = game_by_id(gid)
    seen, cards = set(), []
    for bid in G["uses"]:
        if bid in seen:
            continue
        seen.add(bid)
        b = _block_by_id(bid)
        cards.append(f'<div class="ucard">{render_dex_block(b)}<p>{esc(b["desc"])}</p></div>')
    return ('<h2>🧱 這個遊戲用到的積木</h2>'
            f'<p class="lead" style="margin-top:0">一共 <b>{len(seen)}</b> 塊。'
            '看不懂哪一塊，就回 <a href="blocks.html">積木圖鑑</a> 翻一翻。</p>'
            '<div class="uses">' + "".join(cards) + '</div>')

def game_nav(gid):
    ids = [g["id"] for g in GAMES]
    i = ids.index(gid)
    left = '<a class="btn ghost" href="101.html">← 回遊戲區</a>'
    right = ''
    if i < len(GAMES) - 1:
        n = GAMES[i + 1]
        right = f'<a class="btn g" href="{n["id"]}.html">{n["em"]} {esc(n["title"])} →</a>'
    return f'<div class="nav">{left}<span class="sp"></span>{right}</div>'

def write_game(gid, body, title):
    open(os.path.join(REPO, f"{gid}.html"), "w").write(
        page(gid, body, title, f' data-lesson="{gid}"'))

# ---- 遊戲區首頁 ----
def build_games_hub():
    cov = covered_ids()
    missing = [b for b in BLOCKS if b["id"] not in cov]

    def cards_for(tier):
        out = []
        for g in [x for x in GAMES if x["tier"] == tier]:
            out.append(f'<a class="gcard" href="{g["id"]}.html"><span class="em">{g["em"]}</span>'
                       f'<h3>{esc(g["title"])}</h3><p>{esc(g["sub"])}</p>'
                       f'<span class="n">用到 {len(set(g["uses"]))} 塊積木</span></a>')
        return '<div class="gcards">' + "".join(out) + '</div>'

    n_easy = len([g for g in GAMES if g["tier"] == "easy"])
    n_main = len([g for g in GAMES if g["tier"] == "main"])

    miss_html = ''
    if missing:
        items = "".join(f'<div class="ucard">{render_dex_block(b)}<p>{esc(b["desc"])}</p></div>'
                        for b in missing)
        miss_html = ('<h2>🕳️ 這些遊戲沒用到的積木</h2>'
                     f'<p class="lead" style="margin-top:0">還有 <b>{len(missing)}</b> 塊沒派上用場。'
                     '想挑戰的話，看看能不能把它塞進你的遊戲裡 💪</p>'
                     '<div class="uses">' + items + '</div>')

    body = (
        '<div class="crumb"><a href="index.html">冒險地圖</a> / 101 遊戲區</div>'
        '<span class="eyebrow">動手做遊戲</span>'
        '<h1>🎮 101 遊戲區</h1>'

        + goal("🕹️", f"用積木做出 <b>{len(GAMES)} 個真的能玩</b>的小遊戲。")

        + '<p><a href="blocks.html">積木圖鑑</a>是<b>認字</b>，這裡是<b>造句</b> ✍️</p>'
        '<p>每個遊戲玩法都不一樣，所以會用到<b>不同抽屜</b>的積木。</p>'

        + '<div class="bar101"><div class="fill" style="width:'
        + f'{len(cov) / len(BLOCKS) * 100:.0f}%"></div>'
        + f'<span class="txt">這些遊戲一共用到 {len(cov)} / {len(BLOCKS)} 塊積木</span></div>'

        + note("🧩 每個遊戲都分兩段",
               "<b>🎮 基本關</b>：做完就<b>能玩了</b>。<br>"
               "<b>🍬 加料關</b>：一關一個小點子，<b>做幾關都可以</b>，隨時停下來都算完成。")

        + f'<h2>🌱 先玩這個（{n_easy} 個）</h2>'
        + '<p class="lead" style="margin-top:0">'
        '大多<b>不用盒子（變數）</b>，也<b>不用數格子（座標）</b>。<br>'
        '只有最後的<b>按按計數器</b>會用到一個盒子，想先跳過也可以 👍</p>'
        + cards_for("easy")

        + f'<h2>🔥 想挑戰再玩（{n_main} 個）</h2>'
        + '<p class="lead" style="margin-top:0">'
        '這幾個會用到<b>變數</b>和<b>座標（x、y）</b>，比較難。<br>'
        '先把上面那幾個玩熟再來，不急 🙂</p>'
        + cards_for("main")

        + adult("入門區<b>前四個</b>的基本關<b>完全不用變數，也不用 x/y 座標</b>——"
                "這兩個概念對小一升小二是最大的門檻，所以先繞過去，"
                "讓他先嘗到「我做出一個遊戲」的成就感。<br>"
                "變數只出現在<b>加料關</b>（明講可以跳過），"
                "以及最後那個<b>按按計數器</b>——它是<b>刻意</b>拿來教變數的，"
                "等他自己說「我想記分數」再玩它，會好吸收很多。<br>"
                "下面三個是進階的，什麼時候做都可以，做不動就先放著。")

        + miss_html
        + '<div class="nav"><a class="btn ghost" href="index.html">← 回地圖</a>'
        '<span class="sp"></span>'
        + f'<a class="btn g" href="{GAMES[0]["id"]}.html">'
        + f'{GAMES[0]["em"]} {esc(GAMES[0]["title"])} →</a></div>'
    )
    open(os.path.join(REPO, "101.html"), "w").write(
        page("101", body, f"101 遊戲區：用積木做 {len(GAMES)} 個小遊戲", ' data-lesson="101"'))

# ---- ✌️ 猜拳機（入門：不用變數、不用座標、不用音名）----
def build_e1():

    body = (
        game_top("e1", "入門遊戲 · 第一個", "✌️ 猜拳機") +
        goal("✌️", "搖一搖，micro:bit 幫你出<b>石頭、剪刀或布</b>。") +

        '<p>這個遊戲<b>不用盒子（變數）</b>，也<b>不用數格子</b>。</p>'
        '<p>三張圖你自己畫，搖一搖就隨機出一張 🎲</p>'

        + stage("🎮", "基本關", "做完這 7 步，遊戲就<b>可以玩了</b>。")

        + step(1, "拉一頂「搖一搖」的帽子",
               find("event", "當姿勢 晃動 發生")
               + '<p>拖到空白的地方，<b>什麼都不用改</b>。</p>'
               + mcp(ts_gesture("Shake"))
               + look("畫面多了一頂紫紅色的帽子。")) +

        step(2, "先畫一個石頭",
             find("basic", "顯示指示燈", "（在<b>基本</b>抽屜，藍色的）")
             + '<p>拖進帽子裡，照下面這樣點格子：</p>'
             + leds(ROCK, "石頭 ✊")
             + mcp(ts_gesture("Shake", leds_ts(ROCK)))
             + look("<b>搖一搖</b>（假的那台按 SHAKE）→ 出現石頭 ✊")) +

        step(3, "拿出抽籤積木",
             find("math", "隨機取數 0 到 10")
             + '<p>先拖到<b>空白的地方</b>放著。</p>'
             '<p>把 <code>10</code> 改成 <code>2</code>——這樣它會抽出 <b>0、1、2</b> 三個數字之一。</p>'
             + mc("randint(0, 2)")
             + look("積木上寫著「隨機取數 <b>0</b> 到 <b>2</b>」。")) +

        step(4, "問它「抽到 0 嗎？」",
             find("logic", "如果 … 那麼 … 否則", "（要有<b>「否則」</b>的那塊）")
             + '<p>拖進帽子裡。條件用 <b>邏輯</b> 抽屜的 <b class="bname">=</b>，'
             '左邊塞<b>抽籤積木</b>、右邊打 <code>0</code>。</p>'
             '<p>再把<b>石頭</b>那塊搬進 <b>那麼</b> 裡面。</p>'
             + mc(ts_if("randint(0, 2) == 0", (leds_ts(ROCK),), ()))
             + look("搖一搖：<b>有時候</b>出石頭，有時候<b>什麼都沒有</b>。快好了 👇")) +

        step(5, "在「否則」裡再問一次",
             '<p>再拖<b>一塊</b>「如果…那麼…否則」，放進 <b>否則</b> 裡面。</p>'
             '<p>條件是<b>另一塊</b>抽籤積木（這次改成 <b>0 到 1</b>）<b class="bname">=</b> <code>0</code>。</p>'
             + mc(ts_if("randint(0, 1) == 0", (), ()))
             + look("架子搭好了，兩格還空空的。")
             + adult("為什麼要<b>再抽一次</b>、而且範圍是 0 到 1：<br>"
                     "第一次抽 0～2，抽中 0 的機率是 <b>1/3</b> → 石頭。<br>"
                     "剩下的 <b>2/3</b> 再抽 0～1，各一半 → 剪刀 <b>1/3</b>、布 <b>1/3</b>。<br>"
                     "三種剛好各 1/3，很公平。<br>"
                     "如果改成「否則如果 抽籤 0～2 = 1」再抽一次，機率就會跑掉——"
                     "因為那是<b>重新抽</b>，不是接續前面的結果。")) +

        step(6, "畫剪刀",
             '<p>拖一塊「顯示指示燈」放進<b>那麼</b>，照這樣點：</p>'
             + leds(SCISS, "剪刀 ✌️")
             + mc(leds_ts(SCISS))
             + look("搖一搖：石頭跟剪刀<b>輪流</b>出現了。最後一張 👇")) +

        step(7, "畫布",
             '<p>再拖一塊放進<b>否則</b>，這次<b>整片點滿</b>：</p>'
             + leds(PAPER, "布 🖐️")
             + mcp(ts_gesture("Shake", ts_if("randint(0, 2) == 0", (leds_ts(ROCK),),
                                           (ts_if("randint(0, 1) == 0", (leds_ts(SCISS),), (leds_ts(PAPER),)),))))
             + look("<b>可以玩了！</b> 搖一搖 → 石頭、剪刀、布<b>隨機出一個</b> ✌️")
             + adult("到這裡就是一個完整的遊戲了，可以先讓他跟你猜個十盤。<br>"
                     "他很可能會發現「怎麼一直出布」——那正好，"
                     "讓他數一數十次裡各出幾次，這是機率的第一課。")) +

        stage("🍬", "加料關", "一關一個小點子，<b>做幾關都可以</b>。")

        + step(8, "加料 ①：出拳前先「預備」",
               '<p>在「如果」的<b>上面</b>加兩塊：<b>顯示圖示</b>（挑一個你喜歡的）'
               '和 <b>暫停 500 毫秒</b>。</p>'
               + mc("basic.showIcon(IconNames.Surprised)\nbasic.pause(500)")
               + look("搖一搖 → 先閃一下，<b>才</b>出拳，比較有儀式感 🥁")
               + '<p class="usedhint">這一關多用到：<b>顯示圖示</b>、<b>暫停</b></p>') +

        step(9, "加料 ②：出拳的時候「叮」一聲",
             '<p>去 <b>音效</b> 抽屜，拿那塊<b>長長的英文積木</b>（第 8 課那塊）。</p>'
             '<p>放在「顯示圖示」的下面，<b>什麼都不用改</b>。</p>'
             + mc(tone_ts())
             + look("出拳前會「叮」一聲 🔔")
             + adult("這裡刻意不改音名——用預設的就好。"
                     "想換音的話，第 8 課教過：點選單用耳朵挑。")
             + '<p class="usedhint">這一關多用到：<b>play tone</b></p>') +

        step(10, "加料 ③：過幾秒自己擦掉",
             '<p>在帽子的<b>最下面</b>加 <b>暫停 3000 毫秒</b> 和 <b>清空畫面</b>。</p>'
             + mc("basic.pause(3000)\nbasic.clearScreen()")
             + look("出拳三秒後畫面<b>自己清乾淨</b>，準備下一局 🔄")
             + '<p class="usedhint">這一關多用到：<b>清空畫面</b></p>') +

        step(11, "加料 ④：想知道玩了幾次嗎？",
             note("📦 這一關會用到<b>變數</b>",
                  "變數就是第 4 課那個<b>記數字的小盒子</b>。<br>"
                  "覺得難就<b>直接跳過</b>——前面十步已經是一個完整的遊戲了 👍")
             + '<p>建立一個盒子叫 <code>n</code>，在 <b>「當啟動時」</b> 裡設為 <code>0</code>。</p>'
             '<p>帽子最上面加 <b>「變數 n 改變 1」</b>，最下面加 <b>「顯示數字 n」</b>。</p>'
             + mcp("let n = 0")
             + '<p>帽子<b>最上面</b>：</p>' + mc("n += 1")
             + '<p>帽子<b>最下面</b>：</p>' + mc("basic.showNumber(n)")
             + look("每搖一次，數字就<b>多 1</b> 🔢")
             + '<p class="usedhint">這一關多用到：<b>變數</b>、<b>顯示數字</b></p>') +

        tryit("把石頭、剪刀、布<b>換成你自己畫的圖</b>。",
              "跟家人玩十盤，數數看各出了幾次。") +

        uses_section("e1") +

        final("e1", [
            "我做出了一台會出拳的猜拳機",
            "我知道「抽籤」每次給的數字都不一定",
            "我會用「如果…那麼…否則」分出三條路",
        ]) + game_nav("e1")
    )
    write_game("e1", body, "入門遊戲：猜拳機")

# ---- ⚡ 反應王（入門：不用變數、不用座標、不用音名）----
def build_e2():

    body = (
        game_top("e2", "入門遊戲 · 第二個", "⚡ 反應王") +
        goal("⚡", "燈跑到<b>左邊按 A</b>、跑到<b>右邊按 B</b>。看你多快 👀") +

        '<p>這個遊戲也<b>不用盒子（變數）</b>，也<b>不用數格子</b>。</p>'
        + note("👆 玩法：看到燈就<b>按住不放</b>",
               "不是按一下就好，是<b>按著等它給你打勾</b>。<br>"
               "這樣比較好中，手指壓著就對了。") +

        stage("🎮", "基本關", "做完這 10 步，遊戲就<b>可以玩了</b>。")

        + step(1, "開機先說「GO」",
               '<p><b>「當啟動時」</b> 裡放一塊 <b>「顯示文字」</b>，打上 <code>GO</code>。</p>'
               + mcp('basic.showString("GO")')
               + look("開機時 <b>GO</b> 跑過畫面 🏁")) +

        step(2, "找到藍色的「重複無限次」",
             '<p>它<b>一開始就在畫面上</b>了，不用去抽屜找。</p>'
             + mcp(ts_forever())
             + look("找到那塊藍色的就打勾 ✅")) +

        step(3, "拿出抽籤積木",
             find("math", "隨機取數 0 到 10")
             + '<p>先放在空白處，把 <code>10</code> 改成 <code>1</code>。</p>'
             '<p>這樣它只會抽出 <b>0</b> 或 <b>1</b>——剛好一邊一個。</p>'
             + mc("randint(0, 1)")
             + look("積木上寫著「隨機取數 <b>0</b> 到 <b>1</b>」。")) +

        step(4, "決定燈要出現在哪一邊",
             find("logic", "如果 … 那麼 … 否則", "（要有<b>「否則」</b>的那塊）")
             + '<p>拖進「重複無限次」裡面。</p>'
             '<p>條件用 <b class="bname">=</b>：左邊塞<b>抽籤積木</b>、右邊打 <code>0</code>。</p>'
             + '<p>抽到 <b>0</b> 走「那麼」→ 左邊；抽到 <b>1</b> 走「否則」→ 右邊。</p>'
             + mcp(ts_forever(ts_if("randint(0, 1) == 0", (), ())))
             + look("架子搭好了，兩邊都還空空的。")) +

        step(5, "左邊亮起來",
             find("basic", "顯示指示燈")
             + '<p>放進 <b>那麼</b> 裡面，把<b>左邊兩排</b>點亮：</p>'
             + leds(LEFT, "左邊 ⬅️")
             + mc(leds_ts(LEFT))
             + look("燈<b>一直</b>在左邊閃，快到看不清楚。下一步修好 👇")) +

        step(6, "讓它停久一點",
             '<p>在「顯示指示燈」的下面加 <b>「暫停 800 毫秒」</b>。</p>'
             + mc(leds_ts(LEFT) + "\nbasic.pause(800)")
             + look("燈<b>停一下</b>才換，看得清楚了 👀")) +

        step(7, "認識新積木：「按鈕 A 被按下？」",
             find("event", "按鈕 A 被按下？", "（圓圓的那塊，在<b>輸入</b>抽屜）")
             + note("🤔 它跟帽子不一樣",
                    "<b>「當按鈕 A 被按下」</b>是<b>帽子</b>，你一按它就跳出來做事。<br>"
                    "<b>「按鈕 A 被按下？」</b>是<b>問句</b>，它只回答「<b>現在</b>有沒有在按」。")
             + '<p>先拖到空白處，下一步要用。</p>'
             + mc("input.buttonIsPressed(Button.A)")
             + look("認得這塊就打勾 ✅")) +

        step(8, "按對了打勾，沒按到打叉",
             '<p>在「暫停」的下面放一塊<b>有「否則」</b>的判斷，'
             '條件就是 <b>「按鈕 A 被按下？」</b>。</p>'
             '<p><b>那麼</b> 放<b>打勾</b>的圖，<b>否則</b> 放<b>打叉</b>的圖。</p>'
             + note("🔍 圖案在選單的哪裡",
                    "打勾那個選單上寫 <code>yes</code>，打叉寫 <code>no</code>。<br>"
                    "看圖挑就好，<b>不用管英文</b>。")
             + mc(ts_if("input.buttonIsPressed(Button.A)", ("basic.showIcon(IconNames.Yes)",), ("basic.showIcon(IconNames.No)",)))
             + look("燈在左邊時<b>按住 A</b> → 打勾 ✓ 沒按 → 打叉 ✗")) +

        step(9, "右邊照做一次",
             '<p><b>否則</b> 那一格做<b>一模一樣</b>的事，只是：</p>'
             '<p>圖案畫<b>右邊兩排</b>、按鈕改成 <b>B</b>。</p>'
             + leds(RIGHT, "右邊 ➡️")
             + mc(leds_ts(RIGHT) + "\nbasic.pause(800)\n" + ts_if("input.buttonIsPressed(Button.B)", ("basic.showIcon(IconNames.Yes)",), ("basic.showIcon(IconNames.No)",)))
             + look("燈<b>左右隨機</b>出現，按對的那顆就打勾 ⚡")
             + adult("這一格是把上面三步<b>照抄一遍</b>。<br>"
                     "在 MakeCode 裡可以在積木上<b>按右鍵 → 複製</b>，"
                     "整串一起複製過來再改，比重拖一次快很多。")) +

        step(10, "打完勾就擦掉，準備下一輪",
             '<p>在「重複無限次」的<b>最下面</b>（兩個分支的外面）加：'
             '<b>暫停 600 毫秒</b> 和 <b>清空畫面</b>。</p>'
             + mcp(ts_forever(ts_if("randint(0, 1) == 0",
                                   (leds_ts(LEFT), "basic.pause(800)", ts_if("input.buttonIsPressed(Button.A)", ("basic.showIcon(IconNames.Yes)",), ("basic.showIcon(IconNames.No)",))),
                                   (leds_ts(RIGHT), "basic.pause(800)", ts_if("input.buttonIsPressed(Button.B)", ("basic.showIcon(IconNames.Yes)",), ("basic.showIcon(IconNames.No)",)))),
                             "basic.pause(600)", "basic.clearScreen()"))
             + look("<b>可以玩了！</b> 打勾閃一下就換下一題 ⚡")
             + adult("到這裡就是完整的遊戲了。<br>"
                     "如果他老是打叉，把 <code>800</code> 調大一點（例如 1500），"
                     "先讓他有成功經驗，再慢慢調回來。")) +

        stage("🍬", "加料關", "一關一個小點子，<b>做幾關都可以</b>。")

        + step(11, "加料 ①：出現時間不固定，比較刺激",
               '<p>把最後那塊 <b>「暫停 600」</b> 的數字，換成一塊'
               '<b>抽籤積木</b>，範圍改成 <b>300 到 1500</b>。</p>'
               + mc("basic.pause(randint(300, 1500))")
               + look("下一題<b>什麼時候來不知道</b>，更緊張了 😆")
               + '<p class="usedhint">這一關多用到：<b>隨機取數</b>（放進別的積木裡）</p>') +

        step(12, "加料 ②：打勾配一聲「叮」",
             '<p>在<b>打勾</b>的圖下面，加一塊<b>音效抽屜那塊長長的英文積木</b>。</p>'
             '<p>音<b>不用改</b>。</p>'
             + mc("basic.showIcon(IconNames.Yes)" + "\n" + tone_ts())
             + look("按對就「叮」🔔 按錯沒聲音，手感差很多")
             + '<p class="usedhint">這一關多用到：<b>play tone</b></p>') +

        step(13, "加料 ③：搖一搖重新開始",
             '<p>拉一頂 <b>「當姿勢 晃動 發生」</b>，裡面放 <b>「顯示文字 GO」</b>。</p>'
             + mcp(ts_gesture("Shake", 'basic.showString("GO")'))
             + look("搖一搖 → 跑出 <b>GO</b>，重新來過 🔄")
             + '<p class="usedhint">這一關多用到：<b>當姿勢 晃動 發生</b></p>') +

        step(14, "加料 ④：想記分數嗎？",
             note("📦 這一關會用到<b>變數</b>",
                  "變數就是第 4 課那個<b>記數字的小盒子</b>。<br>"
                  "覺得難就<b>直接跳過</b>——前面十三步已經是完整的遊戲了 👍")
             + '<p>建立一個盒子叫 <code>score</code>，在 <b>「當啟動時」</b> 裡設為 <code>0</code>。</p>'
             '<p><b>兩個</b>「打勾」的下面都加 <b>「變數 score 改變 1」</b>。</p>'
             '<p>再把「搖一搖」那頂帽子裡加一塊 <b>「顯示數字 score」</b>。</p>'
             + mc("basic.showIcon(IconNames.Yes)" + "\nscore += 1")
             + mcp(ts_gesture("Shake", "basic.showNumber(score)", "score = 0", 'basic.showString("GO")'))
             + look("搖一搖 → 先看到<b>這局幾分</b>，再重新開始 🏆")
             + adult("這是變數第一次真的「有用」：不記下來就看不到分數。<br>"
                     "動機出來了再教概念，比第 4 課乾講「盒子」好吸收。")
             + '<p class="usedhint">這一關多用到：<b>變數</b>、<b>顯示數字</b></p>') +

        tryit("把 <code>800</code> 改小，變成超難模式。",
              "左右改成<b>上下</b>（燈畫在最上面一排／最下面一排）。") +

        uses_section("e2") +

        final("e2", [
            "我做出了一個考反應的遊戲",
            "我分得出「當按鈕被按下」（帽子）和「按鈕被按下？」（問句）",
            "我會用「抽籤」讓每次出現的位置都不一樣",
        ]) + game_nav("e2")
    )
    write_game("e2", body, "入門遊戲：反應王")

# ---- 🧭 歪歪指路（入門：不用變數、不用座標、沒有音樂）----
def build_e3():
    body = (
        game_top("e3", "入門遊戲 · 最好上手", "🧭 歪歪指路") +
        goal("🧭", "板子<b>歪哪邊</b>，箭頭就<b>指哪邊</b>。") +

        '<p><b>基本關只用兩種積木</b>，四步就能玩。</p>'
        '<p>不用盒子（變數）、不用數格子、也沒有聲音 🤫</p>'
        + tip("🔌 這個要<b>歪板子</b>才好玩",
              "做完記得<b>下載到真的板子</b>，拿在手上歪最直接。")

        + stage("🎮", "基本關", "做完這 4 步就能玩了。")

        + step(1, "拉一頂「姿勢」帽子",
               find("event", "當姿勢 晃動 發生")
               + '<p>拖到空白的地方，點 <b>晃動</b> 的選單，改成 <b>「左側偏低」</b>。</p>'
               + mcp(ts_gesture("TiltLeft"))
               + look("帽子上寫著「左側偏低」。")
               + adult("「左側偏低」就是<b>往左邊歪</b>。選單裡還有右側偏低、正面朝上、背面朝上。")) +

        step(2, "往左歪就指左邊",
             find("basic", "顯示箭頭", "（基本抽屜的<b>最後一塊</b>）")
             + '<p>拖進帽子裡，選單選 <b>西</b>——<b>西就是左邊</b>。</p>'
             + mcp(ts_gesture("TiltLeft", "basic.showArrow(ArrowNames.West)"))
             + look("把板子<b>往左歪</b> → 箭頭指左 ⬅️")) +

        step(3, "再做一頂：往右歪",
             '<p>做法<b>一模一樣</b>：再拉一頂帽子改成 <b>「右側偏低」</b>，'
             '裡面的箭頭選 <b>東</b>（東就是右邊）。</p>'
             + mcp(ts_gesture("TiltRight", "basic.showArrow(ArrowNames.East)"))
             + look("往右歪 → 箭頭指右 ➡️")) +

        step(4, "玩玩看",
             '<p>兩頂帽子都做好了，<b>左右歪一歪</b>試試。</p>'
             + look("<b>可以玩了！</b> 歪左指左、歪右指右 🧭")
             + adult("玩法建議：你喊「左！」「右！」，他要<b>在一秒內</b>歪對邊。<br>"
                     "喊快一點就變成反應遊戲，兩個人輪流當喊的人。")) +

        stage("🍬", "加料關", "一關一個小點子，做幾關都可以。")

        + step(5, "加料 ①：放平就收起來",
               find("basic", "清空畫面")
               + '<p>再拉一頂帽子改成 <b>「正面朝上」</b>，裡面放 <b>清空畫面</b>。</p>'
               + mcp(ts_gesture("ScreenUp", "basic.clearScreen()"))
               + look("板子<b>放平</b> → 箭頭不見了 ✨")
               + '<p class="usedhint">這一關多用到：<b>清空畫面</b></p>') +

        step(6, "加料 ②：換成自己畫的圖",
             find("basic", "顯示指示燈")
             + '<p>把帽子裡的「顯示箭頭」換成這塊，自己點一個往左的樣子。</p>'
             + leds(LEFT, "往左：左邊兩排")
             + mc(leds_ts(LEFT))
             + look("歪左邊 → 出現<b>你畫的</b>圖案 🎨")
             + '<p class="usedhint">這一關多用到：<b>顯示指示燈</b></p>') +

        step(7, "加料 ③：先拿一塊抽籤",
             find("math", "隨機取數 0 到 10")
             + '<p>先拖到<b>空白的地方</b>放著，把 <code>10</code> 改成 <code>1</code>。</p>'
             + mc("randint(0, 1)")
             + look("積木上寫著「隨機取數 <b>0</b> 到 <b>1</b>」。")) +

        step(8, "加料 ④：搖一搖變尋寶羅盤",
             find("logic", "如果 … 那麼 … 否則", "（要有<b>「否則」</b>的那塊）")
             + find("logic", "=")
             + '<p>再拉一頂 <b>「晃動」</b> 的帽子，裡面放<b>如果…否則</b>。</p>'
             '<p>條件左邊塞<b>剛剛那塊抽籤</b>、右邊打 <code>0</code>；'
             '<b>那麼</b>放箭頭 <b>西</b>、<b>否則</b>放箭頭 <b>東</b>。</p>'
             + mcp(ts_gesture("Shake", ts_if("randint(0, 1) == 0",
                                             ("basic.showArrow(ArrowNames.West)",),
                                             ("basic.showArrow(ArrowNames.East)",))))
             + look("搖一搖 → 它<b>隨便指一邊</b>，假裝寶藏在那裡 🗺️")
             + note("🤔 搖完把板子放平，箭頭就不見了？",
                    "那是<b>加料①</b>在做事（正面朝上就清空），<b>不是壞掉</b>。<br>"
                    "想讓箭頭留著，就把「正面朝上」那頂帽子先拔掉。")
             + '<p class="usedhint">這一關多用到：<b>隨機取數</b>、<b>如果…否則</b>、<b>=</b></p>') +

        tryit("跟家人玩「喊左喊右」，看誰歪錯邊。",
              "把箭頭換成你自己畫的圖案。") +

        uses_section("e3") +

        final("e3", [
            "我會把「當姿勢」的選單改成左側偏低、右側偏低",
            "我知道西是左邊、東是右邊",
            "我做出了一個會指路的板子",
        ]) + game_nav("e3")
    )
    write_game("e3", body, "入門遊戲：歪歪指路")


# ---- 💡 小夜燈（入門：不用變數、不用座標、沒有音樂）----
def build_e4():
    body = (
        game_top("e4", "入門遊戲 · 會感覺的板子", "💡 小夜燈") +
        goal("💡", "天一黑它<b>自己亮</b>，變亮又<b>自己熄掉</b>。") +

        '<p>這次板子會<b>自己感覺</b>四周亮不亮 👀</p>'
        '<p>不用盒子（變數）、不用數格子、也沒有聲音。</p>'
        + tip("🔌 這個要<b>用手蓋住</b>板子",
              "做完記得<b>下載到真的板子</b>，用手蓋住才試得出來。")

        + stage("🎮", "基本關", "做完這 5 步就能玩了。")

        + step(1, "先拿一個「一直做」的架子",
               find("basic", "重複無限次")
               + '<p>它跟「當啟動時」一樣，一開始就在畫面上。</p>'
               + mcp(ts_forever())
               + look("畫面上有一個 C 形的大架子。")
               + adult("要用「重複無限次」是因為它得<b>一直盯著</b>亮度。"
                       "放進「當啟動時」只會看一次就結束。")) +

        step(2, "放一個岔路口進去",
             find("logic", "如果 … 那麼 … 否則", "（要有<b>「否則」</b>的那塊）")
             + '<p>拖進「重複無限次」裡面。</p>'
             + mcp(ts_forever(ts_if("true", (), ())))
             + look("架子裡多了一個岔路口，兩格都還空空的。")) +

        step(3, "問它「現在很暗嗎？」",
             find("logic", "<", "（念做「小於」）")
             + '<p>把 <b class="bname">&lt;</b> 拖進六角形的洞裡。</p>'
             + find("event", "光線感測值", "（<b>0</b> 是全黑，<b>255</b> 是很亮）")
             + '<p>左邊塞<b>光線感測值</b>，右邊打 <code>50</code>。</p>'
             + mc("input.lightLevel() < 50")
             + look("條件看起來像「光線感測值 ＜ 50」。")
             + adult("50 只是個起點。教室很亮的話可以調大一點（例如 100），"
                     "讓他<b>自己試</b>哪個數字最好用——這比背數字有用。")) +

        step(4, "暗的時候亮起來",
             find("basic", "顯示圖示")
             + '<p>拖進 <b>那麼</b> 裡面，挑一個你喜歡的圖。</p>'
             + mc("basic.showIcon(IconNames.Heart)")
             + look("用手<b>蓋住</b>板子 → 圖案亮起來 ❤️")) +

        step(5, "亮的時候熄掉",
             find("basic", "清空畫面")
             + '<p>拖進 <b>否則</b> 裡面。</p>'
             + mcp(ts_forever(ts_if("input.lightLevel() < 50",
                                    ("basic.showIcon(IconNames.Heart)",),
                                    ("basic.clearScreen()",))))
             + look("<b>可以玩了！</b> 手蓋住就亮、手拿開就暗 💡")) +

        stage("🍬", "加料關", "一關一個小點子，做幾關都可以。")

        + step(6, "加料 ①：現在到底多亮？",
               find("basic", "顯示數字")
               + note("🔧 這一關要先把「如果」<b>拉開</b>",
                      "把整塊 <b>如果…否則</b> 拖到<b>旁邊空白處</b>放著（<b>先不要刪掉</b>），"
                      "「重複無限次」裡<b>只放</b>一塊「顯示數字」，白框框塞<b>光線感測值</b>。<br>"
                      "量完再把「如果」放回去。")
               + mcp(ts_forever("basic.showNumber(input.lightLevel())"))
               + look("數字<b>一直跑</b>——手慢慢蓋上去，<b>數字會變小</b> 🔢")
               + adult("為什麼要先把「如果」拉開：不拉開的話，蓋住時走的是「那麼」那條路、"
                       "只會看到圖案，<b>根本看不到數字</b>，門檻就量不出來。<br>"
                       "讓他記下「蓋住」和「沒蓋住」大概各是多少，中間那個數就是該填進「＜」的值。")
               + '<p class="usedhint">這一關多用到：<b>顯示數字</b>、<b>光線感測值</b></p>') +

        step(7, "加料 ②：換成自己畫的圖",
             find("basic", "顯示指示燈")
             + '<p>把「顯示圖示」換成這塊，自己點一張小夜燈的圖。</p>'
             + mc(leds_ts(HEART))
             + look("天黑時亮出<b>你畫的</b>圖案 🎨")
             + '<p class="usedhint">這一關多用到：<b>顯示指示燈</b></p>') +

        step(8, "加料 ③：晚上不要太刺眼",
             find("led", "燈光 亮度設為 255", more=True)
             + '<p>放進 <b>「當啟動時」</b> 裡面，數字改成 <code>64</code>。</p>'
             + mcp("led.setBrightness(64)")
             + note("🎩 為什麼不能放在「重複無限次」上面",
                    "「重複無限次」是<b>帽子</b>——上面<b>沒有缺口</b>，接不了東西。<br>"
                    "只要設定一次就好的事，都放進「當啟動時」。")
             + look("亮起來<b>柔和多了</b>，適合放床頭 🌙")
             + '<p class="usedhint">這一關多用到：<b>燈光 亮度設為</b></p>') +

        tryit("把它放進鞋盒裡，開關燈看看反應。",
              "找出<b>你家</b>最適合的那個數字，把 50 換掉。") +

        uses_section("e4") +

        final("e4", [
            "我做出了一個會自己感覺亮暗的小夜燈",
            "我知道「光線感測值」會給我一個數字",
            "我會用「＜」問「是不是比較小」",
        ]) + game_nav("e4")
    )
    write_game("e4", body, "入門遊戲：小夜燈")


# ---- 🔢 按按計數器（入門：只用一個變數、沒有音樂）----
def build_e5():
    body = (
        game_top("e5", "入門遊戲 · 用一個盒子記分", "🔢 按按計數器") +
        goal("🔢", "按一下<b>加一</b>，幫你數東西。") +

        '<p>這個遊戲會用到<b>一個盒子（變數）</b>——就是那個<b>記數字的小盒子</b>。</p>'
        '<p>只用一個，慢慢來就會了 👍</p>'

        + stage("🎮", "基本關", "做完這 5 步就能玩了。")

        + step(1, "先做一個盒子",
               '<div class="find">' + dot("var") +
               '去 <b>變數</b> 抽屜（深紅色的），按 <b>「建立一個變數…」</b></div>'
               + '<p>名字打 <code>n</code>（一個英文字母就好，好打又好認）。</p>'
               + look("變數抽屜裡多出了 <code>n</code> 的積木。")
               + adult("名字用英文 <code>n</code> 是刻意的——打中文要切注音，會卡住他。")) +

        step(2, "開機先歸零",
             '<p>在 <b>「當啟動時」</b> 裡放 <b>「變數 n 設為 0」</b>。</p>'
             + mcp("let n = 0")
             + look("畫面沒變化——這一步是在做準備，正常 👍")) +

        step(3, "按 A 就加一",
             find("event", "當按鈕 A 被按下")
             + '<p>拖到空白處，裡面放 <b>「變數 n 改變 1」</b>。</p>'
             + mcp(ts_button("A", "n += 1"))
             + look("按 A 還沒反應，因為還沒叫它秀出來。")) +

        step(4, "把數字秀出來",
             find("basic", "顯示數字")
             + '<p>放在「變數 n 改變 1」的<b>下面</b>，白框框塞<b>圓圓的 n</b>。</p>'
             + mcp(ts_button("A", "n += 1", "basic.showNumber(n)"))
             + look("<b>可以玩了！</b> 按 A → 1、2、3⋯⋯它記住了 🔢")) +

        step(5, "玩玩看",
             '<p>拿它去數點東西：數樓梯、數跳繩、數家裡有幾雙鞋。</p>'
             + look("數字一直往上加，不會自己忘記")
             + adult("這就是變數最好懂的用法：<b>它記得上一次的數字</b>。<br>"
                     "他如果問「為什麼不是一直 1」，就是抓到重點了——"
                     "「改變 1」是<b>在原本的數字上加</b>，不是設成 1。")) +

        stage("🍬", "加料關", "一關一個小點子，做幾關都可以。")

        + step(6, "加料 ①：按 B 重來",
               '<p>再拉一頂 <b>B</b> 的帽子，裡面放 <b>「變數 n 設為 0」</b>和<b>顯示數字 n</b>。</p>'
               + mcp(ts_button("B", "n = 0", "basic.showNumber(n)"))
               + look("按 B → 變回 <b>0</b>，可以重新數 🔄")
               + '<p class="usedhint">這一關多用到：<b>變數 n 設為</b></p>') +

        step(7, "加料 ②：數到 10 放煙火",
             find("logic", "如果 … 那麼", "（這次要<b>沒有</b>「否則」的那塊）")
             + '<p>放在「顯示數字」的下面，條件是 <b>n</b> <b class="bname">=</b> <code>10</code>，'
             '裡面放一個<b>笑臉</b>。</p>'
             + mc(ts_if("n == 10", ("basic.showIcon(IconNames.Happy)",)))
             + look("數到 <b>10</b> 的時候會跳出笑臉 🎉")
             + '<p class="usedhint">這一關多用到：<b>如果…那麼</b>、<b>=</b></p>') +

        step(8, "加料 ③：搖一搖也能重來",
             find("event", "當姿勢 晃動 發生")
             + '<p>一頂「晃動」帽子，裡面跟按 B 做一樣的事。</p>'
             + mcp(ts_gesture("Shake", "n = 0", "basic.showNumber(n)"))
             + look("搖一搖 → 歸零，兩種重來方式都可以 🤾")
             + '<p class="usedhint">這一關多用到：<b>當姿勢 晃動 發生</b></p>') +

        tryit("用它數你家有幾雙鞋。",
              "把「數到 10」改成你想要的數字。") +

        uses_section("e5") +

        final("e5", [
            "我做出了一個會記住數字的計數器",
            "我知道「改變 1」是在原本的數字上加",
            "我會用「設為 0」讓它重來",
        ]) + game_nav("e5")
    )
    write_game("e5", body, "入門遊戲：按按計數器")


# ---- ⭐ 接星星 ----
def build_g1():

    body = (
        game_top("g1", "101 遊戲 · 第一個", "⭐ 接星星") +
        goal("⭐", "星星從上面掉下來，你在<b>最下面一排</b>左右跑，把它<b>接住</b>。") +

        '<p>畫面最下面那一排是<b>你</b>。</p>'
        '<p>上面掉下來的是<b>星星</b>。</p>'
        '<p>接到 → 加分 ＋「叮」；漏接 → 少一條命 ＋「嗚」。</p>'

        + stage("🎮", "基本關", "做完這 10 步，遊戲就<b>可以玩了</b>。")

        + step(1, "做一個盒子記住你在哪",
               '<p>去 <b>變數</b> 抽屜，建立一個盒子叫 <code>px</code>。</p>'
               '<p>它記的是「你在<b>左右第幾個</b>」。</p>'
               + look("抽屜裡多出寫著 <code>px</code> 的積木。")) +

        step(2, "開機時站在正中間",
             '<p><b>「當啟動時」</b> 裡放 <b>「變數 px 設為 2」</b>。</p>'
             + mcp("let px = 2")
             + look("畫面沒變化，是正常的 👍")) +

        step(3, "把你畫出來",
             '<p><b>「重複無限次」</b> 裡放兩塊：先 <b>「清空畫面」</b>，'
             '再 <b>「點亮 x y」</b>。</p>'
             '<p>x 的框框塞圓圓的 <code>px</code>，y 打 <code>4</code>（最下面那排）。</p>'
             + mcp(ts_forever("basic.clearScreen()", "led.plot(px, 4)"))
             + look("<b>最下面</b>中間有一顆燈亮著，就是你 🔆")
             + leds("....." "\n" "....." "\n" "....." "\n" "....." "\n" "..#..", "這就是你")) +

        step(4, "按 A 往左走",
             '<p>拉一頂 <b>「當按鈕 A 被按下」</b>，裡面放 '
             '<b>「變數 px 改變 -1」</b>。</p>'
             + mcp(ts_button("A", "px += -1"))
             + look("點 A → 那顆燈往<b>左</b>移一格 ⬅️")) +

        step(5, "按 B 往右走",
             '<p>做法一樣，按鈕改成 <b>B</b>，數字改成 <code>1</code>。</p>'
             + mcp(ts_button("B", "px += 1"))
             + look("A 往左、B 往右。但一直按會<b>跑出畫面</b> 😅 下一步修好 👇")) +

        step(6, "別讓自己跑出去",
             '<p>在 <b>「重複無限次」</b> 的<b>最上面</b>加兩塊 <b>「如果…那麼」</b>'
             '（<b>沒有</b>「否則」的那塊）。</p>'
             + find("logic", "<", "（第二塊要點選單改成 <b>&gt;</b>）")
             + mcp(ts_forever(ts_if("px < 0", ("px = 0",)), ts_if("px > 4", ("px = 4",))))
             + look("走到<b>邊邊就停住</b>，不會再不見了 ✋")
             + adult("<code>&lt;</code> 和 <code>&gt;</code> 是<b>同一塊</b>積木，"
                     "點積木上的符號用選單換。孩子常以為要找兩塊不同的。")) +

        step(7, "做星星的兩個盒子",
             '<p>再建立兩個盒子：<code>sx</code>（星星在左右第幾個）、'
             '<code>sy</code>（星星掉到第幾排）。</p>'
             '<p>在 <b>「當啟動時」</b> 裡設定：<code>sy</code> 設為 <code>0</code>，'
             '<code>sx</code> 設為 <b>隨機取數 0 到 4</b>。</p>'
             + mcp("let px = 2\nlet sy = 0\nlet sx = randint(0, 4)")
             + look("還是只看得到你自己。下一步星星才會出現 👇")) +

        step(8, "把星星畫出來，讓它掉下來",
             '<p>在「重複無限次」裡，<b>你的下面</b>再加三塊：</p>'
             + mcp(ts_forever("led.plot(px, 4)", "led.plot(sx, sy)", "basic.pause(400)", "sy += 1"))
             + look("星星從<b>最上面</b>一格一格<b>往下掉</b> ⭐ 掉出去就不見了。")) +

        step(9, "接到了嗎？",
             '<p>在「sy 改變 1」的<b>下面</b>加一塊 <b>「如果…那麼」</b>，'
             '條件是 <b>sy &gt; 4</b>（星星掉出去了，該算帳）。</p>'
             '<p>裡面再放一塊<b>有「否則」</b>的，條件是 <b>sx = px</b>。</p>'
             + mc(ts_if("sy > 4", (ts_if("sx == px", (), ()),)))
             + look("架子搭好了，還沒放東西進去。")) +

        step(10, "接到加分，漏接扣命",
             '<p>先再建立兩個盒子：<code>score</code>（分數）和 <code>life</code>（命）。</p>'
             '<p>在「當啟動時」裡 <code>score</code> 設為 <code>0</code>、'
             '<code>life</code> 設為 <code>3</code>。</p>'
             '<p>然後把兩條路填滿：</p>'
             + mc(ts_if("sy > 4", (ts_if("sx == px", ("score += 1", tone_ts("高音 C", "1/4 拍")),
                                              ("life += -1", tone_ts("低音 C", "1/4 拍"))),
                                      "sy = 0", "sx = randint(0, 4)")))
             + note("⚠️ 最後兩塊要放在<b>外面</b>",
                    "「sy 設為 0」和「sx 設為 隨機」要放在<b>「如果 sy &gt; 4」的裡面</b>、"
                    "但在<b>「否則」的外面</b>——不管接到沒接到，都要放一顆新星星。")
             + look("<b>可以玩了！</b> 接到「叮」⭐ 漏接「嗚」😵")
             + adult("到這裡就是一個完整的遊戲了，可以先停在這裡讓他玩個過癮。<br>"
                     "後面的加料關是「還想加什麼」才做，做幾關都可以。")) +

        stage("🍬", "加料關", "一關一個小點子，<b>做幾關都可以</b>，隨時停下來都算完成。")

        + step(11, "加料 ①：看得到分數",
               '<p>拉一頂 <b>「當姿勢 晃動 發生」</b>，裡面放 '
               '<b>「顯示數字 score」</b>。</p>'
               + mcp(ts_gesture("Shake", "basic.showNumber(score)"))
               + look("<b>搖一搖</b> → 跳出現在幾分 🔢")
               + '<p class="usedhint">這一關多用到：<b>當姿勢 晃動 發生</b>、<b>顯示數字</b></p>') +

        step(12, "加料 ②：沒命就結束",
             '<p>在「重複無限次」<b>最下面</b>加一塊 <b>「如果 life &lt; 1 那麼」</b>。</p>'
             '<p>裡面放<b>哭臉</b>、<b>顯示數字 score</b>，再放一塊 '
             '<b>「暫停 2000 毫秒」</b>。</p>'
             + mc(ts_if("life < 1", ("basic.showIcon(IconNames.Sad)", "basic.showNumber(score)", "basic.pause(2000)")))
             + look("三條命用完 → 哭臉 ＋ 你的分數 😢")
             + '<p class="usedhint">這一關多用到：<b>顯示圖示</b></p>') +

        step(13, "加料 ③：開場說「GO」",
             '<p>在 <b>「當啟動時」</b> 的<b>最上面</b>加一塊 <b>「顯示文字」</b>，'
             '打上 <code>GO</code>。</p>'
             + mcp('basic.showString("GO")')
             + look("開機先跑過 <b>GO</b>，再開始掉星星 🏁")
             + '<p class="usedhint">這一關多用到：<b>顯示文字</b></p>') +

        step(14, "加料 ④：開場來個掃描動畫",
             '<p>在 <code>GO</code> 的下面加一塊 '
             '<b>「計次 index 從 0 到 4 執行」</b>（<b>迴圈</b>抽屜）。</p>'
             '<p>裡面放 <b>「點亮 x index y 2」</b> 和 <b>「暫停 100 毫秒」</b>。</p>'
             + mc("for (let index = 0; index <= 4; index++) {\n    led.plot(index, 2)\n    basic.pause(100)\n}")
             + look("開機時中間那排燈<b>一顆一顆亮過去</b> ➡️")
             + adult("「計次」就是「從 0 數到 4，每數一次做一遍」。"
                     "它跟第 5 課的「重複 N 次」差別是：計次<b>知道自己數到幾</b>，"
                     "那個數字就放在 <code>index</code> 裡，可以直接拿來用。")
             + '<p class="usedhint">這一關多用到：<b>計次 index 從 0 到 4 執行</b></p>') +

        step(15, "加料 ⑤：畫一張自己的開場圖",
             '<p>在掃描動畫下面加一塊 <b>「顯示指示燈」</b>，點格子畫一顆星星。</p>'
             + mc(leds_ts(STAR))
             + leds(STAR, "照這樣點")
             + look("開機：星星圖 → 掃描 → GO → 開始玩 ✨")
             + '<p class="usedhint">這一關多用到：<b>顯示指示燈</b></p>') +

        step(16, "加料 ⑥：星星在哪邊？給個提示",
             '<p>覺得太難的話，讓它先<b>用箭頭告訴你</b>星星在左邊還右邊。</p>'
             '<p>在「重複無限次」裡加 <b>「如果 sx &lt; px 那麼」</b> → '
             '<b>顯示箭頭</b> 選<b>西</b>（左）；<b>否則</b> → 選<b>東</b>（右）。</p>'
             + mc(ts_if("sx < px", ("basic.showArrow(ArrowNames.West)",), ("basic.showArrow(ArrowNames.East)",)))
             + note("🧭 箭頭用的是<b>方位</b>", "<b>西</b> 是左邊、<b>東</b> 是右邊。")
             + look("箭頭一直指著星星的方向 🧭（會蓋住畫面，玩過癮就可以拿掉）")
             + '<p class="usedhint">這一關多用到：<b>顯示箭頭</b></p>') +

        step(17, "加料 ⑦：越玩越快",
             '<p>把 <b>「暫停 400 毫秒」</b> 裡的 <code>400</code> 換成一個<b>算式</b>：</p>'
             '<p>去 <b>數學</b> 抽屜拿 <b>減法</b> 和 <b>乘法</b>，拼成 '
             '<b>400 - score × 20</b>。</p>'
             + mc("basic.pause(400 - score * 20)")
             + look("分數越高，星星掉得<b>越快</b> 🔥")
             + adult("分數很高時這個算式會變成負數，micro:bit 會當成 0（全速）。"
                     "對玩起來沒問題，但如果他問「為什麼不會更快了」，這就是答案。")
             + '<p class="usedhint">這一關多用到：<b>減法</b>、<b>乘法</b></p>') +

        step(18, "加料 ⑧：蓋住就變慢動作",
             '<p>用 <b>光線感測值</b> 做一個「作弊鍵」：手一蓋住板子，星星就掉得慢。</p>'
             '<p>在「重複無限次」裡加 <b>「如果 光線感測值 &lt; 50 那麼」</b> → '
             '<b>暫停 300 毫秒</b>。</p>'
             + mc(ts_if("input.lightLevel() < 50", ("basic.pause(300)",)))
             + look("用手<b>蓋住</b>板子 → 星星慢下來 🐢 放開 → 恢復。")
             + '<p class="usedhint">這一關多用到：<b>光線感測值</b></p>') +

        step(19, "加料 ⑨：破 10 分放煙火",
             '<p>在「接到了」那一條路裡，加 <b>「如果 score = 10 那麼」</b>。</p>'
             '<p>裡面放 <b>「重複 5 次 執行」</b>，'
             '裡面再放<b>笑臉</b>、<b>暫停 100</b>、<b>清空畫面</b>、<b>暫停 100</b>。</p>'
             + mc(ts_if("score == 10", (ts_repeat(5, "basic.showIcon(IconNames.Happy)", "basic.pause(100)",
                                         "basic.clearScreen()", "basic.pause(100)"),)))
             + look("接到第 10 顆星星 → 笑臉<b>閃五下</b>慶祝 🎉")
             + '<p class="usedhint">這一關多用到：<b>重複 N 次 執行</b></p>') +

        tryit("把 <code>life</code> 從 <b>3</b> 改成 <b>1</b>，變成超難模式。",
              "把星星改成<b>兩顆</b>（再做一組 <code>sx2</code>、<code>sy2</code>）。") +

        uses_section("g1") +

        final("g1", [
            "我做出了一個真的能玩的遊戲",
            "我知道 px、sx、sy 各自記住什麼",
            "我會用「如果…那麼…否則」判斷接到沒接到",
        ]) + game_nav("g1")
    )
    write_game("g1", body, "101 遊戲：接星星")

# ---- 🔨 打地鼠 ----
def build_g2():
    body = (
        game_top("g2", "101 遊戲 · 第二個", "🔨 打地鼠") +
        goal("🔨", "地鼠隨機冒出來。在<b>左邊</b>就按 <b>A</b>，在<b>右邊</b>就按 <b>B</b>。") +

        '<p>這個遊戲跟接星星<b>寫法不一樣</b>。</p>'
        '<p>接星星是「一直畫、一直動」；打地鼠是「<b>等你按</b>，時間到就算了」。</p>'

        + stage("🎮", "基本關", "做完這 8 步，遊戲就<b>可以玩了</b>。")

        + step(1, "做地鼠的盒子",
               '<p>建立兩個盒子：<code>mx</code>（地鼠在左右第幾個）、'
               '<code>score</code>（分數）。</p>'
               '<p>在 <b>「當啟動時」</b> 裡把 <code>score</code> 設為 <code>0</code>。</p>'
               + look("抽屜裡多出 <code>mx</code> 和 <code>score</code>。")) +

        step(2, "讓地鼠隨機冒出來",
             '<p>在 <b>「重複無限次」</b> 裡放：<b>清空畫面</b>，'
             '再把 <code>mx</code> 設為 <b>隨機取數 0 到 4</b>。</p>'
             + mcp(ts_forever("basic.clearScreen()", "mx = randint(0, 4)"))
             + look("畫面還是黑的——盒子換了數字，但還沒畫出來。")) +

        step(3, "把地鼠點亮",
             find("led", "點亮 x 0 y 0")
             + '<p>x 塞圓圓的 <code>mx</code>，y 打 <code>2</code>（中間那排）。</p>'
             + mc("led.plot(mx, 2)")
             + look("中間那排<b>一直有一顆燈在亂跳</b> 🐹")) +

        step(4, "讓它停久一點",
             '<p>下面加一塊 <b>「暫停 800 毫秒」</b>，給你時間反應。</p>'
             + mc("basic.pause(800)")
             + look("地鼠<b>停一下</b>才換位置，看得清楚了 👀")) +

        step(5, "問問看你有沒有在按 A",
             find("event", "按鈕 A 被按下？", "（圓圓的那塊，在<b>輸入</b>抽屜）")
             + note("🤔 這塊跟帽子不一樣",
                    "<b>「當按鈕 A 被按下」</b>是帽子，你一按它就跳出來做事。<br>"
                    "<b>「按鈕 A 被按下？」</b>是<b>問句</b>，它只回答「現在有沒有在按」。")
             + '<p>先拖到空白處放著，下一步要用。</p>'
             + mc("input.buttonIsPressed(Button.A)")
             + look("認得這塊就打勾 ✅")
             + adult("這是這個遊戲的重點：<b>事件</b>（等你按）和<b>詢問</b>（現在按著嗎）"
                     "是兩種不同的做法。<br>"
                     "打地鼠要在「地鼠出現的那段時間內」檢查，所以用問句比較順。")) +

        step(6, "地鼠在左邊還是右邊？",
             '<p>在「暫停」<b>上面</b>加一塊<b>有「否則」</b>的判斷，'
             '條件是 <b>mx &lt; 2</b>（左半邊）。</p>'
             + '<p>「那麼」＝地鼠在<b>左邊</b> → 要按 A；「否則」＝地鼠在<b>右邊</b> → 要按 B。</p>'
             + mc(ts_if("mx < 2", (), ()))
             + look("架子搭好了，還沒放東西。")) +

        step(7, "按對了就加分",
             '<p><b>那麼</b>（左邊）裡面放 <b>「如果 按鈕 A 被按下？ 那麼」</b> → '
             '<code>score</code> 改變 1 ＋ 一個<b>高音</b>。</p>'
             '<p><b>否則</b>（右邊）一樣，但改成 <b>按鈕 B 被按下？</b>。</p>'
             + mc(ts_if("mx < 2", (ts_if("input.buttonIsPressed(Button.A)", ("score += 1", tone_ts("高音 C", "1/4 拍"))),),
                                (ts_if("input.buttonIsPressed(Button.B)", ("score += 1", tone_ts("高音 C", "1/4 拍"))),)))
             + note("👆 要<b>按著不放</b>",
                    "地鼠出現的<b>那一瞬間</b>要正在按著，它才數得到。<br>"
                    "所以玩的時候手指<b>壓著</b>比較好中。")
             + look("<b>可以玩了！</b> 按對 → 「叮」🔨")) +

        step(8, "看分數",
             '<p>在「重複無限次」<b>最下面</b>加一塊 <b>「顯示數字 score」</b>，'
             '再加 <b>「暫停 300 毫秒」</b>。</p>'
             + mc("basic.showNumber(score)\nbasic.pause(300)")
             + look("每打完一隻，畫面會<b>閃一下分數</b> 🔢")
             + adult("到這裡遊戲就完整了。後面的加料關可做可不做。")) +

        stage("🍬", "加料關", "一關一個小點子，<b>做幾關都可以</b>。")

        + step(9, "加料 ①：地鼠會閃，比較好認",
               find("led", "點的狀態切換 x 0 y 0")
               + '<p>用它做「亮 → 暗 → 亮」，地鼠就會<b>閃</b>。</p>'
               '<p>在「點亮」下面放：<b>暫停 200</b>、<b>點的狀態切換 x mx y 2</b>、'
               '<b>暫停 200</b>、再一塊<b>點的狀態切換</b>。</p>'
               + mc("led.plot(mx, 2)\nbasic.pause(200)\nled.toggle(mx, 2)\nbasic.pause(200)\nled.toggle(mx, 2)")
               + look("地鼠會<b>一閃一閃</b> ✨")
               + '<p class="usedhint">這一關多用到：<b>點的狀態切換 x y</b></p>') +

        step(10, "加料 ②：打完就把它熄掉",
             find("led", "不點亮 x 0 y 0")
             + '<p>在「按對了加分」的裡面，加一塊 <b>「不點亮 x mx y 2」</b>。</p>'
             + mc("led.unplot(mx, 2)")
             + look("打中的<b>那一瞬間</b>地鼠就消失了，手感好很多 🔨")
             + '<p class="usedhint">這一關多用到：<b>不點亮 x y</b></p>') +

        step(11, "加料 ③：沒按到就「嗚」一聲",
             '<p>給「如果 按鈕 A 被按下？」加上 <b>否則</b>，裡面放一個<b>低音</b>。</p>'
             '<p>再放一塊 <b>「rest for 1/4 拍」</b>（音效抽屜），讓聲音之間有空隙。</p>'
             + mc(ts_if("input.buttonIsPressed(Button.A)", ("score += 1",),
                          (tone_ts("低音 C", "1/4 拍"), "music.rest(music.beat(BeatFraction.Quarter))")))
             + look("沒打到會「嗚」一聲，知道自己漏掉了 😵")
             + '<p class="usedhint">這一關多用到：<b>rest for</b></p>') +

        step(12, "加料 ④：兩顆都沒按才算漏",
             '<p>用 <b>「或」</b>（邏輯抽屜）把兩個問句串起來：</p>'
             '<p><b>「如果 (按鈕 A 被按下？ 或 按鈕 B 被按下？) 那麼」</b> → '
             '表示「你有在按其中一顆」。</p>'
             + '<p>成立＝你<b>有在按</b>（不管哪一顆）。</p>'
             + mc(ts_if("input.buttonIsPressed(Button.A) || input.buttonIsPressed(Button.B)", ()))
             + tip("🔀 「或」是什麼", "<b>兩邊只要有一邊成立</b>，整句就成立。")
             + look("看得懂就打勾 ✅")
             + '<p class="usedhint">這一關多用到：<b>或</b></p>') +

        step(13, "加料 ⑤：換一種迴圈寫法",
             find("loop", "重複 判斷 false 執行")
             + '<p>把 <b>false</b> 換成 <b>true</b>（邏輯抽屜那塊）。</p>'
             + note("😲 這樣就跟「重複無限次」一樣了",
                    "<b>「重複 判斷 true 執行」</b>＝ 只要條件成立就一直做，"
                    "而 <code>true</code> 永遠成立，所以它<b>永遠不會停</b>。")
             + '<p>放進去的積木，會跟「重複無限次」一樣<b>一直做</b>。</p>'
             + mc("while (true) {\n\n}")
             + look("看得懂就打勾 ✅（不用真的換掉，知道有這種寫法就好）")
             + adult("之後要做「命還沒用完就一直玩」這種條件迴圈，用的就是這塊。"
                     "「躲石頭」那個遊戲會真的派上用場。")
             + '<p class="usedhint">這一關多用到：<b>重複 判斷 執行</b>、<b>true</b></p>') +

        step(14, "加料 ⑥：碰金色的孔加分",
             find("event", "當引腳 P0 被按下", "（<b>輸入</b>抽屜）")
             + '<p>拉出來，裡面放 <b>「變數 score 改變 5」</b>。</p>'
             '<p>手捏著 <b>GND</b>，另一手碰 <b>P0</b> → 偷偷加 5 分 😈</p>'
             + mcp(ts_pin("P0", "score += 5"))
             + look("碰一下金色的孔 → 分數<b>跳 5 分</b> 🪙")
             + '<p class="usedhint">這一關多用到：<b>當引腳 P0 被按下</b></p>') +

        step(15, "加料 ⑦：按著金色孔才算數",
             find("event", "引腳 P0 被按下？", "（圓圓的問句）")
             + '<p>跟「按鈕 A 被按下？」一樣是<b>問句</b>。</p>'
             '<p>試試看：<b>「如果 引腳 P0 被按下？ 那麼」</b> → '
             '用 <b>加法</b> 把分數變兩倍：<code>score</code> 設為 <b>score + score</b>。</p>'
             + mc(ts_if("input.pinIsPressed(TouchPin.P0)", ("score = score + score",)))
             + look("按著金孔的時候，分數會<b>翻倍</b> 💰")
             + '<p class="usedhint">這一關多用到：<b>引腳 P0 被按下？</b>、<b>加法</b></p>') +

        step(16, "加料 ⑧：把燈調暗一點",
             find("led", "燈光 亮度設為 255", more=True)
             + note("📂 什麼是「更多」",
                    "有些抽屜點開之後，<b>最下面</b>還有一個叫 <b>「更多」</b>的。<br>"
                    "比較少用的積木都收在那裡，點一下就展開了。")
             + '<p>放進 <b>「當啟動時」</b>，數字改成 <code>80</code>。</p>'
             + mc("led.setBrightness(80)")
             + look("整片燈變<b>柔和</b>了，晚上玩不刺眼 🌙")
             + '<p class="usedhint">這一關多用到：<b>燈光 亮度設為</b></p>') +

        tryit("把 <code>800</code> 改小，地鼠換得更快、更難打。",
              "改成<b>三個區域</b>：左邊按 A、右邊按 B、正中間<b>兩顆一起按</b>。") +

        uses_section("g2") +

        final("g2", [
            "我做出了打地鼠，按對會加分",
            "我分得出「當按鈕被按下」（帽子）和「按鈕被按下？」（問句）",
            "我知道「重複 判斷 true 執行」跟「重複無限次」是一樣的意思",
        ]) + game_nav("g2")
    )
    write_game("g2", body, "101 遊戲：打地鼠")

# ---- 🪨 躲石頭 ----
def build_g3():
    body = (
        game_top("g3", "101 遊戲 · 第三個", "🪨 躲石頭") +
        goal("🪨", "石頭一直掉下來，左右<b>閃開</b>。活越久，分越高。") +

        '<p>這個遊戲用一招<b>新的</b>：不用比座標，直接問 micro:bit——</p>'
        '<p>「<b>我站的那一格，燈是不是亮著？</b>」亮著就代表<b>撞到</b>了 💥</p>'

        + stage("🎮", "基本關", "做完這 9 步，遊戲就<b>可以玩了</b>。")

        + step(1, "做四個盒子",
               '<p>建立：<code>px</code>（你在哪）、<code>rx</code>（石頭在哪）、'
               '<code>ry</code>（石頭掉到第幾排）、<code>score</code>（分數）。</p>'
               '<p>在 <b>「當啟動時」</b> 裡：<code>px</code> 設 <code>2</code>、'
               '<code>ry</code> 設 <code>0</code>、<code>score</code> 設 <code>0</code>，'
               '<code>rx</code> 設 <b>隨機取數 0 到 4</b>。</p>'
               + look("畫面沒變化，是正常的 👍")) +

        step(2, "用「重複 判斷」當主迴圈",
             find("loop", "重複 判斷 false 執行")
             + '<p>把 <b>false</b> 換成一個判斷：<b>score &lt; 999</b>。</p>'
             + note("🤔 為什麼不用「重複無限次」",
                    "因為等一下<b>撞到石頭時要讓它停下來</b>。<br>"
                    "只要把 <code>score</code> 設成 <code>999</code>，這個迴圈就會自己結束。")
             + '<p>放在 <b>「當啟動時」</b> 裡、剛才那些「設為」的<b>下面</b>。</p>'
             + mcp("while (score < 999) {\n\n}")
             + look("架子搭好了，裡面還空空的。")
             + adult("這是「用一個變數當開關」的入門。<br>"
                     "比起「重複無限次 ＋ 一個 playing 旗標」，"
                     "直接把條件寫在迴圈上，孩子比較看得出「什麼時候會停」。")) +

        step(3, "把石頭畫出來、讓它掉",
             '<p>迴圈裡放：<b>清空畫面</b> → <b>點亮 x rx y ry</b> → '
             '<b>暫停 400 毫秒</b> → <b>ry 改變 1</b>。</p>'
             + mcp("while (score < 999) {\n" + _body(("basic.clearScreen()", "led.plot(rx, ry)", "basic.pause(400)", "ry += 1",)) + "\n}")
             + look("一顆石頭從上面<b>掉下來</b> 🪨 掉出去就不見了。")) +

        step(4, "石頭掉完就換一顆新的",
             '<p>加一塊 <b>「如果 ry &gt; 4 那麼」</b>：</p>'
             '<p>裡面 <code>ry</code> 設 <code>0</code>、'
             '<code>rx</code> 設 <b>隨機取數 0 到 4</b>、<code>score</code> 改變 <code>1</code>。</p>'
             + mc(ts_if("ry > 4", ("ry = 0", "rx = randint(0, 4)", "score += 1")))
             + look("石頭一顆接一顆<b>不停</b>掉下來 🪨🪨🪨")) +

        step(5, "把你自己畫出來",
             '<p>在「點亮石頭」的<b>下面</b>加 <b>「點亮 x px y 4」</b>。</p>'
             + mc("led.plot(px, 4)")
             + look("最下面多了一顆燈，那是<b>你</b> 🔆")) +

        step(6, "A 往左、B 往右",
             '<p>跟接星星一樣，做兩頂帽子改 <code>px</code>。</p>'
             + mcp(ts_button("A", "px += -1") + "\n" + ts_button("B", "px += 1"))
             + look("你可以左右移動了 ⬅️➡️")) +

        step(7, "新招：問它「我這格亮著嗎」",
             find("led", "點的狀態 x 0 y 0", "（圓圓的<b>問句</b>）")
             + note("💥 這就是撞到判定",
                    "石頭先畫、你後畫。<br>"
                    "如果<b>畫你之前</b>那一格<b>已經亮著</b>，就表示石頭在你身上——撞到了。")
             + '<p>先拖到空白處，下一步要用。</p>'
             + mc("led.point(px, 4)")
             + look("認得這塊就打勾 ✅")) +

        step(8, "撞到就停下來",
             '<p>把它放在 <b>「點亮 x px y 4」的上面</b>，配一塊 <b>「如果…那麼」</b>：</p>'
             + mc(ts_if("led.point(px, 4)", ("basic.showIcon(IconNames.Sad)", "score = 999")))
             + note("⚠️ 順序很重要",
                    "一定要放在<b>「點亮 x px y 4」的上面</b>。<br>"
                    "先問「亮著嗎」，才輪到你把自己畫上去，不然永遠都是亮的。")
             + look("撞到石頭 → 哭臉 😢 遊戲<b>停住</b>了。")
             + adult("這一步最容易錯位。孩子把判斷放到「點亮自己」下面的話，"
                     "遊戲會<b>一開始就結束</b>——因為他自己把那格點亮了。<br>"
                     "看到一開機就哭臉，就是這個原因。")) +

        step(9, "撞到之前活了幾秒？",
             '<p>在「如果撞到」裡，<b>哭臉的上面</b>先放一塊 <b>「顯示數字 score」</b>。</p>'
             + note("💡 用 999 當結束訊號的副作用",
                    "<code>score</code> 被設成 <code>999</code> 之後就不是分數了。<br>"
                    "所以要<b>先秀出來</b>，再設 999。")
             + mc(ts_if("led.point(px, 4)", ("basic.showNumber(score)", "basic.showIcon(IconNames.Sad)", "score = 999")))
             + look("<b>可以玩了！</b> 撞到 → 先看到分數，再看到哭臉 😢")) +

        stage("🍬", "加料關", "一關一個小點子，<b>做幾關都可以</b>。")

        + step(10, "加料 ①：撞到的時候長長「嗚——」一聲",
               find("music", "演奏 音階 中音 C", "（<b>短的</b>那塊，中文的）")
               + note("🔊 這次故意用它",
                      "第 8 課說過這塊<b>聲音不會停</b>。<br>"
                      "這裡剛好利用這一點——撞到就一直叫，直到你叫它停。")
               + '<p>音改成 <b>低音 C</b>，放在哭臉<b>前面</b>。</p>'
               + mc("music.ringTone(131)")
               + look("撞到 → <b>一直「嗚——」</b>不停 😱 下一關來關掉它。")
               + '<p class="usedhint">這一關多用到：<b>演奏 音階</b></p>') +

        step(11, "加料 ②：兩秒後讓它閉嘴",
             find("music", "停止播放所有音效")
             + '<p>在「演奏 音階」後面放 <b>「暫停 2000 毫秒」</b>，再放這一塊。</p>'
             + mc("music.ringTone(131)\nbasic.pause(2000)\nmusic.stopAllSounds()")
             + look("「嗚——」響兩秒就<b>安靜</b>了 🤫")
             + '<p class="usedhint">這一關多用到：<b>停止播放所有音效</b></p>') +

        step(12, "加料 ③：兩顆石頭一起掉",
             '<p>再做兩個盒子 <code>rx2</code>、<code>ry2</code>，'
             '照第 3、4 步再來一次。</p>'
             '<p>撞到判定不用改——<b>點的狀態</b>本來就不管是哪一顆石頭 😎</p>'
             + mc("led.plot(rx, ry)\nled.plot(rx2, ry2)")
             + look("<b>兩顆</b>石頭一起掉，難度直接翻倍 🪨🪨")
             + adult("這一關是在讓他體會「用燈的狀態判定碰撞」的好處："
                     "石頭再多，判斷都只有一塊積木。<br>"
                     "如果是比座標的寫法，每多一顆石頭就要多一組條件。")) +

        step(13, "加料 ④：越熱掉越快",
             find("event", "溫度感測值 (°C)")
             + '<p>把 <b>「暫停 400」</b> 的數字換成 <b>400 - 溫度感測值 × 5</b>。</p>'
             + mc("basic.pause(400 - input.temperature() * 5)")
             + look("<b>手握住板子</b>暖一下 → 石頭掉得更快 🔥")
             + adult("室溫大概 25 度，所以暫停約 275 毫秒。手握住會升到 30 度以上，"
                     "掉得明顯更快。這是把感測器接上遊戲難度的第一步。")
             + '<p class="usedhint">這一關多用到：<b>溫度感測值</b></p>') +

        step(14, "加料 ⑤：兩台連線，比誰活得久（先講暗號）",
             find("radio", "廣播群組設為 1")
             + '<p>放進 <b>「當啟動時」</b>，數字保持 <code>1</code>。</p>'
             + mc("radio.setGroup(1)")
             + look("畫面上出現<b>兩台</b>假的 micro:bit 了！")
             + '<p class="usedhint">這一關多用到：<b>廣播群組設為</b></p>') +

        step(15, "加料 ⑥：死掉就把分數喊出去",
             find("radio", "廣播發送數字 0")
             + '<p>放在「如果撞到」裡面，數字框塞圓圓的 <code>score</code>。</p>'
             + note("⏰ 要放在設成 999 <b>之前</b>", "不然傳出去的會是 999。")
             + mc("radio.sendNumber(score)")
             + look("其中一台撞到 → 另一台<b>收到</b>了（下一關才看得到）📡")
             + '<p class="usedhint">這一關多用到：<b>廣播發送數字</b></p>') +

        step(16, "加料 ⑦：收到對手的分數就比一比",
             find("radio", "當收到廣播數字 receivedNumber", "（一頂<b>帽子</b>）")
             + '<p>裡面放 <b>「如果 score &gt; receivedNumber 那麼」</b> → '
             '<b>顯示文字 WIN</b>，<b>否則</b> → <b>顯示文字 LOSE</b>。</p>'
             + mcp(ts_radio_number(ts_if("score > receivedNumber", ('basic.showString("WIN")',), ('basic.showString("LOSE")',))))
             + look("兩台比分數，贏的那台跑出 <b>WIN</b> 🏆")
             + '<p class="usedhint">這一關多用到：<b>當收到廣播數字</b></p>') +

        step(17, "加料 ⑧：用文字喊話",
             find("radio", "廣播發送文字")
             + '<p>撞到的時候，除了送分數，再送一句 <code>DEAD</code>。</p>'
             + mc('radio.sendString("DEAD")')
             + look("送出去了，但還沒人在聽。下一關 👇")
             + '<p class="usedhint">這一關多用到：<b>廣播發送文字</b></p>') +

        step(18, "加料 ⑨：聽到對手掛了就慶祝",
             find("radio", "當收到廣播文字 receivedString", "（一頂<b>帽子</b>）")
             + '<p>裡面放 <b>「重複 3 次 執行」</b>，'
             '裡面放<b>笑臉</b>、<b>暫停 200</b>、<b>清空畫面</b>、<b>暫停 200</b>。</p>'
             + mcp(ts_radio_string(ts_repeat(3, "basic.showIcon(IconNames.Happy)", "basic.pause(200)",
                                           "basic.clearScreen()", "basic.pause(200)")))
             + look("對手一撞到，你這台就<b>笑臉閃三下</b> 😀🎉")
             + '<p class="usedhint">這一關多用到：<b>當收到廣播文字</b>、<b>重複 N 次 執行</b></p>') +

        step(19, "加料 ⑩：石頭剛好砸在你頭上才算",
             '<p>用 <b>「且」</b>（邏輯抽屜）寫另一種撞到判定：</p>'
             '<p><b>「如果 (ry = 4 且 rx = px) 那麼」</b> → 撞到。</p>'
             + mc(ts_if("ry == 4 && rx == px", ("basic.showIcon(IconNames.Sad)",)))
             + tip("🔗 「且」是什麼", "<b>兩邊都要成立</b>，整句才成立。")
             + look("看得懂就打勾 ✅")
             + adult("這是跟第 7 步「點的狀態」<b>完全不同</b>的解法，結果一樣。<br>"
                     "值得問他：「兩顆石頭的時候，哪一種寫起來比較短？」"
                     "答案是「點的狀態」——這就是選對工具的價值。")
             + '<p class="usedhint">這一關多用到：<b>且</b></p>') +

        tryit("把石頭改成<b>三顆</b>。",
              "讓石頭<b>每掉一顆就加快一點</b>（用第一個遊戲的算式）。") +

        uses_section("g3") +

        final("g3", [
            "我會用「點的狀態」問某一格燈亮不亮，拿來判斷撞到",
            "我知道「重複 判斷 執行」可以自己停下來",
            "我讓兩台 micro:bit 比了分數",
        ]) +

        '<div class="goal win final-win"><div class="big">🏆</div><div>'
        '<h3>進階的三個都做完了，你真的會做遊戲了！</h3>'
        '<p>接星星、打地鼠、躲石頭——三種完全不一樣的玩法，'
        '你都用同一盒積木拼出來了。<br>'
        '接下來最好玩的是：<b>想一個沒有人做過的遊戲</b>，然後把它拼出來 🌟</p></div></div>'

        + game_nav("g3")
    )
    write_game("g3", body, "101 遊戲：躲石頭")

def main():
    build_all()
    if update_zhuyin_font():
        global ZHUYIN_FONT_URL
        ZHUYIN_FONT_URL = f"fonts/BpmfHuninn-subset.woff2?v={_font_hash()}"
        _set_css_font_url()
        build_all()
        print(f"注音字型重裁：{os.path.getsize(ZHUYIN_OUT) // 1024} KB（原檔 {os.path.getsize(ZHUYIN_SRC) // 1024} KB）")

def _set_css_font_url():
    """style.css 裡的字型網址也要帶雜湊，不然字型換了，舊的那份會被快取 10 分鐘（缺新字）。"""
    p = os.path.join(REPO, "style.css")
    with open(p, encoding="utf-8") as f:
        css = f.read()
    new = re.sub(r"url\('fonts/BpmfHuninn-subset\.woff2[^']*'\)", f"url('{ZHUYIN_FONT_URL}')", css)
    if new != css:
        with open(p, "w", encoding="utf-8") as f:
            f.write(new)

def build_all():
    check_zhuyin()
    # 先檢查遊戲宣告的 uses 都對得上 BLOCKS，對不上就直接失敗，
    # 免得教材寫「用了某塊」但實際沒有那塊積木。
    # 拿實測資料檢查圖鑑每一塊都真的在它宣稱的抽屜裡
    for b in BLOCKS:
        if b["cat"] not in _DRAWER_IDX:
            continue
        idx = _MORE_IDX[b["cat"]] if b.get("more") else _DRAWER_IDX[b["cat"]]
        text = " ".join(p if isinstance(p, str) else
                        (p[1] if p[0] in ("s", "r") else "") for p in b["parts"])
        # 只用積木本身的固定文字比對，slot 裡放的是佔位範例（❤️、5×5 格子…）不算
        fixed = " ".join(p for p in b["parts"] if isinstance(p, str))
        assert _in_drawer(fixed, idx), (
            f"圖鑑的「{b['id']}」({fixed.strip()}) 不在宣稱的抽屜裡，"
            f"請對照 makecode-drawers.txt")

    missing_view = [b["id"] for b in BLOCKS if b["id"] not in BLOCK_VIEW]
    assert not missing_view, f"BLOCK_VIEW 少了這些積木的畫法：{missing_view}"
    ids = {b["id"] for b in BLOCKS}
    for g in GAMES:
        bad = [u for u in g["uses"] if u not in ids]
        assert not bad, f"{g['id']} 的 uses 有不存在的積木 id：{bad}"
    build_index()
    build_learn()
    build_blocks()
    build_games_hub()
    build_e1(); build_e2()
    build_e3(); build_e4(); build_e5()
    build_g1(); build_g2(); build_g3()
    build_l0(); build_l1(); build_l2(); build_l3(); build_l4(); build_l5(); build_l6()
    build_l7(); build_l8(); build_l9(); build_l10(); build_l11(); build_l12()
    opened = [L['id'] for L in LESSONS if L['status'] == 'open']
    print("已生成：index.html, learn.html, blocks.html, 101.html, "
          + "/".join(g["id"] for g in GAMES) + ".html, "
          + ", ".join(f"{i}.html" for i in opened))
    print(f"開放課程（{len(opened)}）：{opened}")
    per = {c: sum(1 for b in BLOCKS if b['cat'] == c) for c in DEX_CATS}
    print(f"積木圖鑑（{len(BLOCKS)} 塊）：" + "、".join(f"{DRAWER[c][0]} {n}" for c, n in per.items()))
    cov = covered_ids()
    miss = [b["id"] for b in BLOCKS if b["id"] not in cov]
    print(f"遊戲積木涵蓋率：{len(cov)} / {len(BLOCKS)}"
          + ("（未使用：" + "、".join(miss) + "）" if miss else "（全數用到）"))
    for g in GAMES:
        print(f"  {g['id']} {g['title']}：{len(set(g['uses']))} 塊")
    if BLOCK_MISS:
        print(f"⚠️  還有 {len(BLOCK_MISS)} 塊積木沒預先畫好，這些頁面會退回現場渲染（手機會慢）。"
              "請跑：python3 prerender_blocks.py")
    else:
        print(f"積木圖：全部預先畫好（快取 {len(BLOCK_CACHE)} 塊）")

if __name__ == "__main__":
    main()
