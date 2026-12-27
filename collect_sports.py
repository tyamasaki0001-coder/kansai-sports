from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen
from urllib.request import HTTPRedirectHandler, build_opener
from urllib.parse import urljoin, urlparse, urldefrag
from urllib.robotparser import RobotFileParser
from html.parser import HTMLParser
from collections import deque, Counter
import re
import time
import unicodedata

SOURCES = [
    ("大阪府", "スポーツ大阪",
     "https://sports.pref.osaka.jp/"),
    ("兵庫県", "神戸ストークス",
     "https://www.storks.jp/news/?contents_type=4"),
    ("京都府", "京都ハンナリーズ",
     "https://hannaryz.jp/news/"),
    ("奈良県", "奈良クラブ",
     "https://naraclub.jp/news"),
    ("滋賀県", "滋賀レイクス市民招待",
     "https://shigalakes.com/ticket/citizen_invitation/"),
    ("和歌山県", "アルテリーヴォ和歌山",
     "https://www.arterivo.com/news/"),
    ("大阪府", "大阪市競技スポーツ",
     "https://www.city.osaka.lg.jp/keizaisenryaku/category/3021-5-6-0-0-0-0-0-0-0.html"),
    ("関西全域", "関西学生サッカー連盟",
     "https://www.jufa-kansai.jp/"),
    ("滋賀県", "滋賀レイクス",
     "https://shigalakes.com/news/"),
    ("大阪府", "大阪府公式",
     "https://www.pref.osaka.lg.jp/"),
    ("兵庫県", "兵庫県公式",
     "https://web.pref.hyogo.lg.jp/"),
    ("京都府", "京都府公式",
     "https://www.pref.kyoto.jp/"),
    ("奈良県", "奈良県公式",
     "https://www.pref.nara.jp/"),
    ("滋賀県", "滋賀県公式",
     "https://www.pref.shiga.lg.jp/"),
    ("和歌山県", "和歌山県公式",
     "https://www.pref.wakayama.lg.jp/")
]

SPORTS = [
    "スポーツ", "体育", "競技", "観戦",
    "サッカー", "野球", "バスケット",
    "バレー", "ラグビー", "陸上",
    "テニス", "卓球", "柔道", "剣道",
    "水泳", "バドミントン", "ハンドボール",
    "ホッケー", "相撲", "レスリング",
    "アーチェリー", "体操", "ボクシング",
    "フェンシング", "自転車", "スケート",
    "アメフト", "フットサル", "ソフトボール",
    "試合", "選手権", "リーグ", "大会",
    "ゴルフ", "空手", "ボウリング", "馬術",
    "パラスポーツ", "駅伝", "マラソン",
    "ローイング", "カヌー", "セーリング",
    "ホームゲーム", "ホーム戦",
    "キックオフ", "対戦", "招待デー",
    "チケット", "市民招待", "府民招待"
]

FREE = [
    "観戦無料", "無料観戦", "無料招待",
    "観戦招待", "入場無料", "入場料無料",
    "観戦料無料", "観覧無料", "観戦自由",
    "入場自由", "入場料不要", "観戦料不要",
    "無料で観戦", "無料でご観戦",
    "無料でご招待", "無料・有観客",
    "観戦チケットプレゼント",
    "市民招待", "町民招待", "府民招待"
]

EXCLUDE = [
    "予防接種", "抗体検査",
    "業務委託", "入札", "プロポーザル",
    "表敬訪問", "無料相談", "健康診断",
    "講演会", "無料体験", "スポーツ教室",
    "選手育成", "タレント発掘",
    "指導者講習", "ボランティア募集",
    "スポーツ体験", "パブリックコメント",
    "オーディション", "選手募集",
    "試合結果", "実施レポート",
    "グッズ販売", "契約更新", "移籍",
    "写真撮影", "サイン会",
    "無料配信", "配信のみ"
]

