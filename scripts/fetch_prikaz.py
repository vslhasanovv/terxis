# president.az-da yeni sərəncamları yoxlayır; iyul 2027 prikazı tapılsa posts.json-a əlavə edir.
import json, re, time, html, datetime, urllib.request, urllib.error

BASE = "https://president.az/az/articles/view/"
MUST = ["ehtiyata buraxılması", "2027-ci il iyulun"]   # başlıqda olmalıdır
MAX_GAP = 15                                            # ardıcıl boş ID sayı, sonra dayan

def get(i):
    req = urllib.request.Request(BASE + str(i), headers={"User-Agent": "Mozilla/5.0"})
    try:
        return urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        if e.code in (404, 410): return None
        raise

def meta(page, prop):
    m = re.search(r'<meta[^>]+(?:property|name)=["\']%s["\'][^>]+content=["\']([^"\']*)' % prop, page, re.I)
    return html.unescape(m.group(1)).strip() if m else ""

state = json.load(open("state.json"))
posts = json.load(open("posts.json"))
last, gap, i = state["last_id"], 0, state["last_id"] + 1
seen = {p["link"] for p in posts}

while gap < MAX_GAP:
    page = get(i)
    title = meta(page, "og:title") if page else ""
    if not title:
        gap += 1
    else:
        gap, last = 0, i
        low = title.lower()
        link = BASE + str(i)
        if all(k.lower() in low for k in MUST) and link not in seen:
            date = (meta(page, "article:published_time") or datetime.date.today().isoformat())[:10]
            posts.append({"date": date, "title": title, "text": meta(page, "og:description")[:300], "link": link})
            print("TAPILDI:", title)
    i += 1
    time.sleep(0.4)

state["last_id"] = last
json.dump(state, open("state.json", "w"))
json.dump(posts, open("posts.json", "w"), ensure_ascii=False, indent=1)
