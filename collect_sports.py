from datetime import datetime
from zoneinfo import ZoneInfo

def main():
    now = datetime.now(ZoneInfo("Asia/Tokyo"))

    print("Kansai Sports Collector")
    print(now.strftime("%Y-%m-%d %H:%M:%S"))
    print("Collector test completed")

if __name__ == "__main__":
    main()