EVENT_WORDS = [
    "開催日", "開催日時", "開催期間",
    "試合日", "試合日時", "対象試合",
    "競技日程", "大会日程", "試合日程",
    "開催予定", "日時", "キックオフ",
    "試合開始", "TIP OFF"
]

DEADLINE_WORDS = [
    "締切", "締め切り", "応募期限",
    "申込期限", "申込み期限",
    "申込締切", "応募締切",
    "申請期限", "受付期限"
]

PERIOD_WORDS = [
    "募集期間", "申込期間",
    "応募期間", "受付期間",
    "申込受付期間", "応募受付期間"
]

START_WORDS = [
    "応募開始", "募集開始",
    "受付開始", "申込開始"
]

UPDATE_WORDS = [
    "更新日", "掲載日", "公開日",
    "発表日", "最終更新"
]

AGENT = "KansaiSportsCollector/1.0"
ROBOTS = {}
LAST_ACCESS = {}

MAX_PAGES = 12
MAX_DEPTH = 3
MAX_RUNTIME = 210

TODAY = datetime.now(
    ZoneInfo("Asia/Tokyo")
).date()

LIMIT_DATE = TODAY + timedelta(days=90)

DATE_PATTERN = re.compile(
    r"(?:(?P<y>20\d{2})\s*年\s*"
    r"|令和\s*(?P<r>元|\d+)\s*年\s*)?"
    r"(?P<m>\d{1,2})\s*月\s*"
    r"(?P<d>\d{1,2})\s*日"
    r"|(?P<ys>20\d{2})[/-]"
    r"(?P<ms>\d{1,2})[/-]"
    r"(?P<ds>\d{1,2})"
)


def normalize(text):
    return unicodedata.normalize("NFKC", text)


def contains(text, words):
    return any(word in text for word in words)


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.parts = []
        self.href = None
        self.anchor = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden += 1

        if tag == "a":
            self.href = dict(attrs).get("href")
            self.anchor = []

        if tag in (
            "p", "div", "br", "li", "tr",
            "h1", "h2", "h3", "dt", "dd"
        ):
            self.parts.append("\n")

    def handle_data(self, data):
        if self.hidden:
            return

        self.parts.append(data)

        if self.href:
            self.anchor.append(data)

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.hidden = max(0, self.hidden - 1)

        if tag == "a":
            if self.href:
                title = " ".join(
                    "".join(self.anchor).split()
                )

                if title:
                    self.links.append(
                        (normalize(title), self.href)
                    )

            self.href = None
            self.anchor = []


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
                print("[ROBOTS ERROR]", root, e)
                ROBOTS[root] = None
                return False

        ROBOTS[root] = rp

    rp = ROBOTS[root]

    return bool(
        rp and rp.can_fetch(AGENT, url)
    )


def wait_access(url):
    p = urlparse(url)
    root = p.scheme + "://" + p.netloc
    rp = ROBOTS.get(root)

    delay = 2

    if rp:
        delay = max(
            delay,
            rp.crawl_delay(AGENT) or 0
        )

        rate = rp.request_rate(AGENT)

        if rate and rate.requests:
            delay = max(
                delay,
                rate.seconds / rate.requests
            )

    if delay > 20:
        raise RuntimeError(
            "Crawl delay too long for this run"
        )

    elapsed = time.monotonic() - LAST_ACCESS.get(
        root, 0
    )

    if elapsed < delay:
        time.sleep(delay - elapsed)

    LAST_ACCESS[root] = time.monotonic()


class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(
        self, req, fp, code, msg,
        headers, newurl
    ):
        if urlparse(newurl).scheme not in (
            "http", "https"
        ):
            raise RuntimeError(
                "Unsupported redirect"
            )

        if not allowed(newurl):
            raise RuntimeError(
                "Redirect restricted by robots.txt"
            )

        wait_access(newurl)

        return super().redirect_request(
            req, fp, code, msg,
            headers, newurl
        )


