from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen, HTTPRedirectHandler, build_opener
from urllib.parse import urljoin, urlparse, urldefrag, parse_qsl, unquote
from urllib.robotparser import RobotFileParser
from urllib.error import HTTPError, URLError
from html.parser import HTMLParser
from collections import deque, Counter
import re
import heapq
import socket
import time
import unicodedata
import shutil
import subprocess
import tempfile

SOURCES = [
    ("大阪府", "スポーツ大阪", "https://sports.pref.osaka.jp/"),
    ("兵庫県", "神戸ストークス", "https://www.storks.jp/news/?contents_type=4"),
    ("京都府", "京都ハンナリーズ", "https://hannaryz.jp/news/"),
    ("奈良県", "奈良クラブ", "https://naraclub.jp/news"),
    ("滋賀県", "滋賀レイクス市民招待", "https://shigalakes.com/ticket/citizen_invitation/"),
    ("和歌山県", "アルテリーヴォ和歌山", "https://www.arterivo.com/news/"),
    ("大阪府", "大阪市競技スポーツ", "https://www.city.osaka.lg.jp/keizaisenryaku/category/3021-5-6-0-0-0-0-0-0-0.html"),
    ("関西全域", "関西学生サッカー連盟", "https://www.jufa-kansai.jp/"),
    ("滋賀県", "滋賀レイクス", "https://shigalakes.com/news/"),
    ("大阪府", "大阪府公式", "https://www.pref.osaka.lg.jp/"),
    ("兵庫県", "兵庫県公式", "https://web.pref.hyogo.lg.jp/"),
    ("京都府", "京都府公式", "https://www.pref.kyoto.jp/"),
    ("奈良県", "奈良県公式", "https://www.pref.nara.lg.jp/n040/p099000.html"),
    ("滋賀県", "滋賀県公式", "https://www.pref.shiga.lg.jp/"),
    ("和歌山県", "和歌山県公式", "https://www.pref.wakayama.lg.jp/")
]

SOURCES += [
    ("大阪府", "セレッソ大阪", "https://www.cerezo.jp/news/"),
    ("大阪府", "ガンバ大阪", "https://www.gamba-osaka.net/news/"),
    ("兵庫県", "ヴィッセル神戸", "https://www.vissel-kobe.co.jp/news/"),
    ("京都府", "京都サンガFC", "https://www.sanga-fc.jp/news"),
    ("大阪府", "大阪エヴェッサ", "https://www.evessa.com/news/"),
    ("大阪府", "日本製鉄堺ブレイザーズ", "https://www.blazers.gr.jp/web/news/"),
    ("大阪府", "クボタスピアーズ大阪", "https://www.kubota-spears.com/volleyball/news/index.html"),
    ("大阪府", "レッドハリケーンズ大阪", "https://docomo-rugby.jp/news/"),
    ("大阪府", "花園近鉄ライナーズ", "https://hanazono-liners.jp/news/"),
]

SOURCES += [
    ("奈良県", "バンビシャス奈良", "https://bambitious.jp/news/"),
    ("滋賀県", "レイラック滋賀FC", "https://reilac-shiga.co.jp/news"),
    ("和歌山県", "和歌山ウェイブス", "https://wakayama-waves.jp/"),
    ("関西全域", "関西学生バスケットボール連盟", "https://www.kibf.or.jp/"),
    ("関西全域", "関西大学バレーボール連盟", "https://www.kansai-uvf.net/"),
    ("関西全域", "関西学生野球連盟", "https://kansaibig6.jp/"),
]



# v0.7: Additional official association and team sources.
SOURCES += [
    ("大阪府", "大阪陸上競技協会", "https://www.oaaa.jp/competition/"),
    ("兵庫県", "兵庫陸上競技協会", "https://haaa.jp/taikai.html"),
    ("関西全域", "関西学生陸上競技連盟", "https://gold.jaic.org/icaak/convention/index.html"),
    ("関西全域", "関西学生卓球連盟", "https://www.kansai-sttf.net/jigyou/jigyou.html"),
    ("関西全域", "関西学生ハンドボール連盟", "https://www.kansai-handball.com/"),
    ("関西全域", "関西ラグビーフットボール協会", "https://rugby-kansai.or.jp/"),
    ("大阪府", "大阪ラヴィッツ", "https://lovvits.jp/news/"),
    ("大阪府", "大阪高等学校体育連盟", "https://www.osaka-koutairen.server-shared.com/"),
    ("兵庫県", "兵庫県高等学校体育連盟", "https://hyogo-koutairen.com/"),
    ("京都府", "京都府高等学校体育連盟", "https://kyoto-koutairen.com/"),
]


# v0.8: Expand coverage in Nara, Shiga and Wakayama.
SOURCES += [
    ("奈良県", "奈良県高等学校体育連盟", "https://nara-koutairen.asfweb.jp/?page_id=16"),
    ("滋賀県", "滋賀県高等学校体育連盟", "https://shiga-koutairen.jp/"),
    ("和歌山県", "和歌山県高等学校体育連盟", "https://wakotai.com/"),
    ("滋賀県", "滋賀陸上競技協会", "https://srkshiga.com/"),
    ("和歌山県", "和歌山陸上競技協会", "https://wariku.com/athletics-list/"),
    ("奈良県", "奈良市スポーツ振興課", "https://www.city.nara.lg.jp/soshiki/22/"),
    ("滋賀県", "大津市スポーツ課", "https://www.city.otsu.lg.jp/soshiki/010/2405/index.html"),
    ("和歌山県", "和歌山市スポーツ振興課", "https://www.city.wakayama.wakayama.jp/shisei/1009417/soshiki/1002617/1019130/1007643.html"),
    ("滋賀県", "滋賀県サッカー協会", "https://www.shigafa.com/"),
    ("和歌山県", "和歌山県サッカー協会", "https://www.wfa.or.jp/"),
]


# v0.14: Additional official teams and municipal sports information.
SOURCES += [
    ("大阪府", "豊中市スポーツトピックス", "https://www.city.toyonaka.osaka.jp/jinken_gakushu/sports/sports_topics/index.html"),
    ("兵庫県", "神戸市スポーツ協会", "https://www.kobe-spokyo.jp/spokyo/news/archives/category/red"),
    ("大阪府", "FC大阪", "https://www.fc-osaka.com/news-all"),
    ("兵庫県", "INAC神戸レオネッサ", "https://inac-kobe.com/news"),
    ("大阪府", "オリックス・バファローズ", "https://www.buffaloes.co.jp/news/list/"),
    ("大阪府", "大阪マーヴェラス", "https://www.osaka-marvelous.com/information/index.html"),
    ("大阪府", "サントリーサンバーズ大阪", "https://www.suntory.co.jp/culture-sports/sunbirds/news/"),
    ("兵庫県", "ヴィクトリーナ姫路", "https://www.victorina-vc.jp/information/"),
    ("兵庫県", "コベルコ神戸スティーラーズ", "https://www.kobesteelers.com/news/"),
    ("滋賀県", "東レアローズ滋賀", "https://www.toray-arrows.jp/women/news/?page=1&year="),
]


SPORTS = "スポーツ 体育 競技 専門部 運動部 種目別 観戦 サッカー 野球 バスケット バレー ラグビー 陸上 テニス 卓球 柔道 剣道 水泳 バドミントン ハンドボール ホッケー 相撲 レスリング アーチェリー 体操 ボクシング フェンシング 自転車 スケート アメフト フットサル ソフトボール 試合 選手権 リーグ 大会 ゴルフ 空手 ボウリング 馬術 パラスポーツ 駅伝 マラソン ローイング カヌー セーリング ホームゲーム ホーム戦 キックオフ 対戦 チケット 招待".split()

EXCLUDE = "予防接種 抗体検査 業務委託 入札 プロポーザル 表敬訪問 無料相談 健康診断 講演会 無料体験 スポーツ教室 選手育成 タレント発掘 指導者講習 ボランティア募集 スポーツ体験 パブリックコメント オーディション 選手募集 試合結果 実施レポート グッズ販売 契約更新 移籍 写真撮影 サイン会 無料配信 配信のみ".split()

FREE = re.compile(
    r"観戦無料|無料観戦|無料招待|観戦招待|入場無料|入場料無料|観戦料無料|観覧無料|観戦自由|入場自由|入場料不要|観戦料不要|無料・有観客|観戦チケット.{0,8}プレゼント|(?:観戦|観覧|入場|チケット).{0,15}無料|無料.{0,15}(?:観戦|観覧|入場|チケット|招待)|(?:市民|区民|町民|府民|県民)招待"
)

CHILD = re.compile(r"未就学|乳幼児|幼児|膝上|ひざ上|小学生未満")

OUTSIDE = re.compile(
    r"愛知[・、/ ]*名古屋|(?:会場|開催地)[:： ]*(?:東京都|愛知県|名古屋市|岡山県|広島県|三重県|福井県|徳島県|香川県|福岡県|北海道|沖縄県)"
)

GENERAL = re.compile(
    r"観戦ガイド|観戦ルール|観戦マナー|チケット情報|チケット購入|チケット販売|料金案内|ニュース一覧|お知らせ一覧|文化・スポーツ・生涯学習|スポーツ・野外活動に関する取り組み|ユース試合日程"
)

AGENT = "KansaiSportsCollector/1.0"
ROBOTS, LAST_ACCESS = {}, {}
ROBOTS_FAILURE = {}
ROBOTS_TRANSIENT = {}

