# president.az RSS-ni oxuyur; iyul 2027 prikazı çıxanda posts.json-a yazır və Telegram kanalına xəbər göndərir.
import json, os, re, html, urllib.request
import datetime as dt
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

RSS = "https://president.az/az/rss"
MUST = ["ehtiyata buraxılması", "2027-ci il iyulun"]   # başlıqda olmalıdır
TOKEN = os.environ.get("TG_TOKEN", "").strip()
CHAT = os.environ.get("TG_CHAT", "").strip()
SITE = os.environ.get("SITE_URL", "https://terxis-vusalhasanov.pages.dev")
TEST = os.environ.get("TG_TEST", "").strip().lower()   # "", "prikaz" (və ya "true") və ya "merhele"
if TEST in ("yox", "no", "false", "0"):
    TEST = ""

# --- Mərhələ mesajları
BAKU = dt.timezone(dt.timedelta(hours=4))
TARGET = dt.datetime(2027, 7, 1, tzinfo=BAKU)
START = dt.datetime(2026, 7, 1, tzinfo=BAKU)             # xidmətin başlama tarixi (saytdakı ilə eyni)
MS_DAYS = [200, 150, 100, 75, 50, 30, 20, 10, 7, 1]      # saytdakı mərhələlərlə eyni siyahı (5, 3, 2 gün yoxdur)
SEND_HOUR = 10                                           # mərhələ mesajları Bakı vaxtı ilə bu saatdan sonra gedir
STATE = "milestones_sent.json"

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