OPENER = build_opener(SafeRedirect())


def get_page(url):
    if not allowed(url):
        raise RuntimeError(
            "robots.txt restricted or unavailable"
        )

    wait_access(url)

    req = Request(
        url,
        headers={"User-Agent": AGENT}
    )

    with OPENER.open(req, timeout=8) as response:
        content_type = response.headers.get_content_type()

        if content_type not in (
            "text/html", "application/xhtml+xml"
        ):
            raise RuntimeError("Not an HTML page")

        data = response.read(3000000)
        charset = response.headers.get_content_charset()
        base = response.geturl()

    if charset:
        html = data.decode(
            charset, errors="replace"
        )
    else:
        try:
            html = data.decode("utf-8")
        except UnicodeDecodeError:
            html = data.decode(
                "cp932", errors="replace"
            )

    parser = PageParser()
    parser.feed(html)

    links = []

    for title, href in parser.links:
        full = urldefrag(
            urljoin(base, href)
        )[0]

        if urlparse(full).scheme in (
            "http", "https"
        ):
            links.append((title, full))

    body = normalize(" ".join(parser.parts))

    return links, body


def find_evidence(text):
    for line in re.split(
        r"[\n。！？]", normalize(text)
    ):
        compact = re.sub(r"\s+", "", line)

        if contains(compact, EXCLUDE):
            continue

        if "無料ではありません" in compact:
            continue

        for word in FREE:
            if word in compact:
                pos = compact.index(word)

                return compact[
                    max(0, pos - 60):pos + 80
                ]

        match = re.search(
            r"(観戦|観覧|入場|チケット).{0,20}無料"
            r"|無料.{0,20}(観戦|観覧|入場|チケット)",
            compact
        )

        if match:
            return compact[
                max(0, match.start() - 40):
                match.end() + 40
            ]

    return ""


def extract_dates(text):
    text = normalize(text)
    results = []
    prev = None
    end = 0

    for match in DATE_PATTERN.finditer(text):
        g = match.groupdict()

        y = g["y"] or g["ys"]
        m = int(g["m"] or g["ms"])
        d = int(g["d"] or g["ds"])

        if g["r"]:
            y = 2018 + (
                1 if g["r"] == "元"
                else int(g["r"])
            )

        explicit = y is not None

        bridge = text[end:match.start()]

        if (
            not explicit
            and prev
            and prev[1]
            and re.fullmatch(
                r"\s*(?:\([^)]*\))?\s*"
                r"(?:[-–—~〜～]|から|・|、|及び|および|と)"
                r"\s*",
                bridge
            )
        ):
            rollover = (
                m < prev[0].month
                and bool(
                    re.search(
                        r"[-–—~〜～]|から",
                        bridge
                    )
                )
            )

            y = prev[0].year + int(rollover)
            explicit = True

        try:
            if explicit:
                selected = date(int(y), m, d)
            else:
                possible = []

                for year in range(
                    TODAY.year - 1,
                    TODAY.year + 2
                ):
                    try:
                        possible.append(
                            date(year, m, d)
                        )
                    except ValueError:
                        pass

                if not possible:
                    continue

                selected = min(
                    possible,
                    key=lambda v: abs(
                        (v - TODAY).days
                    )
                )

        except ValueError:
            continue

        prev = (selected, explicit)
        end = match.end()

        if prev not in results:
            results.append(prev)

    return results


