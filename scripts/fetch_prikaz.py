# president.az RSS-ni oxuyur; iyul 2027 prikazı çıxanda posts.json-a əlavə edir.
import json, re, html, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

RSS = "https://president.az/az/rss"
MUST = ["ehtiyata buraxılması", "2027-ci il iyulun"]   # başlıqda olmalıdır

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

if __name__ == "__main__":
    req = urllib.request.Request(RSS, headers={"User-Agent": "Mozilla/5.0"})
    xml_text = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
    posts = json.load(open("posts.json", encoding="utf-8"))
    seen = {p["link"] for p in posts}
    for p in find_orders(xml_text):
        if p["link"] not in seen:
            posts.append(p); print("TAPILDI:", p["title"])
    json.dump(posts, open("posts.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("RSS oxundu, postlar:", len(posts))
