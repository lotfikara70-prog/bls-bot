# يراقب صفحات الإعلانات العامة لمراكز BLS ويرسل تنبيها على تيليغرام
import os, json, time, pathlib, requests
from bs4 import BeautifulSoup

PAGES = {
    "الجزائر العاصمة": "https://algeria.blsspainvisa.com/algiers/",
    "وهران": "https://algeria.blsspainvisa.com/oran/",
}
KEYWORDS = ["appointment", "rendez-vous", "cita", "موعد", "مواعيد"]
STATE = pathlib.Path("state.json")
MAX_FAILS = 4  # تنبيه بعد هذا العدد من الإخفاقات المتتالية

def send(text):
    r = requests.post(
        f"https://api.telegram.org/bot{os.environ['BOT_TOKEN']}/sendMessage",
        data={"chat_id": os.environ["CHAT_ID"], "text": text[:4000]}, timeout=30)
    r.raise_for_status()

def fetch_lines(url):
    for attempt in range(3):
        try:
            r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
            r.raise_for_status()
            soup = BeautifulSoup(r.text, "html.parser")
            for tag in soup(["script", "style", "noscript"]):
                tag.decompose()
            lines = [" ".join(l.split()) for l in soup.get_text("\n").splitlines()]
            lines = list(dict.fromkeys(l for l in lines if l))
            if len(lines) < 10:
                raise ValueError("الصفحة غير مكتملة")
            return lines
        except (requests.RequestException, ValueError) as e:
            print(f"محاولة {attempt + 1} فشلت: {e}")
            time.sleep(10)
    return None

def check(name, url, data):
    lines = fetch_lines(url)
    if lines is None:
        data["fails"] = data.get("fails", 0) + 1
        if data["fails"] == MAX_FAILS:
            send(f"⚠️ تعذر فتح صفحة {name} عدة مرات. تحقق منها يدويا:\n{url}")
        return
    data["fails"] = 0
    if "lines" not in data:
        send(f"✅ بدأت مراقبة {name}")
    else:
        old = set(data["lines"])
        added = [l for l in lines if l not in old]
        if added:
            important = any(k in l.lower() for l in added for k in KEYWORDS)
            title = "🚨 إعلان يخص المواعيد" if important else "ℹ️ تغير في الصفحة"
            send(f"{title} ({name}):\n\n" + "\n".join(added) + f"\n\n{url}")
    data["lines"] = lines

def main():
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    for name, url in PAGES.items():
        check(name, url, state.setdefault(name, {}))
        STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")

if __name__ == "__main__":
    main()
