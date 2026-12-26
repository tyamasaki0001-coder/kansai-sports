from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen
from urllib.parse import urljoin, urlparse, urldefrag
from html.parser import HTMLParser
from urllib.robotparser import RobotFileParser
import time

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
    "試合", "選手権", "リーグ"
]

FREE = [
    "無料", "招待", "入場自由",
    "観戦自由", "入場料不要",
    "観覧無料", "入場無料"
]

EXCLUDE = [
    "予防接種", "抗体検査", "風しん",
    "業務委託", "入札", "プロポーザル",
    "表敬訪問", "無料相談", "健康診断",
    "講演会", "無料体験"
]

AGENT = "KansaiSportsCollector/1.0"
ROBOTS = {}


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.href = None
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.href = dict(attrs).get("href")
            self.parts = []

    def handle_data(self, data):
        if self.href:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.href:
            title = " ".join(
                "".join(self.parts).split()
            )
            if title:
                self.links.append(
                    (title, self.href)
                )
            self.href = None
            self.parts = []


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
                return False

        ROBOTS[root] = rp

    return ROBOTS[root].can_fetch(AGENT, url)


def get_links(url):
    if not allowed(url):
        raise RuntimeError("robots.txt restricted or unavailable")

    req = Request(
        url,
        headers={"User-Agent": AGENT}
    )

    with urlopen(req, timeout=15) as response:
        data = response.read()
        charset = response.headers.get_content_charset()
        base = response.geturl()

    if charset:
        html = data.decode(charset, errors="replace")
    else:
        try:
            html = data.decode("utf-8")
        except UnicodeDecodeError:
            html = data.decode("cp932", errors="replace")

    parser = LinkParser()
    parser.feed(html)

    results = []

    for title, href in parser.links:
        full = urldefrag(urljoin(base, href))[0]
        if urlparse(full).scheme in ("http", "https"):
            results.append((title, full))

    return results


def contains(text, words):
    return any(word in text for word in words)


def main():
    now = datetime.now(ZoneInfo("Asia/Tokyo"))

    print("Kansai Sports Collector")
    print(now.strftime("%Y-%m-%d %H:%M:%S"))

    success = 0
    total = 0
    candidates = set()

    for name, url in SOURCES.items():
        print("\n--- " + name + " ---")

        try:
            links = get_links(url)
            success += 1
        except Exception as e:
            print("[ERROR]", e)
            continue

        pages = []
        visited = {url}

        for title, link in links:
            if contains(title, EXCLUDE):
                continue

            if contains(title, SPORTS):
                if contains(title, FREE):
                    if link not in candidates:
                        candidates.add(link)
                        print("[CANDIDATE]", title)
                        print(link)
                        total += 1

                if link not in visited:
                    if urlparse(link).netloc == urlparse(url).netloc:
                        if not urlparse(link).path.lower().endswith(".pdf"):
                            pages.append(link)
                            visited.add(link)

        for page in pages[:8]:
            time.sleep(1)

            try:
                sublinks = get_links(page)
            except Exception as e:
                print("[SKIP]", page, e)
                continue

            for title, link in sublinks:
                if contains(title, EXCLUDE):
                    continue

                if contains(title, SPORTS) and contains(title, FREE):
                    if link not in candidates:
                        candidates.add(link)
                        print("[CANDIDATE]", title)
                        print(link)
                        total += 1

    print("\nConnection result:", str(success) + "/6")
    print("Total candidate links:", total)

    if success == 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