MAX_PAGES, MAX_DEPTH = 12, 3
# Separate launch budgets: HTML first, then a dedicated PDF phase.
# The workflow already has a 15-minute timeout.
MAX_HTML_RUNTIME = 600
MAX_PDF_RUNTIME = 180
MAX_TOTAL_RUNTIME = 810
PDF_START_MARGIN = 20
MAX_PDF_TOTAL = 140
MAX_PDF_PER_SOURCE = 12
MAX_PDF_EXTRA_PER_SOURCE = 6
MAX_PDF_BYTES = 15 * 1024 * 1024
MAX_OCR_DOCUMENTS = 8
MAX_OCR_PAGES = 2
MAX_OCR_SECONDS = 50
MAX_ROOT_RETRIES = 4
STATE_MAX_AGE = 7
STATE_MAX_PENDING = 300
STATE_MAX_RECENT = 600
PRIOR_CANDIDATE_AGE = 3
MAX_PRIOR_HTML_PER_SOURCE = 3
MAX_PDF_PAGES = 10
PDF_NOTICE = re.compile(
    r"観戦|観覧|招待|入場|チケット|大会要項|開催要項|競技要項|実施要項"
    r"|開催案内|大会概要|大会日程|競技日程|プログラム|大会実施要領|要項"
)


TODAY = datetime.now(ZoneInfo("Asia/Tokyo")).date()
LIMIT = TODAY + timedelta(days=90)


def norm(s):
    return unicodedata.normalize("NFKC", s)


def has(s, words):
    return any(w in s for w in words)


def evidence(s):
    for line in re.split(r"[\n。！？]", norm(s)):
        line = re.sub(r"\s+", "", line)

        if has(line, EXCLUDE) or "無料ではありません" in line:
            continue

        if CHILD.search(line) and not re.search(
            r"(無料招待|観戦招待|招待企画)", line
        ):
            continue

        m = FREE.search(line)

        if m:
            return line[max(0, m.start()-50):m.end()+65]

    return ""


def is_listing(url, title):
    p = urlparse(url)
    path = p.path.lower().rstrip("/")

    if "/category/" in path or path in (
        "", "/news", "/topics", "/event", "/events"
    ):
        return True

    if any(
        k in ("year", "month", "page", "contents_type")
        for k, v in parse_qsl(p.query)
    ):
        return True

    if GENERAL.search(title) and not evidence(title):
        return True

    return False


class Parser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.parts = []
        self.main = []
        self.article = []
        self.stack = []
        self.href = None
        self.anchor = []
        self.h1 = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)

        if tag not in (
            "br", "hr", "img", "input", "meta",
            "link", "source", "area", "base",
            "wbr", "embed", "col", "param", "track"
        ):
            self.stack.append(tag)

        if tag == "a":
            self.href = a.get("href")
            self.anchor = []

        if tag in (
            "p", "div", "br", "li", "tr",
            "h1", "h2", "h3", "dt", "dd", "section"
        ):
            self.add("\n")

        if tag in ("td", "th"):
            self.add(" ")

    def add(self, s):
        if any(
            t in self.stack
            for t in (
                "script", "style", "noscript",
                "nav", "footer", "header", "aside"
            )
        ):
            return

        self.parts.append(s)

        if "main" in self.stack:
            self.main.append(s)

        if "article" in self.stack:
            self.article.append(s)

    def handle_data(self, s):
        if self.href:
            self.anchor.append(s)

        if "h1" in self.stack:
            self.h1.append(s)

        self.add(s)

    def handle_endtag(self, tag):
        if tag == "a":
            if self.href:
                title = norm(
                    " ".join("".join(self.anchor).split())
                )

                if title:
                    self.links.append((title, self.href))

            self.href = None
            self.anchor = []

        if tag in self.stack:
            i = len(self.stack)-1-self.stack[::-1].index(tag)
            del self.stack[i:]

        if tag in (
            "p", "div", "li", "tr", "h1",
            "h2", "h3", "dt", "dd", "section"
        ):
            self.add("\n")


def temporary_network(exc):
    # Never retry HTTP status errors (403/429 etc.), TLS failures, or
    # robots denials. Only known short-lived transport errors qualify.
    if isinstance(exc, HTTPError):
        return False
    reason = exc.reason if isinstance(exc, URLError) else exc
    return isinstance(reason, (TimeoutError, ConnectionResetError, ConnectionAbortedError)) or (
        isinstance(reason, socket.gaierror) and reason.errno == socket.EAI_AGAIN
    )


def allowed(url):
    p = urlparse(url)
    root = p.scheme + "://" + p.netloc

    if root not in ROBOTS:
        rp = RobotFileParser()

        try:
            req = Request(
                root + "/robots.txt",
                headers={"User-Agent": AGENT}
            )

            with urlopen(req, timeout=6) as r:
                rp.parse(
                    r.read(500000).decode(
                        "utf-8", errors="replace"
                    ).splitlines()
                )

        except Exception as e:
            if getattr(e, "code", None) == 404:
                rp.parse([])
            else:
                ROBOTS[root] = None
                code = getattr(e, "code", None)
                ROBOTS_FAILURE[root] = (
                    "HTTP " + str(code) if code else type(e).__name__
                )
                if temporary_network(e):
                    ROBOTS_TRANSIENT[root] = time.monotonic()
                return False

        ROBOTS[root] = rp

    rp = ROBOTS[root]

    return bool(rp and rp.can_fetch(AGENT, url))


def robots_failure_reason(url):
    p = urlparse(url)
    root = p.scheme + "://" + p.netloc
    if root in ROBOTS_FAILURE:
        return "robots.txt取得不可 (" + ROBOTS_FAILURE[root] + ")"
    if ROBOTS.get(root) is not None:
        return "robots.txt巡回不可"
    return "robots.txt取得不可または巡回不可"


def wait_access(url):
    p = urlparse(url)
    root = p.scheme + "://" + p.netloc
    rp = ROBOTS[root]

    delay = max(2, rp.crawl_delay(AGENT) or 0)
    rate = rp.request_rate(AGENT)

    if rate and rate.requests:
        delay = max(delay, rate.seconds/rate.requests)

    if delay > 20:
        raise RuntimeError("Crawl delay too long")

    time.sleep(max(
        0,
        delay-(time.monotonic()-LAST_ACCESS.get(root, 0))
    ))

    LAST_ACCESS[root] = time.monotonic()


class Redirect(HTTPRedirectHandler):
    def redirect_request(
        self, req, fp, code, msg, headers, newurl
    ):
        if (
            urlparse(newurl).scheme not in ("http", "https")
            or not allowed(newurl)
        ):
            raise RuntimeError("Redirect restricted")

        wait_access(newurl)

        return super().redirect_request(
            req, fp, code, msg, headers, newurl
        )


OPENER = build_opener(Redirect())


def get_page(url):
    if not allowed(url):
        raise RuntimeError("robots.txt restricted or unavailable: " + robots_failure_reason(url))

    wait_access(url)

    req = Request(url, headers={"User-Agent": AGENT})

    with OPENER.open(req, timeout=8) as r:
        if r.headers.get_content_type() not in (
            "text/html", "application/xhtml+xml"
        ):
            raise RuntimeError("Not HTML")

        raw = r.read(3000000)
        base = r.geturl()
        charset = r.headers.get_content_charset()

    try:
        html = raw.decode(charset or "utf-8")
    except (ValueError, LookupError):
        html = raw.decode("cp932", errors="replace")

    p = Parser()
    p.feed(html)

    links = []

    for title, href in p.links:
        full = urldefrag(urljoin(base, href))[0]
        from urllib.parse import quote
        full = quote(full, safe=":/?#[]@!$&'()*+,;=%")
        if re.fullmatch(
            r"観戦マナー(?:[・&と]ルール)?|観戦ルール(?:[・&と]マナー)?"
            r"|観戦規約|試合観戦約款|試合運営管理規定"
            r"|チケット譲渡サービス|チケットリセール"
            r"|選手一覧|スタッフ一覧",
            norm(title).strip()
        ):
            continue


        if urlparse(full).scheme in ("http", "https"):
            links.append((title, full))

    body = norm("".join(p.main or p.parts))
    article = norm("".join(p.article))

    if len(article.strip()) > 100:
        body = article

    return links, body, norm(" ".join(p.h1).strip()), base


PAT = re.compile(
    r"(?:(?P<y>20\d{2})\s*年\s*|令和\s*(?P<r>元|\d+)\s*年\s*)?"
    r"(?P<m>\d{1,2})\s*月\s*(?P<d>\d{1,2})\s*日"
    r"|(?P<ys>20\d{2})[./-](?P<ms>\d{1,2})[./-](?P<ds>\d{1,2})(?!\d)"
    r"|(?<![\d./-])(?:(?P<yn>20\d{2})\s*年\s*|令和\s*(?P<rn>元|\d+)\s*年\s*)?"
    r"(?P<mn>\d{1,2})/(?P<dn>\d{1,2})(?![\d/])"
)


def dates(s):
    out = []
    prev = None
    end = 0
    s = norm(s)

    for m in PAT.finditer(s):
        g = m.groupdict()
        y = g["y"] or g["ys"] or g["yn"]

        era = g["r"] or g["rn"]
        if era:
            y = 2018 + (1 if era == "元" else int(era))

        wd = re.match(r"\s*\(([月火水木金土日])(?:曜(?:日)?)?\)", s[m.end():])
        weekday = "月火水木金土日".index(wd[1]) if wd else None

        mo = int(g["m"] or g["ms"] or g["mn"])
        day = int(g["d"] or g["ds"] or g["dn"])

        bridge = s[end:m.start()]

        if (
            not y and prev and prev[1]
            and re.fullmatch(
                r"\s*(?:\([^)]*\))?\s*(?:[-–—~〜～]|から|・|、|及び|および|と)\s*",
                bridge
            )
        ):
            y = prev[0].year + int(
                mo < prev[0].month
                and bool(re.search(r"[-–—~〜～]|から", bridge))
            )

        try:
            if y:
                d = date(int(y), mo, day)
                # An explicit year with an inconsistent printed weekday
                # is a conflict, not a confirmed date.
                item = d, (weekday is None or d.weekday() == weekday)

            else:
                options = []

                for yr in range(TODAY.year-1, TODAY.year+2):
                    try:
                        options.append(date(yr, mo, day))
                    except ValueError:
                        pass

                if not options:
                    continue

                matching = [d for d in options if weekday is not None and d.weekday() == weekday]
                item = min(
                    matching or options,
                    key=lambda d: abs((d-TODAY).days)
                ), False

        except ValueError:
            continue

        if item not in out:
            out.append(item)

        prev, end = item, m.end()

    return out