def _post(payload):
    req = urllib.request.Request(
        "https://api.telegram.org/bot%s/sendMessage" % TOKEN,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"})
    try:
        return bool(json.load(urllib.request.urlopen(req, timeout=30)).get("ok"))
    except Exception as e:
        print("Telegram xətası:", type(e).__name__, getattr(e, "code", ""))   # tokeni çap etmirik
        return False

def tg_send(text, buttons=None):
    if not TOKEN or not CHAT:
        print("Telegram: TG_TOKEN / TG_CHAT təyin edilməyib")
        return False
    payload = {"chat_id": CHAT, "text": text, "parse_mode": "HTML",
               "link_preview_options": {"is_disabled": True}}
    if buttons:
        payload["reply_markup"] = {"inline_keyboard": [buttons]}
    if _post(payload):
        return True
    # format xətası olarsa, sadə mətnlə yenidən cəhd et
    payload.pop("parse_mode")
    payload["text"] = html.unescape(re.sub(r"<[^>]+>", "", text))
    return _post(payload)

AY = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avqust", "sentyabr", "oktyabr", "noyabr", "dekabr"]

def az_date(iso):
    try:
        y, m, d = iso.split("-"); return "%d %s %s" % (int(d), AY[int(m) - 1], y)
    except Exception:
        return ""

LINE = "▬▬▬▬▬▬▬▬▬▬▬▬"

def message(p, test=False):
    e = html.escape
    t = "🧪 <b>TEST — nümunə mesaj</b>\n\n" if test else ""
    t += "🎖 <b>PRİKAZ ÇIXDI</b>\n" + LINE + "\n"
    t += "<blockquote>" + e(p["title"]) + "</blockquote>\n"
    d = az_date(p.get("date", ""))
    if d: t += "📅 " + d + "\n"
    t += LINE + "\n<i>Tərxisə qalan vaxtı sayğacdan izlə</i>"
    buttons = [{"text": "📄 Sərəncamı oxu", "url": p["link"]}, {"text": "⏳ Sayğaca bax", "url": SITE}]
    return t, buttons

def due_events(now):
    """Bu an göndərilməli mərhələlər: [(ad, qalan_gün, ən_tez_saat)]"""
    left = (TARGET - now).total_seconds()
    ev = []
    if left <= 0:
        if -left < 2 * 86400:
            ev.append(("terxis", 0, 0))          # tərxis günü: gecə yarısından dərhal sonra
        return ev
    g = int(left // 86400)
    pct = (now - START).total_seconds() / (TARGET - START).total_seconds() * 100
    if g == 0:
        ev.append(("sabah", 0, SEND_HOUR))
    elif g in MS_DAYS:
        ev.append(("gun%d" % g, g, SEND_HOUR))
    if 50 <= pct < 51:
        ev.append(("yarisi", g, SEND_HOUR))
    return ev

def ms_message(kind, g, now, test=False):
    pct = (now - START).total_seconds() / (TARGET - START).total_seconds() * 100
    pct_s = ("%.1f" % min(pct, 100)).replace(".", ",")
    t = "🧪 <b>TEST — nümunə mesaj</b>\n\n" if test else ""
    if kind == "terxis":
        t += "🎉 <b>TƏRXİS GÜNÜ!</b>\n" + LINE + "\nXidmət başa çatdı. Təbrik edirik! 🎖"
    elif kind == "sabah":
        t += "🎖 <b>SABAH TƏRXİSDİR!</b>\n" + LINE + "\nSon gün — sabah 00:00-da sayğac sıfırlanır.\n📊 Xidmətin " + pct_s + "%-i keçib"
    elif kind == "yarisi":
        t += "🎯 <b>XİDMƏTİN YARISI KEÇDİ!</b>\n" + LINE + "\nTərxisə " + str(g) + " gün qalıb.\n📊 Xidmətin " + pct_s + "%-i keçib"
    else:
        extra = " (1 həftə)" if g == 7 else ""
        t += "⏳ <b>MƏRHƏLƏ</b>\n" + LINE + "\n<b>Tərxisə " + str(g) + " gün" + extra + " qalıb!</b>\n📊 Xidmətin " + pct_s + "%-i keçib"
    return t, [{"text": "⏳ Sayğaca bax", "url": SITE}]

def send_milestones(now, sent):
    for kind, g, hour in due_events(now):
        if kind in sent or now.hour < hour:
            continue
        t, b = ms_message(kind, g, now)
        if tg_send(t, b):
            sent.append(kind); print("Mərhələ mesajı göndərildi:", kind)
        else:
            print("Mərhələ mesajı göndərilmədi:", kind, "(növbəti işləmədə təkrar cəhd olunacaq)")
    return sent

def main(now=None):
    now = now or dt.datetime.now(BAKU)
    if TEST == "merhele":
        ok = True
        for kind, g in [("gun100", 100), ("yarisi", 182), ("sabah", 0), ("terxis", 0)]:
            t, b = ms_message(kind, g, now, test=True)
            ok = tg_send(t, b) and ok
        print("Mərhələ test mesajları:", "göndərildi" if ok else "GÖNDƏRİLMƏDİ (token və ya kanalı yoxla)")
        raise SystemExit(0 if ok else 1)
    if TEST:
        sample = {"title": "Azərbaycan Respublikası vətəndaşlarının 2027-ci il iyulun 1-dən 30-dək müddətli həqiqi hərbi xidmətə çağırılması və müddətli həqiqi hərbi xidmət hərbi qulluqçularının ehtiyata buraxılması haqqında Sərəncam",
                  "date": "2027-06-01", "link": "https://president.az"}
        t, b = message(sample, test=True)
        ok = tg_send(t, b)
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
            t, b = message(p)
            if tg_send(t, b):
                p["tg"] = True; print("Telegrama göndərildi")
            else:
                print("Telegram: göndərilmədi, növbəti işləmədə təkrar cəhd olunacaq")
    try:
        sent = json.load(open(STATE, encoding="utf-8"))
    except Exception:
        sent = []
    sent = send_milestones(now, sent)
    json.dump(sent, open(STATE, "w", encoding="utf-8"))
    json.dump(posts, open("posts.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("RSS oxundu, postlar:", len(posts))

if __name__ == "__main__":
    main()
