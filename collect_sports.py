from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen, HTTPRedirectHandler, build_opener
from urllib.parse import urljoin, urlparse, urldefrag
from urllib.robotparser import RobotFileParser
from html.parser import HTMLParser
from collections import deque
import re
import time
import unicodedata

SOURCES = {
    "大阪府": "https://www.pref.osaka.lg.jp/",
    "兵庫県": "https://web.pref.hyogo.lg.jp/",
    "京都府": "https://www.pref.kyoto.jp/",
    "奈良県": "https://www.pref.nara.jp/",
    "滋賀県": "https://www.pref.shiga.lg.jp/",
    "和歌山県": "https://www.pref.wakayama.lg.jp/",
}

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
    "アイスホッケー", "ゴルフ", "空手",
    "ボウリング", "馬術", "パラスポーツ",
    "駅伝", "マラソン", "ローイング",
    "カヌー", "セーリング"
]

FREE = [
    "観戦無料", "無料観戦",
    "無料招待", "観戦招待",
    "入場無料", "入場料無料",
    "観戦料無料", "観覧無料",
    "観戦自由", "入場自由",
    "入場料不要", "観戦料不要",
    "観戦チケットプレゼント"
]

WATCH = [
    "観戦", "観覧", "入場",
    "チケット", "観客", "招待"
]

EXCLUDE = [
    "予防接種", "抗体検査",
    "業務委託", "入札",
    "プロポーザル", "表敬訪問",
    "無料相談", "健康診断",
    "講演会", "無料体験",
    "スポーツ教室", "選手育成",
    "タレント発掘", "指導者講習",
    "ボランティア募集",
    "スポーツ体験", "パブリックコメント"
]

EVENT_WORDS = [
    "開催日", "開催日時", "開催期間",
    "試合日", "試合日時",
    "競技日程", "大会日程",
    "開催予定", "試合開催",
    "日時", "試合日程"
]

DEADLINE_WORDS = [
    "締切", "締め切り",
    "応募期限", "申込期限",
    "申込み期限", "申込締切",
    "応募締切", "募集期間",
    "申込期間", "応募期間",
    "受付期間"
]

START_WORDS = [
    "応募開始", "募集開始",
    "受付開始", "申込開始"
]

UPDATE_WORDS = [
    "更新日", "掲載日",
    "公開日", "発表日",
    "最終更新"
]

AGENT = "KansaiSportsCollector/1.0"
ROBOTS = {}
LAST_ACCESS = {}

MAX_PAGES = 20
MAX_DEPTH = 3
LOOK_AHEAD_DAYS = 90
MAX_RUNTIME = 230

TODAY = datetime.now(
    ZoneInfo("Asia/Tokyo")
).date()

