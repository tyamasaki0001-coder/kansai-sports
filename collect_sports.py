from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen

SOURCES = {
    "大阪府": "https://www.pref.osaka.lg.jp/",
    "兵庫県": "https://web.pref.hyogo.lg.jp/",
    "京都府": "https://www.pref.kyoto.jp/",
    "奈良県": "https://www.pref.nara.jp/",
    "滋賀県": "https://www.pref.shiga.lg.jp/",
    "和歌山県": "https://www.pref.wakayama.lg.jp/",
}

def main():
    now = datetime.now(ZoneInfo("Asia/Tokyo"))
    print("Kansai Sports Collector")
    print(now.strftime("%Y-%m-%d %H:%M:%S"))

    success = 0

    for name, url in SOURCES.items():
        try:
            request = Request(
                url,
                headers={"User-Agent": "KansaiSportsCollector/1.0"}
            )
            with urlopen(request, timeout=15) as response:
                data = response.read()
                print(f"[OK] {name}: {len(data)} bytes")
                success += 1
        except Exception as e:
            print(f"[ERROR] {name}: {e}")

    print(f"Connection result: {success}/{len(SOURCES)}")

    if success != len(SOURCES):
        raise SystemExit(1)

if __name__ == "__main__":
    main()
