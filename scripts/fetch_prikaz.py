# president.az RSS-ni oxuyur; iyul 2027 prikazı çıxanda posts.json-a yazır və Telegram kanalına xəbər göndərir.
import json, os, re, html, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

RSS = "https://president.az/az/rss"
MUST = ["ehtiyata buraxılması", "2027-ci il iyulun"]   # başlıqda olmalıdır
TOKEN = os.environ.get("TG_TOKEN", "").strip()
CHAT = os.environ.get("TG_CHAT", "").strip()
SITE = os.environ.get("SITE_URL", "https://terxis-vusalhasanov.pages.dev")
TEST = os.environ.get("TG_TEST", "").lower() == "true"

def clean(s): return re.sub(r"\s+", " ", html.unescape(s or "")).strip()

def find_orders(xml_text):
    out = []
    for it in ET.fromstring(xml_text).iter("item"):
        title = clean(it.findtext("title"))
        if all(k.lower() in title.lower() for k in MUST):
            try: date = parsedate_to_datetime(it.findtext("pubDate")).date().isoformat()
            except Exception: date = ""
            out.append({"date": date, "title": title,
                        "text": clean(it.findtext("description")),
                        "link": clean(it.findtext("link"))})
    return out

def tg_send(text):
    if not TOKEN or not CHAT:
        print("Telegram: TG_TOKEN / TG_CHAT təyin edilməyib")
        return False
    req = urllib.request.Request(
        "https://api.telegram.org/bot%s/sendMessage" % TOKEN,
        data=json.dumps({"chat_id": CHAT, "text": text}).encode(),
        headers={"Content-Type": "application/json"})
    try:
        return bool(json.load(urllib.request.urlopen(req, timeout=30)).get("ok"))
    except Exception as e:
        print("Telegram xətası:", type(e).__name__, getattr(e, "code", ""))   # tokeni çap etmirik
        return False

def message(p):
    return "🔔 PRİKAZ ÇIXDI!\n\n%s\n\n📄 Sərəncam: %s\n⏳ Sayğac: %s" % (p["title"], p["link"], SITE)

def main():
    if TEST:
        ok = tg_send("✅ Test mesajı: Tərxis botu işləyir.\n" + SITE)
        print("Test mesajı:", "göndərildi" if ok else "GÖNDƏRİLMƏDİ (token və ya kanalı yoxla)")
        raise SystemExit(0 if ok else 1)
    req = urllib.request.Request(RSS, headers={"User-Agent": "Mozilla/5.0"})
    xml_text = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
    posts = json.load(open("posts.json", encoding="utf-8"))
    seen = {p["link"] for p in posts}
    for p in find_orders(xml_text):
        if p["link"] not in seen:
            p["tg"] = False          # Telegrama hələ göndərilməyib
            posts.append(p); print("TAPILDI:", p["title"])
    for p in posts:                  # göndərilməyənləri (və uğursuz olanları) göndər
        if p.get("tg") is False:
            if tg_send(message(p)):
                p["tg"] = True; print("Telegrama göndərildi")
            else:
                print("Telegram: göndərilmədi, növbəti işləmədə təkrar cəhd olunacaq")
    json.dump(posts, open("posts.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("RSS oxundu, postlar:", len(posts))

if __name__ == "__main__":
    main()