EVENT = re.compile(
    r"開催日時?|開催期間|試合日時?|対象試合|競技日程|大会日程|試合日程|キックオフ|試合開始|TIP[ -]?OFF|開催します|開催される|^日時"
)

DEAD = re.compile(
    r"締切|締め切り|締め?切り|応募期限|申込(?:み)?期限|受付期限"
)

START = re.compile(
    r"応募開始|募集開始|受付開始|申込開始"
)

PERIOD = re.compile(
    r"(?:募集|応募|申込(?:み)?|受付)期間"
)

UPDATE = re.compile(
    r"更新日|掲載日|公開日|発表日|最終更新"
)


def context_dates(title, body):
    result = {
        "events": [],
        "deadlines": [],
        "starts": []
    }

    for m in re.finditer(
        r"[【\[]([^】\]]+)[】\]]", norm(title)
    ):
        if DEAD.search(m[1]):
            result["deadlines"] += dates(m[1])

    lines = [
        s.strip()
        for s in re.split(r"[\n。！？]", norm(body))
        if s.strip()
    ]

    for i, line in enumerate(lines):
        if UPDATE.search(line):
            continue

        labels = [
            bool(p.search(line))
            for p in (EVENT, DEAD, START, PERIOD)
        ]

        if sum(labels) != 1:
            continue

        ds = dates(line)

        if (
            not ds and i+1 < len(lines)
            and PAT.match(lines[i+1])
        ):
            ds = dates(lines[i+1])

        if labels[3] and len(ds) == 2:
            result["starts"].append(ds[0])
            result["deadlines"].append(ds[-1])

        elif labels[1]:
            if ds:
                result["deadlines"].append(ds[-1])

        elif labels[2]:
            result["starts"] += ds

        elif labels[0]:
            result["events"] += ds

    return {
        k: list(dict.fromkeys(v))
        for k, v in result.items()
    }


def unique_dates(values):
    """Merge the same calendar date, preferring explicit-year evidence."""
    merged = {}
    for d, confirmed in values:
        merged[d] = merged.get(d, False) or confirmed
    return [(d, merged[d]) for d in sorted(merged)]


def classify(info, checked):
    e, d, s = (
        info[k]
        for k in ("events", "deadlines", "starts")
    )

    def known(v):
        return bool(v) and all(k for _, k in v)

    if known(e) and max(x for x, _ in e) < TODAY:
        if any(x >= TODAY for x, _ in d + s):
            return "日付要確認"
        return "過去開催候補"

    if known(d) and max(x for x, _ in d) < TODAY:
        return "応募締切済候補"

    if not checked:
        return "日付要確認"

    if known(s) and min(x for x, _ in s) > TODAY:
        return "受付開始前候補"

    if (
        known(d) and len(d) == 1
        and d[0][0] >= TODAY
        and (not s or known(s))
    ):
        return "応募期限内候補"

    if known(e):
        if any(TODAY <= x <= LIMIT for x, _ in e):
            return "今後90日以内"

        if min(x for x, _ in e) > LIMIT:
            return "90日より先"

    return "日付要確認"


def show(ds):
    return ", ".join(
        str(d) + ("" if k else "（年推定）")
        for d, k in ds
    ) or "未確認"


def key(title):
    t = re.sub(
        r"^\s*20\d{2}[./-]\d{1,2}[./-]\d{1,2}\s*",
        "", norm(title)
    )

    return re.sub(r"\s+", "", t).strip("！!。")


# Candidate cleanup: keep uncertain dates unless there is clear archive evidence.
OLD_ARTICLE_NOTICE = re.compile(
    r"授与|(?:市民|区民|町民|府民|県民).*招待.*(?:実施|お知らせ)"
    r"|リーグワン20\d{2}[-/]\d{2}.*招待|入替戦.*招待"
)
EVERGREEN = re.compile(r"通年|年間|常時|毎年|全試合|恒常|制度|利用方法")


def candidate_rejection(title, url, info):
    t = norm(title)
    # A required deposit is not an ordinary free viewing offer.
    if "定期預金" in t and re.search(r"預入|預け入れ|お預入", t):
        return "預金条件付き案内"

    # A clear future date (even an inferred one) takes precedence.
    if any(d >= TODAY for values in info.values() for d, _ in values):
        return ""

    # Fiscal year is a competition year, not the publication year.
    year = re.match(r"^\s*(20\d{2})年度\s*(?:春季|秋季|冬季|夏季)?(?:リーグ戦|大会|選手権)", t)
    if year and date(int(year[1]) + 1, 3, 31) < TODAY:
        return "過年度大会候補"

    # A dated notice can be archived only when its URL agrees with the
    # title date, it is at least one year old, and there are no date clues.
    posted = re.match(r"^\s*(20\d{2})[./-](\d{1,2})[./-](\d{1,2})(?!\d)", t)
    if posted and not any(info.values()) and not EVERGREEN.search(t):
        try:
            published = date(*map(int, posted.groups()))
        except ValueError:
            published = None
        if published and (TODAY - published).days >= 365:
            path = unquote(urlparse(url).path)
            stamp = f"/{published.year}/{published.month:02d}/{published.day:02d}/"
            if stamp in path and OLD_ARTICLE_NOTICE.search(t):
                return "古い個別告知候補"

    return ""


def is_pdf_link(url):
    p = urlparse(url)
    return unquote(p.path).lower().endswith(".pdf") or any(
        unquote(value).lower().endswith(".pdf")
        for _, value in parse_qsl(p.query)
    )


def pdf_priority(name, parent, source):
    if evidence(name):
        return 0
    if re.search(r"観戦|観覧|招待|入場|チケット", name) or evidence(parent):
        return 1
    if PDF_NOTICE.search(name):
        return 2
    if re.fullmatch(r"(?:PDF|ＰＤＦ|詳細|こちら|ダウンロード|添付資料)"
                    r"(?:[ (（].*)?", norm(name).strip(), re.I):
        if PDF_NOTICE.search(parent) or evidence(parent):
            return 2
    return None


def ordered_pdf_jobs(jobs, backlog=None, recent=None, active=None):
    # Fresh explicit invitations first; then postponed PDFs, fresh
    # ordinary PDFs, and recently read PDFs. Fair within each tier.
    backlog = backlog or {}
    recent = recent or {}
    active = active or set()
    def rank_for(url, job):
        if url in backlog:
            return (1, job[0])
        if url not in recent and job[0] == 0:
            return (0, job[0])
        if url in active:
            return (2, -1)
        if url in recent:
            return (3, job[0])
        return (2, job[0])
    for rank in sorted({rank_for(url, job) for url, job in jobs.items()}):
        pools = {}
        for url, job in jobs.items():
            if rank_for(url, job) == rank:
                pools.setdefault(job[1]["name"], deque()).append((url, job))
        while pools:
            for source in list(pools):
                yield pools[source].popleft()
                if not pools[source]:
                    del pools[source]


# PDF layout can put a fee label and its value in separate columns.
PDF_VIEW_LABEL = r"(?:観戦|観覧|入場|観客|観覧者|観戦者)(?:料金|料|費|チケット代)?"
PDF_FREE_FEE = re.compile(
    PDF_VIEW_LABEL + r"(?:は|が|も|[:：=])?(?:無料|無償|0円|零円|不要|なし)"
    r"|(?:無料|無償)(?:で|にて)?(?:観戦|観覧|入場)"
)
PDF_NEGATIVE = re.compile(
    r"無料(?:では(?:ありません|ない|なく)|不可|対象外)|無償ではない"
    r"|(?:観戦|観覧|入場)(?:不可|禁止|できません)|無観客"
    r"|無料(?:観戦|観覧|招待)(?:不可|禁止|対象外)"
)
PDF_PARTICIPANT = re.compile(
    r"(?:大会|競技|選手)?参加(?:費|料|料金)|出場(?:費|料)|登録(?:費|料)|エントリー(?:費|料)|手数料|送料"
)
PDF_PAID = re.compile(PDF_VIEW_LABEL + r"(?:は|が|[:：=])?(?:有料|[1-9][\d,]*円)")
PDF_OPEN = re.compile(
    r"(?:一般|観客|保護者|どなたでも)(?:の)?(?:観戦|観覧|入場)(?:可|可能|自由|できます|を認め)"
    r"|(?:観戦|観覧|入場)(?:自由|可|可能)"
)
PDF_DATE_LABEL = re.compile(
    r"^(?:[（(]?\d{1,2}[）).、]?\s*)?"
    r"(?:開催日(?:時)?|開催期間|大会日程|競技日程|試合日程|試合日(?:時)?|期日|日程|日時|開催期日)"
    r"(?:[:：]|(?=20\d{2}|令和|\d{1,2}[月/]|$))"
)
PDF_DATE_END = re.compile(r"会場|場所|受付|申込|応募|募集|締切|集合|開場|更新日|掲載日")

