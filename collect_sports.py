from datetime import datetime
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
    "ボウリング", "馬術", "パラスポーツ"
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

AGENT = "KansaiSportsCollector/1.0"
ROBOTS = {}
LAST_ACCESS = {}
MAX_PAGES = 20
MAX_DEPTH = 3


def normalize(text):
    return unicodedata.normalize(
        "NFKC", text
    )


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

        if tag in ("p", "div", "br", "li", "tr"):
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
        self, req, fp, code, msg, headers, newurl
    ):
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
        html = data.decode(charset, errors="replace")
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
        full = urldefrag(urljoin(base, href))[0]

        if urlparse(full).scheme in ("http", "https"):
            links.append((title, full))

    body = normalize(" ".join(parser.parts))

    return links, body


def find_evidence(text):
    text = normalize(text)

    for line in re.split(r"[\n。！？]", text):
        line = " ".join(line.split())
        compact = re.sub(r"\s+", "", line)

        if contains(compact, EXCLUDE):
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


def extract_dates(text):
    pattern = (
        r"(?:(?:20\d{2}年|令和\d+年)\s*)?"
        r"\d{1,2}月\s*\d{1,2}日"
        r"|20\d{2}[/-]\d{1,2}[/-]\d{1,2}"
    )

    dates = re.findall(pattern, text)

    return list(dict.fromkeys(dates))[:10]


def extract_deadlines(text):
    results = []

    for line in re.split(r"[\n。]", text):
        if contains(
            line,
            ["締切", "締め切り", "応募期限",
             "申込期限", "募集期間", "申込期間"]
        ):
            dates = extract_dates(line)

            for date in dates:
                if date not in results:
                    results.append(date)

    return results[:5]


def main():
    now = datetime.now(ZoneInfo("Asia/Tokyo"))

    print("Kansai Sports Collector")
    print("Precision Search Edition")
    print(now.strftime("%Y-%m-%d %H:%M:%S"))

    success = 0
    total_pages = 0
    candidates = {}
    related = set()

    def add_candidate(name, title, url, reason, body):
        if url in candidates:
            return

        candidates[url] = {
            "region": name,
            "title": title,
            "reason": reason,
            "dates": extract_dates(body),
            "deadlines": extract_deadlines(body)
        }

        print("[CANDIDATE]", title)
        print("[REASON]", reason)
        print(url)

    for name, start in SOURCES.items():
        print("\n--- " + name + " ---")

        queue = deque([(start, 0, name)])
        visited = {start}
        checked = 0
        attempts = 0
        local_related = set()
        before = len(candidates)

        while queue and attempts < MAX_PAGES:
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
                if not contains(page_title, EXCLUDE):
                    evidence = find_evidence(body)

                    if evidence and contains(
                        page_title, SPORTS
                    ):
                        add_candidate(
                            name, page_title,
                            url, evidence, body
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
                        evidence, title
                    )

                if depth >= MAX_DEPTH:
                    continue

                if link in visited:
                    continue

                if urlparse(link).netloc != urlparse(start).netloc:
                    continue

                if urlparse(link).path.lower().endswith(
                    (".pdf", ".zip", ".xlsx", ".docx",
                     ".jpg", ".png", ".mp4")
                ):
                    continue

                visited.add(link)

                priority = 2

                if evidence:
                    priority = 0
                elif contains(title, WATCH):
                    priority = 1

                next_pages.append(
                    (priority, link, depth + 1, title)
                )

            next_pages.sort(key=lambda x: x[0])

            for _, link, level, title in next_pages:
                queue.append((link, level, title))

        print("[SUMMARY]", name)
        print("Pages checked:", checked)
        print("Sports links:", len(local_related))
        print("Free candidates:", len(candidates) - before)

    print("\n===== FINAL RESULT =====")
    print("Connection result:", str(success) + "/6")
    print("Total pages checked:", total_pages)
    print("Total sports links:", len(related))
    print("Total candidate links:", len(candidates))

    print("\n===== CANDIDATE LIST =====")

    if not candidates:
        print("No candidates found")

    for number, (url, item) in enumerate(
        candidates.items(), 1
    ):
        print("\nNo.", number)
        print("地域:", item["region"])
        print("名称:", item["title"])
        print("検出理由:", item["reason"])
        print(
            "日付候補:",
            ", ".join(item["dates"]) or "未確認"
        )
        print(
            "締切候補:",
            ", ".join(item["deadlines"]) or "未確認"
        )
        print("URL:", url)
        print("状態: 要確認")

    print("\n===== END =====")

    if success == 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()