LIMIT_DATE = TODAY + timedelta(
    days=LOOK_AHEAD_DAYS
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
            "p", "div", "br", "li",
            "tr", "h1", "h2", "h3", "dt", "dd"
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

            with urlopen(req, timeout=10) as r:
                rp.parse(
                    r.read().decode(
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

    if rp is None:
        return False

    return rp.can_fetch(AGENT, url)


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
            req, fp, code, msg, headers, newurl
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

    with OPENER.open(req, timeout=15) as response:
        content_type = response.headers.get_content_type()

        if content_type not in (
            "text/html",
            "application/xhtml+xml"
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
    text = normalize(text)

    for line in re.split(r"[\n。！？]", text):
        compact = re.sub(r"\s+", "", line)

        if contains(compact, EXCLUDE):
            continue

        if contains(
            compact,
            ["配信のみ", "無料配信", "無料ではありません"]
        ):
            continue

        for word in FREE:
            if word in compact:
                pos = compact.index(word)

                return compact[
                    max(0, pos - 50):pos + 80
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


DATE_PATTERN = re.compile(
    r"(?:(?P<year>20\d{2})年\s*"
    r"|令和(?P<era>元|\d+)年\s*)?"
    r"(?P<month>\d{1,2})月\s*"
    r"(?P<day>\d{1,2})日"
    r"|(?P<year2>20\d{2})[/-]"
    r"(?P<month2>\d{1,2})[/-]"
    r"(?P<day2>\d{1,2})"
)


def extract_dates(text):
    results = []

    for match in DATE_PATTERN.finditer(
        normalize(text)
    ):
        g = match.groupdict()

        year = g["year"] or g["year2"]
        month = g["month"] or g["month2"]
        day = g["day"] or g["day2"]

        if g["era"]:
            era = (
                1 if g["era"] == "元"
                else int(g["era"])
            )
            year = str(2018 + era)

        explicit = year is not None

        if explicit:
            years = [int(year)]
        else:
            years = [
                TODAY.year - 1,
                TODAY.year,
                TODAY.year + 1
            ]

        possible = []

        for y in years:
            try:
                possible.append(
                    date(y, int(month), int(day))
                )
            except ValueError:
                continue

        if not possible:
            continue

        selected = min(
            possible,
            key=lambda x: abs(
                (x - TODAY).days
            )
        )

        item = (
            selected.isoformat(),
            explicit
        )

        if item not in results:
            results.append(item)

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

    for i, line in enumerate(lines):
        if contains(line, UPDATE_WORDS):
            continue

        is_deadline = contains(
            line, DEADLINE_WORDS
        )

        is_start = contains(
            line, START_WORDS
        )

        is_event = contains(
            line, EVENT_WORDS
        )

        if not (
            is_deadline or is_start or is_event
        ):
            continue

        dates = extract_dates(line)

        if not dates and i + 1 < len(lines):
            next_line = lines[i + 1]

            if not contains(
                next_line,
                UPDATE_WORDS
                + DEADLINE_WORDS
                + START_WORDS
                + EVENT_WORDS
            ):
                if DATE_PATTERN.match(next_line):
                    dates = extract_dates(next_line)

        if sum([
            is_deadline,
            is_start,
            is_event
        ]) > 1:
            continue

        if is_deadline:
            if dates:
                if contains(
                    line,
                    ["募集期間", "応募期間",
                     "受付期間", "申込期間"]
                ):
                    if len(dates) == 2:
                        starts.append(dates[0])
                        deadlines.append(dates[1])
                else:
                    deadlines.extend(dates)

        elif is_start:
            starts.extend(dates)

        elif is_event:
            events.extend(dates)

    return {
        "events": list(dict.fromkeys(events)),
        "deadlines": list(dict.fromkeys(deadlines)),
        "starts": list(dict.fromkeys(starts))
    }


def date_classification(info):
    events = info["events"]
    deadlines = info["deadlines"]
    starts = info["starts"]

    confirmed_events = [
        date.fromisoformat(d)
        for d, explicit in events
        if explicit
    ]

    confirmed_deadlines = [
        date.fromisoformat(d)
        for d, explicit in deadlines
        if explicit
    ]

    complete_events = (
        bool(events)
        and all(explicit for _, explicit in events)
    )

    complete_deadlines = (
        bool(deadlines)
        and all(
            explicit for _, explicit in deadlines
        )
    )

    complete_starts = (
        bool(starts)
        and all(explicit for _, explicit in starts)
    )

    if complete_events:
        if max(confirmed_events) < TODAY:
            return "過去開催候補"

    if complete_deadlines:
        if max(confirmed_deadlines) < TODAY:
            return "応募締切済候補"

    if complete_starts:
        if min(
            date.fromisoformat(d)
            for d, _ in starts
        ) > TODAY:
            return "受付開始前候補"

    if complete_deadlines:
        if max(confirmed_deadlines) >= TODAY:
            return "応募期限内候補"

    if complete_events:
        if any(
            TODAY <= d <= LIMIT_DATE
            for d in confirmed_events
        ):
            return "今後90日以内"

        if min(confirmed_events) > LIMIT_DATE:
            return "90日より先"

    return "日付要確認"


def show_dates(items):
    if not items:
        return "未確認"

    return ", ".join(
        d if explicit
        else d + "（年推定）"
        for d, explicit in items
    )


def main():
    now = datetime.now(ZoneInfo("Asia/Tokyo"))
    started = time.monotonic()

    print("Kansai Sports Collector")
    print("Date Filter Edition")
    print(now.strftime("%Y-%m-%d %H:%M:%S"))
    print("Search period:", TODAY, "-", LIMIT_DATE)

    success = 0
    total_pages = 0
    candidates = {}
    related = set()

    def add_candidate(
        name, title, url, reason,
        body, body_checked
    ):
        old = candidates.get(url)

        if old and (
            old["body_checked"]
            or not body_checked
        ):
            return

        info = extract_context_dates(body)

        candidates[url] = {
            "region": name,
            "title": title,
            "reason": reason,
            "info": info,
            "dates": extract_dates(body)[:10],
            "body_checked": body_checked,
            "state": date_classification(info)
        }

        print("[CANDIDATE]", title)

    for name, start in SOURCES.items():
        print("\n--- " + name + " ---")

        queue = deque([(start, 0, name)])
        visited = {start}
        checked = 0
        attempts = 0
        local_related = set()

        while queue and attempts < MAX_PAGES:

            if (
                time.monotonic() - started
                > MAX_RUNTIME
            ):
                print("[LIMIT] Runtime limit reached")
                break

            url, depth, page_title = queue.popleft()
            attempts += 1

            try:
                links, body = get_page(url)

            except Exception as e:
                print("[SKIP]", url, e)
                continue

            checked += 1
            total_pages += 1

            if depth == 0:
                success += 1

            print("[PAGE]", depth, page_title)

            if depth > 0:
                if not contains(
                    page_title, EXCLUDE
                ):
                    evidence = find_evidence(body)

                    if evidence and contains(
                        page_title, SPORTS
                    ):
                        add_candidate(
                            name, page_title,
                            url, evidence, body,
                            True
                        )

            next_pages = []

            for title, link in links:
                if contains(title, EXCLUDE):
                    continue

                if not contains(title, SPORTS):
                    continue

                related.add(link)
                local_related.add(link)

                evidence = find_evidence(title)

                if evidence:
                    add_candidate(
                        name, title, link,
                        evidence, title, False
                    )

                if depth >= MAX_DEPTH:
                    continue

                if link in visited:
                    continue

                if (
                    urlparse(link).netloc
                    != urlparse(start).netloc
                ):
                    continue

                if urlparse(link).path.lower().endswith(
                    (".pdf", ".zip", ".xlsx",
                     ".docx", ".jpg", ".png",
                     ".mp4")
                ):
                    continue

                visited.add(link)

                priority = 2

                if evidence:
                    priority = 0
                elif contains(title, WATCH):
                    priority = 1

                next_pages.append(
                    (priority, link,
                     depth + 1, title)
                )

            next_pages.sort(
                key=lambda x: x[0]
            )

            for _, link, level, title in next_pages:
                queue.append(
                    (link, level, title)
                )

        print("[SUMMARY]", name)
        print("Pages checked:", checked)
        print("Sports links:", len(local_related))

    groups = [
        "応募期限内候補",
        "今後90日以内",
        "受付開始前候補",
        "日付要確認",
        "90日より先",
        "応募締切済候補",
        "過去開催候補"
    ]

    print("\n===== FINAL RESULT =====")
    print("Connection result:", str(success) + "/6")
    print("Total pages checked:", total_pages)
    print("Total sports links:", len(related))
    print("Total candidate links:", len(candidates))

    for group in groups:
        count = sum(
            1 for item in candidates.values()
            if item["state"] == group
        )

        print(group + ":", count)

    print("\n===== CANDIDATE LIST =====")

    number = 0

    for group in groups:
        if group in [
            "過去開催候補",
            "応募締切済候補"
        ]:
            continue

        print("\n---", group, "---")

        for url, item in candidates.items():
            if item["state"] != group:
                continue

            number += 1

            info = item["info"]

            print("\nNo.", number)
            print("地域:", item["region"])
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
            print("URL:", url)
            print("判定:", item["state"])
            print("状態: 公式情報の確認が必要")

    print("\n===== EXCLUDED LIST =====")

    for url, item in candidates.items():
        if item["state"] in [
            "過去開催候補",
            "応募締切済候補"
        ]:
            print(item["state"], item["title"])
            print(url)
            print(
                "開催日:",
                show_dates(item["info"]["events"])
            )
            print(
                "締切:",
                show_dates(item["info"]["deadlines"])
            )

    print("\n===== END =====")

    if success == 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()