def pdf_viewing_evidence(body):
    for line in re.split(r"[\n\f。！？!?]", norm(body)):
        # Keep distant table cells separate unless the first is a fee label.
        cells = [re.sub(r"[ \t]+", "", c) for c in re.split(r"[ \t]{2,}", line.strip()) if c.strip()]
        clauses = list(cells)
        for a, b in zip(cells, cells[1:]):
            if re.fullmatch(PDF_VIEW_LABEL + r"(?:は|が|[:：])?", a):
                clauses.append(a + ":" + b)
        for clause in clauses:
            if PDF_NEGATIVE.search(clause) or has(clause, EXCLUDE):
                continue
            if re.search(
                r"無料(?:観戦|観覧|招待)(?:は|が)?(?:できません|できない|不可|禁止)"
                r"|無料招待(?:チケット|券)(?:からのランクアップ|の(?:変更|払い戻し|払戻し))",
                clause
            ):
                continue
            # Remove other types of free fees before looking for spectator fees.
            cleaned = FEE_ONLY.sub(" ", clause)
            cleaned = re.sub(
                r"(?:" + PDF_PARTICIPANT.pattern + r")(?:は|が|[:：])?(?:無料|無償|0円|不要|なし)",
                " ", cleaned
            )
            if PDF_FREE_FEE.search(cleaned):
                if CHILD.search(clause) and not re.search(r"招待|一般|全員", clause):
                    continue
                # A participant fee alone must never become spectator evidence.
                return clause[:160]
            if PDF_PARTICIPANT.search(clause) or PDF_PAID.search(clause):
                continue
            reason = evidence(clause)
            if reason and re.search(r"無料|招待|不要|プレゼント", reason):
                return reason
    return ""


def pdf_open_only(body):
    compact = re.sub(r"[ \t]+", "", norm(body))
    return bool(PDF_OPEN.search(compact))


def pdf_context_dates(title, body):
    info = context_dates(title, body)
    rows = [re.sub(r"[ \t]+", "", x) for x in norm(body).splitlines()]
    for i, row in enumerate(rows):
        label = PDF_DATE_LABEL.match(row)
        if not label or UPDATE.search(row) or DEAD.search(row) or START.search(row) or PERIOD.search(row):
            continue
        suffix = PDF_DATE_END.split(row[label.end():], maxsplit=1)[0]
        if not suffix and i+1 < len(rows):
            nextrow = rows[i+1]
            if PAT.match(nextrow):
                suffix = PDF_DATE_END.split(nextrow, maxsplit=1)[0]
        if PAT.match(suffix.lstrip(":：")):
            info["events"].extend(dates(suffix))
    info["events"] = unique_dates(info["events"])
    return info


def pdf_clearly_past(info, title, body):
    events = info["events"]
    if not events or not all(known and d < TODAY for d, known in events):
        return False
    # Multiple events, inferred years or any future date remain manual-review cases.
    all_dates = dates(title + "\n" + body)
    return bool(all_dates) and all(known and d < TODAY for d, known in all_dates)


def pdf_failure_category(exc):
    message = str(exc)
    if isinstance(exc, (TimeoutError, subprocess.TimeoutExpired)) or "timed out" in message.lower():
        return "時間切れ"
    if isinstance(exc, HTTPError):
        return "HTTP " + str(exc.code)
    if isinstance(exc, URLError):
        return "通信エラー"
    if "robots.txt" in message or "Redirect restricted" in message or "Crawl delay" in message:
        return "巡回制限"
    if "exceeds" in message:
        return "容量超過"
    if "Not PDF" in message:
        return "PDF形式以外"
    if "No readable text" in message:
        return "文字抽出不可・画像PDF等"
    if isinstance(exc, subprocess.CalledProcessError):
        return "PDF変換エラー"
    return "その他"

class ImagePDF(ValueError):
    def __init__(self, raw):
        super().__init__("No readable text (OCR required)")
        self.raw = raw


def ocr_language():
    if not shutil.which("pdftoppm") or not shutil.which("tesseract"):
        return ""
    try:
        result = subprocess.run(
            ["tesseract", "--list-langs"], capture_output=True,
            timeout=3, check=True
        )
        languages = result.stdout.decode("utf-8", "replace").split()
        if "jpn" in languages:
            return "jpn+eng" if "eng" in languages else "jpn"
    except (OSError, subprocess.SubprocessError):
        pass
    return ""


def ocr_pdf(raw, deadline, language):
    # No new network request; reuse the PDF already downloaded legally.
    def timeout(limit):
        remaining = deadline - time.monotonic()
        if remaining < 1:
            raise TimeoutError("OCR time budget exhausted")
        return min(limit, remaining)
    texts = []
    with tempfile.TemporaryDirectory(prefix="sports-ocr-") as temp:
        directory = Path(temp)
        source = directory / "document.pdf"
        source.write_bytes(raw)
        prefix = directory / "page"
        subprocess.run(
            ["pdftoppm", "-f", "1", "-l", str(MAX_OCR_PAGES),
             "-r", "180", "-scale-to", "2200", "-png",
             str(source), str(prefix)],
            capture_output=True, timeout=timeout(8), check=True
        )
        for page in sorted(directory.glob("page-*.png"))[:MAX_OCR_PAGES]:
            try:
                result = subprocess.run(
                    ["tesseract", str(page), "stdout", "-l", language, "--psm", "3"],
                    capture_output=True, timeout=timeout(10), check=True
                )
                text = norm(result.stdout.decode("utf-8", "replace")).strip()
                if re.search(r"[ぁ-んァ-ヶ一-龯A-Za-z]{2,}", re.sub(r"\s+", "", text)):
                    texts.append(text)
            except (TimeoutError, OSError, subprocess.SubprocessError):
                if texts:
                    print("[OCR PARTIAL] Remaining pages skipped")
                    break
                raise
    if not texts:
        raise ValueError("No readable text after OCR")
    return "\n".join(texts)


def read_pdf(url):
    converter = shutil.which("pdftotext")
    if not converter:
        raise RuntimeError("pdftotext unavailable")
    if not allowed(url):
        raise RuntimeError("robots.txt restricted or unavailable")
    wait_access(url)
    req = Request(url, headers={"User-Agent": AGENT})
    with OPENER.open(req, timeout=8) as response:
        raw = response.read(MAX_PDF_BYTES + 1)
    if len(raw) > MAX_PDF_BYTES:
        raise ValueError("PDF exceeds 15 MiB")
    if not raw.startswith(b"%PDF-"):
        raise ValueError("Not PDF")
    result = subprocess.run(
        [converter, "-layout", "-enc", "UTF-8",
         "-f", "1", "-l", str(MAX_PDF_PAGES), "-", "-"],
        input=raw, capture_output=True, timeout=8, check=True
    )
    body = norm(result.stdout.decode("utf-8", errors="replace"))
    if not re.search(r"[ぁ-んァ-ヶ一-龯A-Za-z]{2,}", re.sub(r"\s+", "", body)):
        raise ImagePDF(raw)
    return body


# Prioritize useful links across the entire pending queue for each source.
# Keep generic news entrances so new invitations can be discovered.
NEWS_GATE = re.compile(
    r"ニュース(?:一覧)?|お知らせ(?:一覧)?|新着情報|最新情報"
    r"|イベント(?:情報|一覧)?|募集(?:情報|一覧)?|イベント・地域連携"
)
STATIC_NAV = re.compile(
    r"チケット購入方法|チケット購入ガイド|座席図|席割図|会場アクセス"
    r"|チケット価格・席割図|年間チケット|シーズンチケット|シーズンシート"
    r"|選手紹介|スタッフ紹介|会員規約"
)

def crawl_rank(name, ev):
    label = re.sub(r"\s+", "", norm(name))
    if ev:
        return 0
    if re.search(r"招待|観戦募集|応援デー|観戦企画|入場無料|無料観戦", label):
        return 1
    if re.search(r"チケット|観戦|試合日程|大会日程|大会要項|競技要項|開催要項|試合情報", label):
        return 2
    if NEWS_GATE.fullmatch(label):
        return 3
    return 4

def html_failure_category(exc):
    msg = str(exc)
    if isinstance(exc, HTTPError):
        return "HTTP " + str(exc.code)
    if "robots.txt restricted or unavailable: " in msg:
        return msg.split(": ", 1)[1]
    if "robots.txt restricted or unavailable" in msg:
        return "robots.txt取得不可または巡回不可"
    if "Crawl delay too long" in msg:
        return "巡回間隔制限"
    if "Redirect restricted" in msg:
        return "転送先巡回不可"
    if "Not HTML" in msg:
        return "HTML以外"
    if isinstance(exc, (TimeoutError, socket.timeout)) or (
        isinstance(exc, URLError) and isinstance(exc.reason, (TimeoutError, socket.timeout))
    ):
        return "通信タイムアウト"
    if isinstance(exc, URLError):
        return "接続エラー"
    if isinstance(exc, UnicodeError):
        return "文字コードエラー"
    return type(exc).__name__

def prior_day(value, max_age):
    try:
        d = date.fromisoformat(str(value)[:10])
        if 0 <= (TODAY-d).days <= max_age:
            return d.isoformat()
    except (ValueError, TypeError):
        pass
    return ""

def state_url(url, st, pdf=False):
    if not isinstance(url, str) or len(url) > 2048:
        return False
    try:
        p = urlparse(url)
        return (p.scheme in ("http", "https") and p.netloc == st["host"]
                and not p.username and not p.password and not p.fragment
                and bool(is_pdf_link(url)) == pdf)
    except ValueError:
        return False

def previous_results():
    # The existing Actions workflow deletes the working JSON before running,
    # but the checkout still contains the preceding published file in HEAD.
    # Read that local git object only; no network or additional permissions.
    path = Path("auto-results.json")
    try:
        if path.is_file() and path.stat().st_size <= 3_000_000:
            raw = path.read_bytes()
        else:
            spec = "HEAD:auto-results.json"
            size = subprocess.run(["git","cat-file","-s",spec], capture_output=True, timeout=3)
            if size.returncode or not size.stdout.strip().isdigit() or int(size.stdout) > 3_000_000:
                return {}
            run = subprocess.run(["git","show",spec], capture_output=True, timeout=4)
            if run.returncode:
                return {}
            raw = run.stdout
        data = json.loads(raw)
        if isinstance(data, dict) and data.get("schema_version") == 1 and prior_day(data.get("updated_at"), STATE_MAX_AGE):
            return data
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return {}