def extract_context_dates(text):
    lines = [
        line.strip()
        for line in re.split(
            r"[\n。！？]", normalize(text)
        )
        if line.strip()
    ]

    events = []
    deadlines = []
    starts = []

    all_labels = (
        EVENT_WORDS + DEADLINE_WORDS
        + PERIOD_WORDS + START_WORDS
        + UPDATE_WORDS
    )

    for i, line in enumerate(lines):

        if contains(line, UPDATE_WORDS):
            continue

        period = contains(
            line, PERIOD_WORDS
        )

        deadline = contains(
            line, DEADLINE_WORDS
        )

        start = contains(
            line, START_WORDS
        )

        event = contains(
            line, EVENT_WORDS
        )

        if not (
            period or deadline or start or event
        ):
            if re.search(
                r"開催される|開催します|開催予定",
                line
            ):
                event = True
            else:
                continue

        dates = extract_dates(line)

        if not dates and i + 1 < len(lines):
            next_line = lines[i + 1]

            if (
                not contains(next_line, all_labels)
                and DATE_PATTERN.match(next_line)
            ):
                dates = extract_dates(next_line)

        if period:
            if len(dates) == 2:
                starts.append(dates[0])
                deadlines.append(dates[1])

        elif deadline and not event:
            deadlines.extend(dates)

        elif start and not event:
            starts.extend(dates)

        elif event and not deadline and not start:
            events.extend(dates)

    return {
        "events": list(dict.fromkeys(events)),
        "deadlines": list(dict.fromkeys(deadlines)),
        "starts": list(dict.fromkeys(starts))
    }


def classify(info):
    events = info["events"]
    deadlines = info["deadlines"]
    starts = info["starts"]

    complete_events = (
        bool(events)
        and all(known for _, known in events)
    )

    complete_deadlines = (
        bool(deadlines)
        and all(known for _, known in deadlines)
    )

    complete_starts = (
        bool(starts)
        and all(known for _, known in starts)
    )

    if complete_events:
        if max(d for d, _ in events) < TODAY:
            return "過去開催候補"

    if complete_deadlines:
        if max(d for d, _ in deadlines) < TODAY:
            return "応募締切済候補"

    if complete_starts:
        if min(d for d, _ in starts) > TODAY:
            return "受付開始前候補"

    if complete_deadlines:
        if max(d for d, _ in deadlines) >= TODAY:
            if not starts or complete_starts:
                return "応募期限内候補"

    if complete_events:
        if any(
            TODAY <= d <= LIMIT_DATE
            for d, _ in events
        ):
            return "今後90日以内"

        if min(d for d, _ in events) > LIMIT_DATE:
            return "90日より先"

    return "日付要確認"


def show_dates(items):
    if not items:
        return "未確認"

    return ", ".join(
        d.isoformat() + (
            "" if known else "（年推定）"
        )
        for d, known in items
    )


def priority(title):
    if find_evidence(title):
        return 0

    if contains(
        title,
        ["観戦", "招待", "チケット",
         "ホームゲーム", "試合日程"]
    ):
        return 1

    return 2


