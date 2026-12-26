
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen
from urllib.parse import urljoin, urlparse
from html.parser import HTMLParser

SOURCES = {
    "大阪府": "https://www.pref.osaka.lg.jp/",
    "兵庫県": "https://web.pref.hyogo.lg.jp/",
    "京都府": "https://www.pref.kyoto.jp/",
    "奈良県": "https://www.pref.nara.jp/",
    "滋賀県": "https://www.pref.shiga.lg.jp/",
    "和歌山県": "https://www.pref.wakayama.lg.jp/",
}

KEYWORDS = [
    "スポーツ", "観戦", "大会", "招待",
    "競技", "試合", "無料", "体育",
    "サッカー", "野球", "バスケット",
    "バレー", "ラグビー", "陸上"
]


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
        if tag == "a":
            if self.href:
                title = " ".join(
                    "".join(self.parts).split()
                )
                self.links.append((title, self.href))
            self.href = None
            self.parts = []


def main():
    now = datetime.now(ZoneInfo("Asia/Tokyo"))

    print("Kansai Sports Collector")
    print(now.strftime("%Y-%m-%d %H:%M:%S"))

    success = 0
    total = 0

    for name, url in SOURCES.items():
        print(f"\n--- {name} ---")

        try:
            request = Request(
                url,
                headers={
                    "User-Agent":
                    "KansaiSportsCollector/1.0"
                }
            )

            with urlopen(request, timeout=15) as response:
                data = response.read()
                charset = (
                    response.headers.get_content_charset()
                    or "utf-8"
                )
                html = data.decode(
                    charset, errors="replace"
                )
                base_url = response.geturl()

            parser = LinkParser()
            parser.feed(html)

            found = set()

            for title, href in parser.links:
                if not any(k in title for k in KEYWORDS):
                    continue

                link = urljoin(base_url, href)

                if urlparse(link).scheme not in (
                    "http", "https"
                ):
                    continue

                if link in found:
                    continue

                found.add(link)

                print(f"[LINK] {title}")
                print(link)

            success += 1
            total += len(found)

            print(f"Found: {len(found)} links")

        except Exception as e:
            print(f"[ERROR] {name}: {e}")

    print(f"\nConnection result: {success}/6")
    print(f"Total candidate links: {total}")


if __name__ == "__main__":
    main()