def load_previous(states):
    data = previous_results()
    sources = {s["name"]:s for s in states}
    backlog, recent, candidates = {}, {}, {}
    state = data.get("collector_state")
    if not isinstance(state, dict) or state.get("version") != 1:
        state = {}
    for row in (state.get("pending_pdfs") or [])[:STATE_MAX_PENDING] if isinstance(state.get("pending_pdfs"),list) else []:
        if not isinstance(row, dict):
            continue
        st = sources.get(row.get("source")) if isinstance(row.get("source"),str) else None
        url = row.get("url")
        first = prior_day(row.get("first_seen"), STATE_MAX_AGE)
        if st and first and state_url(url, st, True):
            label, parent = str(row.get("label",""))[:300], str(row.get("parent",""))[:300]
            rank = pdf_priority(label, parent, st["name"])
            if rank is not None:
                backlog[url] = (rank, st, label, parent, first)
    for row in (state.get("recent_pdfs") or [])[:STATE_MAX_RECENT] if isinstance(state.get("recent_pdfs"),list) else []:
        if not isinstance(row,dict):
            continue
        st = sources.get(row.get("source")) if isinstance(row.get("source"),str) else None
        when = prior_day(row.get("read_day"), STATE_MAX_AGE)
        url = row.get("url")
        if st and when and state_url(url, st, True):
            recent[url] = (st["name"],when)
    for row in (data.get("items") or [])[:600] if isinstance(data.get("items"),list) else []:
        if not isinstance(row,dict):
            continue
        st = sources.get(row.get("source")) if isinstance(row.get("source"),str) else None
        url = row.get("url")
        if not st or not isinstance(url,str):
            continue
        try:
            pdf = is_pdf_link(url)
        except ValueError:
            continue
        when = prior_day(row.get("last_observed",data.get("updated_at")), PRIOR_CANDIDATE_AGE)
        if not when or not state_url(url, st, pdf):
            continue
        title, reason = str(row.get("title",""))[:500], str(row.get("reason",""))[:500]
        if not title or not reason:
            continue
        info = {}
        for key, field in (("events","event_dates"),("starts","start_dates"),("deadlines","deadline_dates")):
            items = row.get(field)
            values = []
            if isinstance(items,list):
                for x in items[:30]:
                    try:
                        if isinstance(x,dict):
                            values.append((date.fromisoformat(x["date"]), x.get("year_confirmed") is True))
                    except (ValueError,TypeError,KeyError):
                        pass
            info[key] = unique_dates(values)
        # Do not perpetuate explicitly expired entries.
        if classify(info, True) in ("過去開催候補","応募締切済候補"):
            continue
        candidates[url] = dict(region=st["region"],source=st["name"],title=title,
            reason=reason.removeprefix("前回取得・今回未確認: "),info=info,checked=False,
            pdf=pdf,status="日付要確認",last_observed=when,carried=True,
            previously_checked=(row.get("body_checked") is True or row.get("carried_from_previous") is True))
    return backlog, recent, candidates