def main():
    started = time.monotonic()

    print("Kansai Sports Collector")
    print("Expanded Search Edition")
    print(
        "Search period:",
        TODAY, "-", LIMIT_DATE
    )
    print("Sources:", len(SOURCES))

    candidates = {}
    related = set()
    fetched = {}
    total_pages = 0

    states = []

    for region, name, url in SOURCES:
        states.append({
            "region": region,
            "name": name,
            "url": url,
            "host": urlparse(url).netloc,
            "queue": deque([(url, 0, name)]),
            "visited": {url},
            "attempts": 0,
            "checked": 0,
            "connected": False
        })

    def add_candidate(
        state, title, url,
        reason, body, checked
    ):
        old = candidates.get(url)

        if old and (
            old["checked"] or not checked
        ):
            return

        info = extract_context_dates(body)

        candidates[url] = {
            "region": state["region"],
            "source": state["name"],
            "title": title,
            "reason": reason,
            "info": info,
            "dates": extract_dates(body)[:15],
            "checked": checked,
            "status": classify(info)
        }

    while (
        time.monotonic() - started
        < MAX_RUNTIME
    ):
        active = False

        for s in states:

            if (
                time.monotonic() - started
                >= MAX_RUNTIME
            ):
                break

            if not s["queue"]:
                continue

            if s["attempts"] >= MAX_PAGES:
                continue

            active = True

            url, depth, title = (
                s["queue"].popleft()
            )

            s["attempts"] += 1

            try:
                if url in fetched:
                    links, body = fetched[url]
                else:
                    links, body = get_page(url)
                    fetched[url] = (links, body)
                    total_pages += 1

            except Exception as e:
                print("[SKIP]", s["name"], e)
                continue

            s["checked"] += 1

            if depth == 0:
                s["connected"] = True

            print("[PAGE]", s["name"], title)

            if depth > 0 or "市民招待" in title:
                evidence = find_evidence(body)

                if evidence and not contains(
                    title, EXCLUDE
                ):
                    add_candidate(
                        s, title, url,
                        evidence,
                        title + "\n" + body,
                        True
                    )

            next_pages = []

            for link_title, link in links:

                if contains(
                    link_title, EXCLUDE
                ):
                    continue

                evidence = find_evidence(
                    link_title
                )

                if not (
                    contains(link_title, SPORTS)
                    or evidence
                ):
                    continue

                related.add(link)

                if evidence:
                    add_candidate(
                        s, link_title, link,
                        evidence, link_title,
                        False
                    )

                if depth >= MAX_DEPTH:
                    continue

                if link in s["visited"]:
                    continue

                if (
                    urlparse(link).netloc
                    != s["host"]
                ):
                    continue

                if urlparse(link).path.lower().endswith(
                    (".pdf", ".zip", ".xlsx",
                     ".docx", ".jpg", ".png",
                     ".mp4")
                ):
                    continue

                s["visited"].add(link)

                next_pages.append((
                    priority(link_title),
                    link, depth + 1,
                    link_title
                ))

            next_pages.sort(
                key=lambda v: v[0]
            )

            for _, link, level, text in next_pages:
                s["queue"].append(
                    (link, level, text)
                )

        if not active:
            break

    connected = sum(
        s["connected"] for s in states
    )

    print("\n===== SOURCE SUMMARY =====")

    for s in states:
        print(
            s["region"], s["name"],
            "成功" if s["connected"]
            else "未取得",
            "Pages:", s["checked"]
        )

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
        item["status"]
        for item in candidates.values()
    )

    print("\n===== FINAL RESULT =====")

    print(
        "Connection result:",
        str(connected) + "/" + str(len(SOURCES))
    )

    print("Total pages checked:", total_pages)
    print("Total sports links:", len(related))
    print("Total candidate links:", len(candidates))

    for group in groups:
        print(group + ":", counts[group])

    print("\n===== CANDIDATE LIST =====")

    excluded = [
        "過去開催候補",
        "応募締切済候補"
    ]

    number = 0

    for group in groups:

        if group in excluded:
            continue

        print("\n---", group, "---")

        for url, item in candidates.items():

            if item["status"] != group:
                continue

            number += 1
            info = item["info"]

            print("\nNo.", number)
            print("地域候補:", item["region"])
            print("情報源:", item["source"])
            print("名称:", item["title"])
            print("検出理由:", item["reason"])

            print(
                "開催日候補:",
                show_dates(info["events"])
            )

            print(
                "応募開始候補:",
                show_dates(info["starts"])
            )

            print(
                "応募締切候補:",
                show_dates(info["deadlines"])
            )

            print(
                "その他の日付候補:",
                show_dates(item["dates"])
            )

            print(
                "本文取得:",
                "済" if item["checked"]
                else "未確認"
            )

            print("URL:", url)
            print("判定:", item["status"])
            print("状態: 公式情報の確認が必要")

    print("\n===== EXCLUDED LIST =====")

    for url, item in candidates.items():
        if item["status"] in excluded:
            print(
                item["status"], item["title"]
            )
            print(url)

    print("\n===== END =====")

    if connected == 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()