def main():
    clock = time.monotonic()

    print("Kansai Sports Collector - v0.18 Continuing Crawl / 60 Sources")
    print("Search period:", TODAY, "-", LIMIT)

    states = [
        dict(
            region=r, name=n, url=u,
            host=urlparse(u).netloc,
            q=[(-1, 0, 0, u, n)],
            queued={u: (-1, 0)},
            seq=0,
            seen=set(),
            root_failure="",
            retry_root=False,
            attempts=0,
            checked=0,
            connected=False
        )
        for r, n, u in SOURCES
    ]

    backlog, recent_pdfs, prior_candidates = load_previous(states)
    print("Previous pending PDFs:", len(backlog))
    print("Previous recent PDFs:", len(recent_pdfs))
    print("Previous candidate links:", len(prior_candidates))
    found = {}
    fetched = {}
    refreshed = set()
    attempted_pdfs = set()
    deferred_ocr_urls = set()
    previous_html_checked = 0
    prior_html_queued = 0
    prior_pdf_attempted = 0
    related = set()
    rejects = Counter()
    cleanup_rejected = {}
    html_failures = Counter()
    priority_checked = 0
    candidate_body_checked = 0
    retry_scheduled = 0
    retry_origins = set()
    retry_attempted = 0
    retry_success = 0
    nav_skipped = set()
    pdf_jobs = {}
    pdf_attempts = Counter()
    pdf_read = 0
    pdf_failed = 0
    pdf_failures = Counter()
    pdf_price_unknown = 0
    ocr_queue = []
    ocr_attempts = 0
    ocr_success = 0
    ocr_failed = 0
    ocr_deferred = 0

    def accept_pdf(st, label, parent, url, body, ocr=False):
        nonlocal pdf_read, pdf_price_unknown
        pdf_read += 1
        recent_pdfs[url] = (st["name"], TODAY.isoformat())
        refreshed.add(url)
        print("[OCR READ]" if ocr else "[PDF READ]", st["name"], label)
        if pdf_open_only(body) and not pdf_viewing_evidence(body):
            pdf_price_unknown += 1
            print("[PDF PRICE UNKNOWN]", st["name"], label)
        name = label if label and label not in parent else parent
        if parent and name != parent:
            name = parent + " / " + name
        if not has(name, SPORTS):
            name = st["name"] + " / " + name
        add(st, name, url, body, True, pdf=True, ocr=ocr)
        if url in found:
            found[url]["title"] = ("【PDF・OCR】" if ocr else "【PDF】") + found[url]["title"]

    def add(s, title, url, body, checked, pdf=False, ocr=False):
        if checked:
            refreshed.add(url)
        if not pdf and is_listing(url, title):
            rejects["一覧・案内"] += 1
            found.pop(url, None)
            return

        if OUTSIDE.search(title) or OUTSIDE.search(body):
            rejects["地域外候補"] += 1
            found.pop(url, None)
            return

        reason = pdf_viewing_evidence(body) if pdf and checked else (evidence(title) or evidence(body))

        if not reason or has(title, EXCLUDE):
            if checked:
                found.pop(url, None)
            return

        if not (has(title, SPORTS) or has(reason, SPORTS)):
            return

        if (
            url in found
            and found[url]["checked"]
            and not checked
        ):
            return

        info = pdf_context_dates(title, body) if pdf and checked else context_dates(title, body)
        if pdf and checked:
            spectator_application = any(
                re.search(r"観戦|観覧|招待|入場券|観客|チケット", line)
                and re.search(r"申込|応募|受付|締切|締め切り|募集", line)
                for line in re.split(r"[\n。！？]", norm(body))
            )
            if not spectator_application:
                info["starts"] = []
                info["deadlines"] = []
        if ocr:
            # OCR can misread year digits: never claim OCR dates are confirmed.
            info = {k: [(d, False) for d, _ in v] for k, v in info.items()}

        cleanup = candidate_rejection(title, url, info)
        if pdf and checked and not ocr and not cleanup and pdf_clearly_past(info, title, body):
            cleanup = "PDF過去開催候補"
        if cleanup:
            rejects[cleanup] += 1
            cleanup_rejected[url] = (cleanup, title)
            found.pop(url, None)
            return

        cleanup_rejected.pop(url, None)
        status = "日付要確認" if ocr else classify(info, checked)
        # PDF archives may mix schedules from several years. Only the
        # existing conservative archive test can discard a past PDF.
        if pdf and status in ("過去開催候補", "応募締切済候補"):
            status = "日付要確認"
        found[url] = dict(
            region=s["region"],
            source=s["name"],
            title=title,
            reason=reason,
            info=info,
            checked=checked,
            pdf=pdf,
            status=status,
            last_observed=TODAY.isoformat(),
            carried=False
        )

    while time.monotonic()-clock < MAX_HTML_RUNTIME:
        active = False

        for s in states:
            if time.monotonic()-clock >= MAX_HTML_RUNTIME:
                break

            if not s["queued"] or s["attempts"] >= MAX_PAGES:
                continue

            # Stale entries remain in the heap after a priority upgrade.
            while s["q"]:
                rank, depth, _, url, title = heapq.heappop(s["q"])
                if s["queued"].get(url) == (rank, depth):
                    del s["queued"][url]
                    s["seen"].add(url)
                    break
            else:
                continue

            active = True
            s["attempts"] += 1
            root = urlparse(url).scheme + "://" + urlparse(url).netloc
            if depth == 0 and s["retry_root"]:
                retry_attempted += 1
                # Refresh robots only when its previous retrieval had a
                # transient transport failure. Never clear a denial/403.
                if root in ROBOTS_TRANSIENT and ROBOTS.get(root) is None:
                    time.sleep(max(0, 2 - (time.monotonic() - ROBOTS_TRANSIENT[root])))
                    ROBOTS.pop(root, None)
                    ROBOTS_FAILURE.pop(root, None)
                    ROBOTS_TRANSIENT.pop(root, None)
                print("[ROOT RETRY]", s["name"], url)

            try:
                if url not in fetched:
                    fetched[url] = get_page(url)

                links, body, h1, base = fetched[url]

            except Exception as e:
                category = html_failure_category(e)
                html_failures[category] += 1
                if depth == 0:
                    s["root_failure"] = category
                print("[SKIP]", s["name"], category, str(e), url)
                if (depth == 0 and not s["retry_root"]
                    and retry_scheduled < MAX_ROOT_RETRIES
                    and root not in retry_origins
                    and MAX_HTML_RUNTIME - (time.monotonic()-clock) > 35
                    and (temporary_network(e) or (
                        root in ROBOTS_TRANSIENT and ROBOTS.get(root) is None
                    ))):
                    s["retry_root"] = True
                    retry_scheduled += 1
                    retry_origins.add(root)
                    s["queued"][url] = (-1, 0)
                    s["seq"] += 1
                    heapq.heappush(s["q"], (-1, 0, s["seq"], url, title))
                continue

            s["checked"] += 1
            if rank in (-0.5, -0.25, 0, 1):
                priority_checked += 1
            refreshed.add(url)
            if url in prior_candidates:
                previous_html_checked += 1
            if url in found and not found[url]["checked"]:
                candidate_body_checked += 1

            if depth == 0:
                s["connected"] = True
                if s["retry_root"]:
                    retry_success += 1
                # Recheck at most three previously found same-host HTML
                # pages, behind fresh explicit invitations.
                previous = [(u,item) for u,item in prior_candidates.items()
                            if item["source"] == s["name"] and not item["pdf"] and u != url]
                for old_url,item in previous[:MAX_PRIOR_HTML_PER_SOURCE]:
                    if old_url in s["seen"] or old_url in s["queued"]:
                        continue
                    s["seq"] += 1
                    s["queued"][old_url] = (-0.25, 1)
                    heapq.heappush(s["q"],(-0.25,1,s["seq"],old_url,item["title"]))
                    prior_html_queued += 1

            print("[PAGE]", s["name"], title)

            if depth > 0 or evidence(title):
                add(
                    s,
                    h1 if h1 and has(h1, SPORTS) else title,
                    base, body, True
                )

            for name, link in links:
                if has(name, EXCLUDE):
                    continue

                ev = evidence(name)

                if is_pdf_link(link):
                    parent = h1 or title
                    priority = pdf_priority(name, parent, s["name"])
                    if priority is not None:
                        related.add(link)
                        if ev:
                            add(s, name, link, "", False, pdf=True)
                        if urlparse(link).netloc == s["host"]:
                            job = (priority, s, name, parent)
                            if link not in pdf_jobs or priority < pdf_jobs[link][0]:
                                pdf_jobs[link] = job
                    continue

                sports_link = bool(has(name, SPORTS) or ev)
                label = re.sub(r"\s+", "", norm(name))
                if not sports_link and not NEWS_GATE.fullmatch(label):
                    continue

                if sports_link:
                    related.add(link)

                if ev and not is_listing(link, name):
                    add(s, name, link, "", False)

                if (
                    depth >= MAX_DEPTH
                    or link in s["seen"]
                    or urlparse(link).netloc != s["host"]
                ):
                    continue

                if urlparse(link).path.lower().endswith(
                    (".pdf", ".zip", ".xlsx", ".docx",
                     ".jpg", ".png", ".mp4")
                ):
                    continue

                if not ev and STATIC_NAV.fullmatch(label):
                    nav_skipped.add(link)
                    continue

                new_rank = crawl_rank(name, ev)
                # Put explicit, still-unverified candidate articles ahead
                # of general pages, but retain root priority and host limits.
                if link in found and not found[link]["checked"] and not found[link]["pdf"]:
                    new_rank = -0.5
                new_depth = depth + 1
                prev = s["queued"].get(link)
                if prev is not None and prev <= (new_rank, new_depth):
                    continue
                # A more informative anchor can upgrade an already queued URL.
                s["seq"] += 1
                s["queued"][link] = (new_rank, new_depth)
                heapq.heappush(s["q"], (
                    new_rank, new_depth, s["seq"], link, name
                ))

        if not active:
            break

    pending = [
        st["name"] for st in states
        if st["queued"] and st["attempts"] < MAX_PAGES
    ]
    if pending and time.monotonic() - clock >= MAX_HTML_RUNTIME:
        print("[TIME LIMIT] Remaining sources:", len(pending), ", ".join(pending))

    # Add valid postponed PDF URLs only for sources that connected this
    # run. They still go through every normal robots and pacing check.
    for url,(rank,st,label,parent,first) in sorted(backlog.items(),key=lambda x:x[1][4]):
        if st["connected"] and url not in pdf_jobs:
            pdf_jobs[url] = (rank,st,label,parent)
    # Recheck previously published PDF candidates if still relevant.
    for url,item in prior_candidates.items():
        if not item["pdf"] or url in pdf_jobs:
            continue
        st = next((x for x in states if x["name"] == item["source"] and x["connected"]),None)
        if st:
            label = re.sub(r"^【PDF(?:・OCR)?】", "", item["title"])
            pdf_jobs[url] = (1,st,label,st["name"])

    # Start a separate timer even if HTML has used its full budget.
    pdf_clock = time.monotonic()
    html_seconds = int(pdf_clock - clock)
    pdf_deadline = min(
        pdf_clock + MAX_PDF_RUNTIME,
        clock + MAX_TOTAL_RUNTIME - PDF_START_MARGIN
    )
    pdf_stop = "selected links exhausted or per-source limit"
    print("\n===== PDF SCAN =====")
    print("HTML elapsed seconds:", html_seconds)
    print("PDF phase budget seconds:", max(0, int(pdf_deadline - pdf_clock)))
    print("PDF links selected:", len(pdf_jobs))
    if not shutil.which("pdftotext"):
        pdf_stop = "pdftotext unavailable"
        print("[PDF SKIP] pdftotext unavailable; HTML results retained")
    else:
        ordered = list(ordered_pdf_jobs(pdf_jobs, backlog, recent_pdfs, {
            u for u,i in prior_candidates.items() if i["pdf"] and i["previously_checked"]
        }))
        deferred = []
        # Retry only *unattempted* links after the fair first pass, not
        # failed/blocked URLs. Keep global count and time limits.
        def pdf_passes():
            yield from ordered
            yield from deferred
        pdf_extra_attempts = 0
        for url, (priority, st, label, parent) in pdf_passes():
            if sum(pdf_attempts.values()) >= MAX_PDF_TOTAL:
                pdf_stop = "total PDF limit"
                break
            # Reserve increasing time for already queued image documents.
            # Count limits remain maxima, never a target to exceed time for.
            reserve = max(PDF_START_MARGIN, min(MAX_OCR_SECONDS + 3, 10 + 5 * len(ocr_queue)))
            if time.monotonic() >= pdf_deadline - reserve:
                pdf_stop = "PDF time budget (OCR reserve)"
                print("[PDF TIME LIMIT] HTML results retained")
                break
            if pdf_attempts[st["name"]] >= MAX_PDF_PER_SOURCE:
                if (url, (priority, st, label, parent)) not in deferred:
                    deferred.append((url, (priority, st, label, parent)))
                    continue
                if pdf_attempts[st["name"]] >= MAX_PDF_PER_SOURCE + MAX_PDF_EXTRA_PER_SOURCE:
                    continue
                pdf_extra_attempts += 1
            pdf_attempts[st["name"]] += 1
            attempted_pdfs.add(url)
            if url in backlog:
                prior_pdf_attempted += 1
            try:
                body = read_pdf(url)
            except ImagePDF as exc:
                if len(ocr_queue) < MAX_OCR_DOCUMENTS:
                    ocr_queue.append((st, label, parent, url, exc.raw))
                    print("[OCR QUEUED]", st["name"], label)
                else:
                    deferred_ocr_urls.add(url)
                    ocr_deferred += 1
                    pdf_failed += 1
                    pdf_failures["OCR未実施・件数上限"] += 1
                    print("[OCR DEFERRED] limit", st["name"], label)
                continue
            except Exception as exc:
                pdf_failed += 1
                category = pdf_failure_category(exc)
                pdf_failures[category] += 1
                print("[PDF SKIP]", category, st["name"], label, exc)
                continue
            accept_pdf(st, label, parent, url, body)

    # Only run OCR after the ordinary text pass. Keep the same phase
    # budget and HTTP access rules, with a dynamic OCR time reserve.
    if ocr_queue:
        print("\n===== OCR SCAN =====")
        ocr_deadline = min(pdf_deadline - 3, time.monotonic() + MAX_OCR_SECONDS)
        language = ocr_language() if ocr_deadline - time.monotonic() >= 6 else ""
        for st, label, parent, url, raw in ocr_queue:
            if not language or ocr_deadline - time.monotonic() < 6:
                deferred_ocr_urls.add(url)
                ocr_deferred += 1
                pdf_failed += 1
                pdf_failures["OCR未実施・時間または環境"] += 1
                print("[OCR DEFERRED]", st["name"], label)
                continue
            ocr_attempts += 1
            try:
                body = ocr_pdf(raw, ocr_deadline, language)
            except Exception as exc:
                ocr_failed += 1
                pdf_failed += 1
                pdf_failures["OCR失敗・" + pdf_failure_category(exc)] += 1
                print("[OCR SKIP]", st["name"], label, exc)
                continue
            ocr_success += 1
            accept_pdf(st, label, parent, url, body, ocr=True)

    pdf_seconds = int(time.monotonic() - pdf_clock)

    # Preserve a dated, previously checked candidate briefly when not
    # revisited; never claim it was checked today or that offers are open.
    carried_count = 0
    for url,item in prior_candidates.items():
        if url in refreshed or url in found or url in cleanup_rejected:
            continue
        if not item["previously_checked"] or not any(k and d >= TODAY for values in (item["info"]["events"],item["info"]["deadlines"]) for d,k in values):
            continue
        if url in attempted_pdfs and url not in deferred_ocr_urls:
            continue
        item["reason"] = "前回取得・今回未確認: " + item["reason"]
        found[url] = item
        carried_count += 1

    # Save only unattempted or OCR-deferred PDFs; failed/denied PDFs are
    # not added to the carry-over backlog. Keep dates fixed across runs.
    pending_state = {}
    for url,(rank,st,label,parent,first) in backlog.items():
        if not st["connected"] and url not in attempted_pdfs:
            pending_state[url] = dict(url=url,source=st["name"],label=label,parent=parent,first_seen=first)
    for url,(rank,st,label,parent) in pdf_jobs.items():
        if url not in attempted_pdfs or url in deferred_ocr_urls:
            first = backlog[url][4] if url in backlog else TODAY.isoformat()
            pending_state[url] = dict(url=url,source=st["name"],label=label[:300],parent=parent[:300],first_seen=first)
    pending_rows = sorted(pending_state.values(),key=lambda row:row["first_seen"])[:STATE_MAX_PENDING]
    recent_rows = [dict(url=url,source=source,read_day=when) for url,(source,when) in sorted(recent_pdfs.items(),key=lambda x:x[1][1],reverse=True)[:STATE_MAX_RECENT]]
    collector_state = dict(version=1,pending_pdfs=pending_rows,recent_pdfs=recent_rows)

    unique = {}

    for url, item in found.items():
        k = ("pdf", url) if item.get("pdf") else ("html", key(item["title"]))
        old = unique.get(k)

        if old and old[1]["checked"] >= item["checked"]:
            rejects["重複"] += 1
            continue

        if old:
            rejects["重複"] += 1

        unique[k] = (url, item)

    candidates = dict(unique.values())
    connected = sum(s["connected"] for s in states)

    print("\n===== SOURCE SUMMARY =====")

    unconnected = {}
    for s in states:
        if not s["connected"]:
            unconnected[s["name"]] = s["root_failure"] or "HTML時間上限等で未試行"
        print(
            s["name"],
            "成功" if s["connected"] else "未取得",
            "Pages:", s["checked"]
        )
        if not s["connected"]:
            print("  未取得理由:", unconnected[s["name"]])

    groups = [
        "応募期限内候補",
        "今後90日以内",
        "受付開始前候補",
        "日付要確認",
        "90日より先",
        "応募締切済候補",
        "過去開催候補"
    ]

    counts = Counter(
        i["status"] for i in candidates.values()
    )

    print("\n===== FINAL RESULT =====")

    print("Connection result:", f"{connected}/{len(SOURCES)}")
    print("Total pages checked:", len(fetched))
    print("Total sports links:", len(related))
    print("Total candidate links:", len(candidates))
    print("HTML priority pages checked:", priority_checked)
    print("HTML candidate bodies checked:", candidate_body_checked)
    print("HTML root retries:", retry_attempted)
    print("HTML root retry success:", retry_success)
    print("HTML static navigation skipped:", len(nav_skipped))
    print("HTML failure details:", dict(html_failures))
    print("Unconnected source details:", unconnected)
    print("PDF links selected:", len(pdf_jobs))
    print("HTML elapsed seconds:", html_seconds)
    print("PDF elapsed seconds:", pdf_seconds)
    print("PDF stop reason:", pdf_stop)
    print("PDF attempts:", sum(pdf_attempts.values()))
    print("PDF not attempted:", len(pdf_jobs) - sum(pdf_attempts.values()))
    print("PDF extra attempts:", locals().get("pdf_extra_attempts", 0))
    print("Previous PDF backlog attempted:", prior_pdf_attempted)
    print("PDF backlog saved:", len(pending_rows))
    print("Previous HTML queued:", prior_html_queued)
    print("Previous HTML checked:", previous_html_checked)
    print("Previous candidates retained unconfirmed:", carried_count)
    print("New candidate links:", sum(url not in prior_candidates for url in candidates))
    print("PDF text read:", pdf_read)
    print("PDF read failures:", pdf_failed)
    print("OCR queued:", len(ocr_queue))
    print("OCR attempts:", ocr_attempts)
    print("OCR success:", ocr_success)
    print("OCR failures:", ocr_failed)
    print("OCR deferred:", ocr_deferred)
    print("OCR viewing candidates:", sum(
        i["title"].startswith("【PDF・OCR】") for i in candidates.values()
    ))
    print("PDF failure details:", dict(pdf_failures))
    print("PDF viewing price unknown:", pdf_price_unknown)
    print("PDF past excluded:", rejects["PDF過去開催候補"])
    print("PDF viewing candidates:", sum(
        i.get("pdf", False) and i["checked"] for i in candidates.values()
    ))
    print("除外・重複検出:", dict(rejects))
    review = Counter()
    for item in candidates.values():
        if item["status"] != "日付要確認":
            continue
        info = item["info"]
        if not item["checked"]:
            review["本文未取得"] += 1
        elif not any(info.values()):
            review["開催日・応募日なし"] += 1
        elif any(not k for values in info.values() for _, k in values):
            review["年未確定・OCR含む"] += 1
        else:
            review["日付の役割・複数期限要確認"] += 1
    print("Date review details:", dict(review))

    for g in groups:
        print(g + ":", counts[g])

    print("\n===== CANDIDATE LIST =====")

    no = 0

    for g in groups:
        if g in ("応募締切済候補", "過去開催候補"):
            continue

        print("\n---", g, "---")

        for url, i in candidates.items():
            if i["status"] != g:
                continue

            no += 1

            print("No.", no, i["region"], i["source"])
            print("名称:", i["title"])
            print("検出理由:", i["reason"])
            print("開催日候補:", show(i["info"]["events"]))
            print("応募開始候補:", show(i["info"]["starts"]))
            print("応募締切候補:", show(i["info"]["deadlines"]))
            print("本文取得:", "済" if i["checked"] else "未確認")
            print("URL:", url)
            print("状態: 公式情報の確認が必要")

    print("\n===== EXCLUDED LIST =====")

    for url, i in candidates.items():
        if i["status"] in ("応募締切済候補", "過去開催候補"):
            print(i["status"], i["title"], url)

    print("\n===== CLEANUP EXCLUDED LIST =====")
    for url, (why, title) in cleanup_rejected.items():
        print(why, title, url)

    save_results(candidates, connected, len(fetched), collector_state)
    print("\n===== END =====")

    if connected == 0:
        raise SystemExit(1)

# Precision filter and application links
_old_evidence = evidence
_old_context_dates = context_dates
_old_get_page = get_page
_old_main = main

FEE_ONLY = re.compile(
    r"(?:システム|発券|決済|販売|予約|利用|事務|送付|振込)?手数料(?:は|が|も|の)?(?:無料|不要|0円)"
    r"|(?:無料|不要|0円)(?:の)?(?:各種)?手数料"
    r"|(?:送料|配送料)(?:は|が)?無料"
)

APP_WORDS = re.compile(
    r"申込|申込み|申し込|申し込み|応募|エントリー"
)

EVENT_LABEL = re.compile(
    r"開催日時?|開催期間|試合日時?|対象試合|競技日程|大会日程|試合日程|キックオフ|試合開始|TIP[ -]?OFF|^日時"
)
EVENT_LABEL = re.compile(
    EVENT_LABEL.pattern + r"|(?:^|[ \t])日[ \t]*時[ \t]*[:：]"
    r"|(?:^|[ \t])(?:日程|試合日|開催日)[ \t]*[:：]"
)
APPLICATIONS = {}
NON_VIEW_FREE = re.compile(
    r"(?:配信|ライブ配信|視聴|体験|参加|出場|登録|駐車|送迎|シャトルバス|入会|年会費|会員登録|会員入会)(?:料金|料|費)?(?:は|が|も|[:：])?(?:無料|無償|0円|不要)"
    r"|(?:無料|無償)(?:の)?(?:配信|ライブ配信|視聴|体験|参加|出場|登録|駐車場|送迎|シャトルバス|入会|会員登録)"
)
DENIED_VIEW = re.compile(
    r"無料(?:では(?:ない|ありません|ございません|なく)|不可|対象外)"
    r"|(?:無料(?:観戦|観覧|招待|入場)|観戦|観覧|入場)(?:は|が)?(?:不可|禁止|できない|できません|対象外)"
    r"|無観客"
)
PAID_VIEW = re.compile(
    r"(?:観戦|観覧|入場)(?:料(?:金)?|費)?(?:は|が|[:：])?(?:有料|[1-9][\d,]*円)"
    r"|(?:チケット代|チケット料金)(?:は|が|[:：])?(?:有料|[1-9][\d,]*円)"
)
EXPLICIT_VIEW_FREE = re.compile(
    r"(?:観戦|観覧|入場)(?:料(?:金)?|費)?(?:は|が|も|[:：])?(?:無料|無償|0円|不要)"
    r"|無料(?:観戦|観覧|招待|入場)|観戦招待|(?:市民|区民|町民|府民|県民)招待"
)

def evidence(s):
    # Process clauses separately; keep searching after a disclaimer.
    for line in re.split(r"[\n。！？!?]", norm(s)):
        compact = re.sub(r"[ \t\r\u3000]+", "", line)
        cleaned = NON_VIEW_FREE.sub(" ", FEE_ONLY.sub(" ", compact))
        if DENIED_VIEW.search(compact):
            continue
        if PAID_VIEW.search(cleaned) and not EXPLICIT_VIEW_FREE.search(cleaned):
            continue
        if re.search(
            r"無料招待(?:チケット|券)からのランクアップ"
            r"|無料招待(?:チケット|券)の(?:変更|払い戻し|払戻し)",
            cleaned
        ):
            continue
        found = _old_evidence(cleaned)
        if found:
            return found
        # Explicit spectator zero-price expressions (not entry/registration fees).
        if EXPLICIT_VIEW_FREE.search(cleaned) and not has(compact, EXCLUDE):
            if not CHILD.search(compact) or re.search(r"招待|一般|全員", compact):
                return compact[:160]
    return ""


ROLE_FIELD = re.compile(
    r"(?P<period>(?:募集|応募|申込(?:み)?|受付)期間)"
    r"|(?P<dead>応募締切(?:日|日時)?|申込(?:み)?締切(?:日|日時)?|応募期限|申込(?:み)?期限|受付期限|締め?切り|締切)"
    r"|(?P<start>応募開始|募集開始|受付開始|申込(?:み)?開始)"
    r"|(?P<event>開催日時?|開催期日|開催期間|開催日|試合日時?|試合日|大会日程|競技日程|試合日程|対象試合|実施日|期日|日時|日程)"
    r"|(?P<other>公開日|掲載日|更新日|発表日|最終更新|会場|場所|集合時間|開場時間)"
)
SHORT_DATE = re.compile(r"^\s*(?:\([^)]*\))?\s*(?:[-–—~〜～]|から|・|、|及び|および|と)\s*(\d{1,2})日(?!間)")

def weekday_text(tail):
    match = re.match(r"\s*\([月火水木金土日](?:曜(?:日)?)?\)", tail)
    return match[0] if match else ""


def field_dates(value):
    values = list(dates(value))
    # A second day in a same-month series inherits its explicit year/month.
    # Example: 2027年1月9日(土)・10日(日). No year is invented.
    for match in PAT.finditer(norm(value)):
        rest = norm(value)[match.end():]
        weekday_suffix = re.match(r"\s*\([月火水木金土日](?:曜(?:日)?)?\)", rest)
        first = dates(match.group() + (weekday_suffix[0] if weekday_suffix else ""))
        if not first:
            continue
        d, known = first[0]
        for _ in range(10):
            short = SHORT_DATE.match(rest)
            if not short:
                break
            try:
                end = date(d.year, d.month, int(short[1]))
            except ValueError:
                break
            if end < d:
                break
            rest = rest[short.end():]
            wd = re.match(r"\s*\(([月火水木金土日])(?:曜(?:日)?)?\)", rest)
            confirmed = known and (not wd or end.weekday() == "月火水木金土日".index(wd[1]))
            values.append((end, confirmed))
            d, known = end, confirmed
    return unique_dates(values)

def labelled_dates(text):
    fields = {"events": [], "deadlines": [], "starts": []}
    lines = [x.strip() for x in re.split(r"[\n。！？]", norm(text)) if x.strip()]
    for i, line in enumerate(lines):
        markers = list(ROLE_FIELD.finditer(line))
        for j, match in enumerate(markers):
            role = match.lastgroup
            if role == "other":
                continue
            limit = markers[j+1].start() if j+1 < len(markers) else len(line)
            value = line[match.end():limit].strip(" :：・")
            first = PAT.search(value)
            if not first and j+1 == len(markers) and not value and i+1 < len(lines):
                value = lines[i+1]
                # A new field is not a continuation.
                if ROLE_FIELD.match(value):
                    continue
                value = ROLE_FIELD.split(value, maxsplit=1)[0]
                first = PAT.search(value)
            if not first or first.start() > 12:
                continue
            # Avoid treating references like "締切までの案内" as date labels.
            if re.search(r"掲載|更新|発表|公開", value[:first.start()]):
                continue
            ds = field_dates(value)
            if role == "period" and len(ds) == 2:
                fields["starts"].append(ds[0])
                fields["deadlines"].append(ds[1])
            elif role == "dead" and len(ds) == 1:
                fields["deadlines"].extend(ds)
            elif role == "start" and len(ds) == 1:
                fields["starts"].extend(ds)
            elif role == "event":
                fields["events"].extend(ds)
    return {k: unique_dates(v) for k,v in fields.items()}

def context_dates(title, body):
    info = _old_context_dates(title, body)

    lines = [
        x.strip()
        for x in re.split(r"[\n。！？]", norm(body))
        if x.strip()
    ]

    events = []

    for i, line in enumerate(lines):
        if UPDATE.search(line) or re.search(
            r"最終更新|更新しました|掲載しました", line
        ):
            continue

        if any(
            p.search(line)
            for p in (DEAD, START, PERIOD)
        ):
            continue

        label = EVENT_LABEL.search(line)

        if label:
            suffix = line[label.end():]
            m = PAT.search(suffix)

            if m and m.start() <= 20:
                events.extend(dates(suffix))

            elif not m and len(suffix.strip(" :：")) <= 8:
                if i+1 < len(lines) and PAT.match(lines[i+1]):
                    events.extend(dates(lines[i+1]))

        for m in PAT.finditer(line):
            tail = line[m.end():]

            if re.match(
                r"\s*(?:\([^)]*\))?\s*(?:に)?(?:開催します|開催される|開催予定|開催|キックオフ)",
                tail
            ):
                events.extend(dates(m.group() + weekday_text(tail)))

    if not events:
        text = norm(body)
        for m in PAT.finditer(text):
            tail = text[m.end():]
            if re.match(
                r"\s*(?:\([^)]*\)\s*)?(?:に)?開催(?:の|される|予定の)",
                tail
            ):
                events.extend(dates(m.group() + weekday_text(tail)))

    title = re.sub(
        r"^\s*20\d{2}[./-]\d{1,2}[./-]\d{1,2}(?!\d)\s*",
        "", norm(title), count=1
    )


    if not events and evidence(title) and not DEAD.search(title):
        if PAT.match(title) and APP_WORDS.search(title):
            events.extend(dates(title))
        else:
            for m in PAT.finditer(title):
                tail = title[m.end():]
                if re.match(
                    r"\s*(?:\([^)]*\)\s*)?(?:開催|vs|対戦|試合|キックオフ)",
                    tail, re.IGNORECASE
                ):
                    events.extend(dates(m.group() + weekday_text(tail)))

    info["events"] = events
    # Prefer explicit labels over looser body scans for each date role.
    # Keep title bracket deadlines as well, if separately stated.
    labelled = labelled_dates(body)
    title_clean = re.sub(r"^\s*20\d{2}[./-]\d{1,2}[./-]\d{1,2}(?!\d)\s*", "", norm(title))
    title_fields = labelled_dates(title_clean)
    for role in info:
        if labelled[role]:
            info[role] = labelled[role]
        if title_fields[role]:
            info[role].extend(title_fields[role])
    # Remove duplicate inferred years when an explicitly dated equivalent
    # month/day is present in the same role, without changing other dates.
    for role, values in info.items():
        confirmed = {(d.month,d.day) for d,k in values if k}
        info[role] = [(d,k) for d,k in values if k or (d.month,d.day) not in confirmed]
    return {k: unique_dates(v) for k, v in info.items()}


def get_page(url):
    links, body, h1, base = _old_get_page(url)

    page_reason = evidence(h1) or evidence(body)

    if not is_listing(base, h1) and page_reason:
        for title, link in links:

            if not APP_WORDS.search(title):
                continue

            if not evidence(title) and not re.search(
                r"(?:無料招待|観戦招待|観戦無料)",
                page_reason
            ):
                continue

            if re.search(
                r"退会|取消|キャンセル|変更|ログイン",
                title
            ):
                continue

            APPLICATIONS.setdefault(
                (base, link),
                (h1 or "公式案内ページ", title)
            )

    return links, body, h1, base


def main():
    print("Precision Add-on: Fee and Application Filter")

    APPLICATIONS.clear()

    _old_main()

    print("\n===== APPLICATION LINKS =====")
    print("申込リンク候補:", len(APPLICATIONS))

    for (source, link), (title, label) in list(
        APPLICATIONS.items()
    )[:30]:

        print("\n名称:", title)
        print("申込案内:", label)
        print("公式案内URL:", source)
        print("申込先URL:", link)
        print("受付状況: 未確認")

    print("\n===== APPLICATION END =====")

# Save structured data for the web app
import json
import hashlib
from pathlib import Path


def save_results(candidates, connected, page_count, collector_state=None):
    if connected == 0:
        return

    rows = []
    excluded = {
        "応募締切済候補",
        "過去開催候補"
    }

    def pack_dates(values):
        return [
            {
                "date": d.isoformat(),
                "year_confirmed": bool(known)
            }
            for d, known in values
        ]

    for url, item in candidates.items():
        if item["status"] in excluded:
            continue

        if urlparse(url).scheme not in ("http", "https"):
            continue

        links = []

        for (source, link), (_, label) in APPLICATIONS.items():
            if source != url:
                continue

            if urlparse(link).scheme not in ("http", "https"):
                continue

            links.append({
                "label": label,
                "url": link
            })

        info = item["info"]

        rows.append({
            "id": hashlib.sha256(
                url.encode("utf-8")
            ).hexdigest()[:20],
            "region": item["region"],
            "source": item["source"],
            "title": item["title"],
            "reason": item["reason"],
            "url": url,
            "event_dates": pack_dates(info["events"]),
            "start_dates": pack_dates(info["starts"]),
            "deadline_dates": pack_dates(info["deadlines"]),
            "application_links": links,
            "status": item["status"],
            "body_checked": item["checked"],
            "last_observed": item.get("last_observed", TODAY.isoformat()),
            "carried_from_previous": item.get("carried",False),
            "verified": False
        })

    payload = {
        "schema_version": 1,
        "updated_at": datetime.now(
            ZoneInfo("Asia/Tokyo")
        ).isoformat(timespec="seconds"),
        "source_total": len(SOURCES),
        "source_connected": connected,
        "pages_checked": page_count,
        "candidate_count": len(rows),
        "items": rows,
        "collector_state": collector_state or {"version":1,"pending_pdfs":[],"recent_pdfs":[]}
    }

    path = Path("auto-results.json")
    temp = path.with_suffix(".tmp")

    temp.write_text(
        json.dumps(
            payload,
            ensure_ascii=False,
            indent=2
        ) + "\n",
        encoding="utf-8"
    )

    temp.replace(path)

    print("\n[JSON SAVED]", path, len(rows), "件")


if __name__ == "__main__":
    main()
