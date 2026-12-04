#!/usr/bin/env python3
"""Farm Talk (single file): find what farming/homestead people are talking about -> Gus the gnome gives a friendly take -> voice -> render -> post to YouTube + Facebook.
The video renderer (HTML/canvas, Gus the gnome) is built into this file at the bottom, so no other file is needed."""
import os, sys, json, re, math, time, random, subprocess, base64, asyncio, hashlib, tempfile, array, wave
import html as htmllib
import datetime as dt
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlparse, quote_plus
import xml.etree.ElementTree as ET
import requests

# ============================ CONFIG ============================
FPS = 24
HTML_FILE = None  # set at runtime from the built-in renderer below
POSTED_FILE = Path("posted_farm_news.json")
OUT_DIR = Path("out"); OUT_DIR.mkdir(exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}

GEMINI_KEY = os.environ.get("GEMINI_API_KEY")
DRY = os.environ.get("DRY_RUN", "false").lower() == "true"
TARGETS = (os.environ.get("TARGETS") or "all").strip().lower()
YT_PRIVACY = (os.environ.get("YT_PRIVACY") or "public").strip().lower()
FORMAT_PICK = (os.environ.get("FORMAT") or "auto").strip().lower()
FB_VER = os.environ.get("FB_API_VERSION", "v21.0")

# ONE consistent voice. Kokoro male first, then Edge male, then Piper male (only if the first ones fail).
KOKORO_DIR = Path.home() / ".cache/kokoro"
KOKORO_VOICE = os.environ.get("KOKORO_VOICE", "am_michael")
EDGE_VOICE = os.environ.get("EDGE_VOICE", "en-US-AndrewNeural")
EDGE_RATE = os.environ.get("EDGE_RATE", "+4%")
PIPER_BIN = str(Path.home() / ".cache/piper/piper")
PIPER_VOICE = str(Path.home() / ".cache/piper/en_US-ryan-medium.onnx")

# Real feeds. Some may be down or change; failures are skipped and logged.
FEEDS = [
    ("Almanac", "https://www.almanac.com/rss.xml"),
    ("Gardening Know How", "https://www.gardeningknowhow.com/feed"),
    ("Modern Farmer", "https://modernfarmer.com/feed/"),
    ("Hobby Farms", "https://www.hobbyfarms.com/feed/"),
    ("Epic Gardening", "https://www.epicgardening.com/feed/"),
    ("Savvy Gardening", "https://savvygardening.com/feed/"),
    ("Rural Sprout", "https://www.ruralsprout.com/feed/"),
    ("Prairie Homestead", "https://www.theprairiehomestead.com/feed"),
    ("Permaculture News", "https://permaculturenews.org/feed/"),
    ("Mother Earth News", "https://www.motherearthnews.com/feed/"),
]
# Trend SIGNALS only (what people talk about). Never used as facts.
SUBREDDITS = ["gardening", "homestead", "vegetablegardening", "composting", "permaculture", "urbanfarming", "beekeeping", "backyardchickens"]
NEWS_QUERIES = ["backyard gardening", "vegetable garden tips", "homesteading", "composting", "raised bed garden", "growing tomatoes", "seed starting", "small space gardening"]

NICHE = re.compile(r"\b(garden|gardening|gardener|homestead|homesteading|farm|farming|crop|crops|vegetable|vegetables|fruit tree|orchard|seed|seeds|seedling|soil|compost|mulch|plant|plants|planting|harvest|herb|herbs|tomato|tomatoes|pepper|peppers|potato|potatoes|lettuce|bean|beans|squash|pumpkin|garlic|onion|carrot|berry|berries|greenhouse|raised bed|pollinator|bees|beekeeping|chicken|chickens|hens|eggs|goat|goats|permaculture|canning|preserving|worm|worms|irrigation|rain barrel|cover crop|heirloom|organic|fertilizer|pruning|trellis|container|houseplant|microgreens)\b", re.I)
SKIP = re.compile(r"\b(death|dies|died|dead|killed|shooting|lawsuit|sues|sued|politic|trump|biden|election|tariff|war|covid|vaccine|cancer|cure|cures|toxic|poison|poisonous|herbicide|glyphosate|gmo|fraud|scam|recall|outbreak|bird flu|avian|salmonella|forag|abuse|slaughter|butcher|hunting|gun|guns|police|arrest|immigra|abortion|religio)\b", re.I)
SEASON = {12: "seed catalog planning indoor houseplant microgreens compost winter", 1: "seed catalog planning indoor houseplant microgreens compost winter", 2: "seed starting indoors planning pruning winter",
          3: "sow seed seedling transplant frost raised bed soil spring peas lettuce radish", 4: "sow seed seedling transplant frost raised bed soil spring tomato pepper",
          5: "plant transplant tomato pepper squash mulch pollinator bees", 6: "tomato harvest watering mulch heat pests zucchini cucumber bees", 7: "harvest watering drought heat mulch tomato zucchini cucumber preserving",
          8: "harvest preserving canning watering drought fall planting", 9: "garlic cover crop compost harvest preserving fall planting leaves", 10: "garlic cover crop compost leaves mulch frost bulbs",
          11: "garlic cover crop compost leaves mulch winter prep"}
STOP = set("this that with from have will about their they what when your into over more than been were after which would could says said just also new now first year years week next make made like your how why best".split())

# Evergreen facts (always available when there is no good news). Facts are general, widely accepted gardening knowledge.
EVERGREEN = [
 {"id": "mulch", "title": "Mulching your garden", "terms": "mulch straw wood chips watering weeds soil",
  "facts": "Organic mulch such as straw, shredded leaves or wood chips is usually spread about 2 to 4 inches deep. Mulch reduces evaporation from the soil, so beds usually need less watering. It also suppresses weeds and keeps soil temperature steadier. Keep mulch a few inches away from plant stems and trunks, because piling it against them can encourage rot. As it breaks down, it feeds the soil and adds organic matter."},
 {"id": "compost", "title": "Composting basics", "terms": "compost composting browns greens kitchen scraps soil",
  "facts": "Compost works best with a mix of browns, which are dry carbon materials like leaves and cardboard, and greens, which are wet nitrogen materials like kitchen scraps and grass clippings. A common guideline is more browns than greens by volume. The pile should feel about as damp as a wrung out sponge. Turning it adds air and speeds things up. Meat, dairy, oils and pet waste are usually kept out of home compost. Finished compost smells earthy and can take a few months to a year."},
 {"id": "succession", "title": "Succession sowing", "terms": "sow succession lettuce radish beans carrots harvest",
  "facts": "Succession sowing means planting small batches of the same crop every two to three weeks instead of everything at once. It works well for fast crops like lettuce, radishes, bush beans and carrots. The harvest comes in a steady trickle instead of one big glut. It also spreads out the risk if a batch is hit by weather or pests."},
 {"id": "watering", "title": "Water deeply, not daily", "terms": "water watering irrigation roots drought morning",
  "facts": "Deep, less frequent watering encourages roots to grow downward, which makes plants more resilient in dry spells. Frequent shallow watering keeps roots near the surface. Early morning is a good time to water, because less is lost to evaporation and leaves dry out during the day. Watering at the base of plants, not over the leaves, helps reduce some leaf diseases. A common rule of thumb is about an inch of water a week, but soil, weather and plants change that."},
 {"id": "seedsaving", "title": "Saving your own seeds", "terms": "seed saving heirloom hybrid open pollinated tomato bean lettuce",
  "facts": "Open pollinated and heirloom varieties generally grow true to type from saved seed. Hybrid, often labeled F1, varieties usually do not. Beans, peas, tomatoes and lettuce are popular beginner crops for seed saving, because they mostly pollinate themselves. Seeds should be fully dry before storing. A cool, dry, dark place is best for storage."},
 {"id": "hardening", "title": "Hardening off seedlings", "terms": "seedlings transplant hardening off frost spring indoor",
  "facts": "Hardening off means gradually getting indoor grown seedlings used to outdoor conditions. It usually takes about 7 to 14 days. Start with an hour or two in shade, then add more time and more sun each day. Skipping this step can cause sunscald, wind damage or transplant shock."},
 {"id": "coffee", "title": "Coffee grounds in the garden", "terms": "coffee grounds compost fertilizer soil nitrogen",
  "facts": "Used coffee grounds contain some nitrogen, and used grounds are close to neutral in acidity, not strongly acidic. They work well added to compost in moderate amounts. A thick layer of grounds can clump and repel water. They are not a miracle fertilizer, but they are a good free addition to a compost pile."},
 {"id": "eggshells", "title": "Do eggshells fix blossom end rot?", "terms": "eggshells tomato blossom end rot calcium watering",
  "facts": "Blossom end rot shows up as dark sunken patches on the bottom of tomatoes. Extension services say it is mostly caused by uneven watering, which disrupts calcium movement inside the plant, and not by too little calcium in the soil. Eggshells break down very slowly, so they are unlikely to fix a problem during the season. Steady, even watering and mulch are the usual advice."},
 {"id": "raisedbeds", "title": "Raised beds or in-ground", "terms": "raised bed in-ground soil drainage spring tomato",
  "facts": "Raised beds warm up sooner in spring and drain better, which helps in heavy soil. They are easier on the back and let you control the soil mix. The downsides are the cost of building and filling them, and they can dry out faster. In-ground beds cost less and hold moisture longer, but they depend on the soil you already have."},
 {"id": "nodig", "title": "No-dig gardening", "terms": "no dig compost cardboard mulch soil weeds",
  "facts": "No-dig gardening means adding compost on top of the soil, often over cardboard to smother weeds, instead of digging or tilling. The idea is to disturb soil life as little as possible. It takes a good amount of compost to get started. Weeds still appear, but they are usually easier to pull. Results vary with soil and climate."},
 {"id": "rotation", "title": "Crop rotation", "terms": "crop rotation tomato potato pepper beans soil pests disease",
  "facts": "Crop rotation means not growing the same plant family in the same spot year after year. It helps stop pests and diseases from building up in the soil. Tomatoes, peppers and potatoes are all in the nightshade family, so they count as one group. Other groups include brassicas like kale and cabbage, legumes like beans and peas, and alliums like onions and garlic. A three or four year rotation is a common goal."},
 {"id": "covercrops", "title": "Cover crops", "terms": "cover crop clover rye vetch soil fall winter nitrogen",
  "facts": "Cover crops such as clover, vetch and rye are grown to protect and feed the soil, often over the off season. Their roots hold soil in place and add organic matter. Legumes like clover and vetch can add nitrogen. They are usually cut down before they set seed, then left as mulch or worked into the soil."},
 {"id": "companions", "title": "Companion planting: fact or folk tale?", "terms": "companion planting marigold basil tomato pests pollinators",
  "facts": "Companion planting is popular, but the evidence is mixed. Some benefits are well supported, like flowers that attract pollinators and tall plants that give shade or support to others. Claims that one plant strongly repels pests are often weaker. Many gardeners treat it as a low cost experiment. Marigolds and basil are common choices next to tomatoes."},
 {"id": "containers", "title": "Growing in containers", "terms": "container pot bucket potting mix drainage balcony small space",
  "facts": "Containers need drainage holes. Potting mix works better than garden soil, because garden soil packs down in pots. Bigger pots dry out more slowly, which means less watering. Nutrients wash out of containers with watering, so regular feeding helps. Many vegetables, including tomatoes, peppers and lettuce, grow well in pots."},
 {"id": "soiltest", "title": "Why test your soil", "terms": "soil test ph nutrients fertilizer lime",
  "facts": "A soil test shows pH and nutrient levels, so you add only what is needed. Most vegetables prefer slightly acidic to neutral soil, around pH 6 to 7. Many local extension offices sell low cost test kits or lab tests. Testing before adding fertilizer or lime avoids wasting money."},
 {"id": "pollinators", "title": "Plants for pollinators", "terms": "pollinators bees flowers marigold lavender zinnia garden",
  "facts": "Flowers such as lavender, marigolds and zinnias attract bees and other pollinators. Planting flowers in clumps makes them easier for insects to find. Having something in bloom across the whole season keeps pollinators around. Avoid spraying open blooms, since sprays can harm bees."},
 {"id": "worms", "title": "Worm composting", "terms": "worm bin compost vermicompost kitchen scraps red wigglers",
  "facts": "Worm bins use red wigglers, not ordinary garden earthworms, to turn kitchen scraps into castings. The bedding, such as shredded paper, should be damp like a wrung out sponge. Meat, dairy and oily foods are usually avoided. Overfeeding is the most common mistake, because extra scraps rot and smell. Worm bins can live indoors or in a garage."},
]

# ============================ HELPERS ============================
def load_hist():
    if POSTED_FILE.exists():
        try: return json.loads(POSTED_FILE.read_text()).get("posted", [])
        except Exception: return []
    return []

def save_hist(h):
    POSTED_FILE.write_text(json.dumps({"posted": h[-300:]}, indent=2) + "\n")

def clean(s):
    return re.sub(r"\s+", " ", htmllib.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()

def tokens(t):
    return {w for w in re.findall(r"[a-z0-9]+", t.lower()) if len(w) > 3 and w not in STOP}

def overlap(a, b):
    return len(a & b) / min(len(a), len(b)) if a and b else 0.0

def domain(u):
    try: return urlparse(u).netloc.replace("www.", "")
    except Exception: return ""

def txt(el):
    return clean(el.text) if el is not None and el.text else ""

def parse_date(s):
    if not s: return None
    try: return parsedate_to_datetime(s).timestamp()
    except Exception: pass
    try: return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except Exception: return None

def fetch_rss(name, url, signal=False):
    out = []
    try:
        r = requests.get(url, headers=UA, timeout=20); r.raise_for_status()
        root = ET.fromstring(r.content)
    except Exception as e:
        print(f"  feed failed: {name}: {str(e)[:80]}"); return out
    for el in root.iter():
        if el.tag.split("}")[-1] not in ("item", "entry"): continue
        d = {}
        for ch in el: d.setdefault(ch.tag.split("}")[-1], ch)
        title = txt(d.get("title"))
        link = ""
        if "link" in d: link = d["link"].get("href") or txt(d["link"])
        summ = txt(d.get("description")) or txt(d.get("summary")) or txt(d.get("content"))
        ts = parse_date(txt(d.get("pubDate")) or txt(d.get("published")) or txt(d.get("updated")))
        if title and link: out.append({"title": title, "url": link.strip(), "src": name, "summary": summ, "ts": ts})
    print(f"  {name}: {len(out)}")
    return out

def gather_signals():
    """Titles people are talking about right now. Used ONLY to see which topics are trending."""
    sig = []
    for sub in SUBREDDITS:
        sig += [i["title"] for i in fetch_rss(f"r/{sub}", f"https://www.reddit.com/r/{sub}/top/.rss?t=day", True)]
    for q in NEWS_QUERIES:
        sig += [re.sub(r" - [^-]+$", "", i["title"]) for i in fetch_rss(f"news:{q}", f"https://news.google.com/rss/search?q={quote_plus(q)}+when:2d&hl=en-US&gl=US&ceid=US:en", True)]
    sig = [s for s in sig if NICHE.search(s) and not SKIP.search(s)]
    print(f"{len(sig)} trend signals")
    return [tokens(s) for s in sig]

def season_tokens():
    return tokens(SEASON.get(dt.datetime.utcnow().month, ""))

def fetch_article(url):
    try:
        r = requests.get(url, headers=UA, timeout=15)
        if r.status_code != 200 or "html" not in r.headers.get("content-type", ""): return ""
        t = re.sub(r"(?is)<(script|style|noscript|svg|nav|footer|header|form|aside)[^>]*>.*?</\1>", " ", r.text)
        paras = [clean(p) for p in re.findall(r"(?is)<p[^>]*>(.*?)</p>", t)]
        return " ".join(p for p in paras if len(p) > 60)[:3500]
    except Exception: return ""

def is_dupe(tok, uid, hist):
    for h in hist[-60:]:
        if h.get("uid") == uid: return True
        if overlap(tok, tokens(h.get("title", ""))) >= 0.6: return True
    return False

def candidates(hist, sig, season):
    items = []
    print("Fetching feeds...")
    for n, u in FEEDS: items += fetch_rss(n, u)
    now = time.time(); seen = set(); out = []
    for it in items:
        uid = hashlib.md5(it["url"].split("?")[0].encode()).hexdigest()[:16]
        if uid in seen: continue
        seen.add(uid)
        blob = it["title"] + " " + it["summary"][:300]
        if not NICHE.search(blob) or SKIP.search(blob): continue
        age = (now - it["ts"]) / 3600 if it["ts"] else 24
        if age > 24 * 10 or age < -1: continue
        tok = tokens(it["title"])
        if is_dupe(tok, uid, hist): continue
        trend = min(1.0, sum(1 for s in sig if len(tok & s) >= 2) / 3)
        sea = min(1.0, len(tok & season) / 2)
        score = 0.5 * max(0, 1 - age / 168) + 0.9 * trend + 0.4 * sea + random.random() * 0.08
        out.append({"kind": "news", "uid": uid, "title": it["title"], "url": it["url"], "src": it["src"], "summary": it["summary"], "tok": tok, "score": score})
    out.sort(key=lambda x: -x["score"])
    print(f"{len(out)} news candidates")
    for c in out[:5]: print(f"  {c['score']:.2f} | {c['src']} | {c['title'][:80]}")
    return out

def evergreen_candidates(hist, sig, season):
    recent = {h.get("uid") for h in hist[-20:]}
    out = []
    for e in EVERGREEN:
        uid = "eg_" + e["id"]
        if uid in recent: continue
        tok = tokens(e["terms"] + " " + e["title"])
        trend = min(1.0, sum(1 for s in sig if len(tok & s) >= 2) / 3)
        sea = min(1.0, len(tok & season) / 2)
        out.append({"kind": "evergreen", "uid": uid, "title": e["title"], "url": "", "src": "Gardening basics", "summary": "", "facts": e["facts"], "tok": tok,
                    "score": 0.45 + 0.8 * trend + 0.5 * sea + random.random() * 0.12})
    out.sort(key=lambda x: -x["score"])
    return out

def build_facts(c):
    if c["kind"] == "evergreen":
        return f"Topic: {c['title']}\nFacts: {c['facts']}"
    parts = [f"Headline: {c['title']}", f"Source: {c['src']}"]
    if c["summary"]: parts.append("Summary: " + c["summary"][:800])
    art = fetch_article(c["url"])
    if art: parts.append("Article text: " + art)
    return "\n".join(parts)

# ============================ SCRIPT (Gemini) ============================
FORMATS = {
    "take": "FRIENDLY TAKE: react to the topic like you want to talk about it too. Beat 1 headline card (the topic). Then 1-2 beats of what it is and why it matters (stat or text cards). Then your honest, kind take with a reason. Last beat is a verdict card with big = one of WORTH TRYING / IT DEPENDS / GOOD TO KNOW and a small reason.",
    "myth": "MYTH CHECK: Beat 1 headline card states the common belief. Beat 2 verdict card with big = MYTH, PARTLY TRUE or TRUE and a small reason. Beat 3 list card with 2-3 short reasons (items). Beat 4 text card with the practical takeaway.",
    "compare": "PROS & CONS: Beat 1 headline card names the choice or idea. Beat 2 compare card with pros (2-3 short items) and cons (2-3 short items). Beat 3 text or stat card with who it suits. Last beat verdict card, big = WORTH IT / IT DEPENDS / NOT WORTH IT is fine only if the facts support it, otherwise use IT DEPENDS.",
    "tips": "QUICK TIPS: Beat 1 headline card. Then 3 beats, each one practical tip as a text card (big = tip in 2-5 words, small = one short reason). Last beat is a short text card takeaway.",
    "question": "GOOD QUESTION: Beat 1 headline card phrased as a question people ask. Then 2 beats answering it (text or stat cards). Then a list card with 2-3 things to remember. Last beat verdict card, big = GOOD TO KNOW or IT DEPENDS."}
PERSONA = """You write the voiceover for Gus, a friendly garden gnome who runs a short farming and homestead channel. Gus is warm, curious, gently funny and humble.
He talks about what gardeners and homesteaders are chatting about, as if he wants to chat about it too. He shares a clear, kind opinion ("my take", "I reckon") backed by a reason from the facts.
Gus is fair: he notes when people disagree or when it depends on climate, soil or space. He never attacks, mocks or blames any person, company, brand or group. He never claims personal experiences he could not have had."""
RULES = """HARD RULES:
1. First spoken words are the point itself, not a greeting. No "hey", "so", "today", "welcome", "breaking".
2. Use ONLY facts in SOURCE MATERIAL. Never invent numbers, dates, names, quotes, prices or studies. If something is a claim or unconfirmed, say "reportedly" or "some gardeners say".
3. Paraphrase in your own words. Never copy sentences from the source.
4. 4 to 6 beats. Each beat 8 to 20 spoken words. Total 45 to 85 spoken words. Write for the ear: short sentences, say "percent" not "%".
5. Friendly and positive. No hype words (insane, crazy, mind-blowing, game-changer, you won't believe). No emoji. No insults.
6. No medical, health or cure claims. No advice on poisonous plants, foraging, pesticides or dangerous chemicals. For regional things (frost dates, local rules) say it depends where you live.
7. Never ask viewers to subscribe, follow, like, share or comment, and never mention AI, scripts or this channel.
8. The last beat is the takeaway or verdict, not a question.
9. Card text must be short: big at most 8 words. Numbers on cards must come from the source.
10. For each beat give art: 1-3 keywords naming a plant, tool or thing in that beat (for example tomato, compost, watering can, raised bed, bee). Use plain nouns."""
SCHEMA = """Return ONLY JSON:
{"title":"YouTube title, max 70 chars, curious and friendly, no clickbait lies","beats":[{"say":"...","card":{"type":"headline|stat|list|compare|verdict|text","big":"","small":"","items":[],"pros":[],"cons":[],"a":"","av":"","b":"","bv":""},"art":["keyword"]}],"caption":"1-2 friendly sentences for the description","hashtags":["#gardening","#homestead","#tag","#tag"],"question":"one short friendly question for viewers, for a pinned comment"}"""
BAD_START = re.compile(r"^(hey|hi|hello|so|ok|okay|yo|welcome|breaking|guys|today|alright|listen|well)\b", re.I)
BAD_ANY = re.compile(r"\b(as an ai|language model|this video|this channel|subscribe|follow (us|me|for|along)|like and share|smash|comment below|link in|game[- ]changer|you won'?t believe|insane|mind[- ]blowing|revolutionary|idiot|stupid|dumb|moron|scam|liar|lies|fraud|cure|cures|heals|detox|immune system|cancer|diabetes|weight loss|anti-inflammatory)\b", re.I)
ALLOWED_CARDS = {"headline", "stat", "list", "compare", "verdict", "text"}

def ask_gemini(prompt):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_KEY}"
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.8, "topP": 0.95, "maxOutputTokens": 4096, "responseMimeType": "application/json", "thinkingConfig": {"thinkingBudget": 0}}}
    try:
        r = requests.post(url, json=body, timeout=90); r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as e:
        print(f"  Gemini error: {e}"); return None

def norm_num(s): return s.replace(",", "").rstrip(".")

def validate(s, facts):
    try:
        beats = s["beats"]
        if not 4 <= len(beats) <= 6: return "need 4 to 6 beats"
        words = sum(len(b["say"].split()) for b in beats)
        if not 40 <= words <= 95: return f"spoken words must be 45 to 85 (got {words})"
        if BAD_START.search(beats[0]["say"].strip()): return "first beat starts with a greeting or filler"
        if beats[0]["card"].get("type") != "headline": return "beat 1 card must be headline"
        if not s.get("title") or len(s["title"]) > 90: return "title missing or too long"
        fn = norm_num(facts)
        for b in beats:
            if BAD_ANY.search(b["say"]) or SKIP.search(b["say"]): return "contains a banned phrase or sensitive word"
            c = b["card"]
            if c.get("type") not in ALLOWED_CARDS: return f"bad card type {c.get('type')}"
            if len(str(c.get("big", "")).split()) > 9: return "card big text too long"
            blob = b["say"] + " " + " ".join(str(c.get(k, "")) for k in ("big", "small", "av", "bv")) + " " + " ".join(map(str, c.get("items", []) + c.get("pros", []) + c.get("cons", [])))
            if BAD_ANY.search(blob) or SKIP.search(blob): return "contains a banned phrase or sensitive word"
            for n in re.findall(r"\d[\d,\.]*\d|\d", blob):
                n2 = norm_num(n)
                if n2.isdigit() and int(n2) <= 5: continue
                if n2 not in fn: return f"number {n2} is not in the source material"
        if not s.get("caption") or BAD_ANY.search(s["caption"]): return "caption missing or banned"
        return None
    except Exception as e:
        return f"bad structure: {e}"

def pick_format(hist):
    if FORMAT_PICK in FORMATS: return FORMAT_PICK
    last = [h.get("format") for h in hist[-3:]]
    pool = [f for f in FORMATS if f not in last] or list(FORMATS)
    return random.choice(pool)

def make_script(cand, facts, fmt):
    feedback = ""
    for attempt in range(3):
        prompt = (f"{PERSONA}\n\n{RULES}\n\nFORMAT TO USE:\n{FORMATS[fmt]}\n\n{SCHEMA}\n\nTOPIC TYPE: {cand['kind']}\nSOURCE MATERIAL:\n{facts}\n{feedback}")
        raw = ask_gemini(prompt)
        if not raw: continue
        try: s = json.loads(re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip())
        except Exception: feedback = "\nYour last answer was not valid JSON. Return only the JSON object."; continue
        err = validate(s, facts)
        if err: print(f"  script rejected: {err}"); feedback = f"\nYour last answer was rejected: {err}. Fix it and keep every rule."; continue
        s["format"] = fmt; s["source"] = cand["src"] if cand["kind"] == "news" else "gardening basics"; s["seed"] = random.randint(0, 5)
        return s
    return None

# ============================ VOICE ============================
def clean_tts(t):
    t = t.replace("\u2014", ", ").replace("\u2013", ", ").replace("%", " percent").replace("&", " and ")
    t = t.replace("*", "").replace("#", "").replace("_", "")
    return re.sub(r"\s+", " ", t).strip()

def run(cmd): return subprocess.run(cmd, capture_output=True)

_kokoro = None
def kokoro_speak(text, out):
    global _kokoro
    if _kokoro is False: return False
    try:
        if _kokoro is None:
            m, v = KOKORO_DIR / "kokoro-v1.0.onnx", KOKORO_DIR / "voices-v1.0.bin"
            if not (m.exists() and v.exists()): _kokoro = False; return False
            from kokoro_onnx import Kokoro
            _kokoro = Kokoro(str(m), str(v))
        import soundfile as sf
        samples, sr = _kokoro.create(text, voice=KOKORO_VOICE, speed=1.04, lang="en-us")
        sf.write(out, samples, sr)
        return Path(out).exists() and Path(out).stat().st_size > 100
    except Exception as e:
        print(f"  Kokoro error: {e}"); _kokoro = False; return False

async def _edge(text, mp3):
    import edge_tts
    await edge_tts.Communicate(text, EDGE_VOICE, rate=EDGE_RATE).save(mp3)

def edge_speak(text, out):
    mp3 = out + ".mp3"
    try:
        asyncio.run(_edge(text, mp3))
        r = run(["ffmpeg", "-y", "-i", mp3, "-ar", "24000", "-ac", "1", out])
        return r.returncode == 0 and Path(out).stat().st_size > 100
    except Exception as e:
        print(f"  Edge error: {e}"); return False

def piper_speak(text, out):
    if not (Path(PIPER_BIN).exists() and Path(PIPER_VOICE).exists()): return False
    try:
        env = os.environ.copy(); env["LD_LIBRARY_PATH"] = str(Path.home() / ".cache/piper") + ":" + env.get("LD_LIBRARY_PATH", "")
        r = subprocess.run([PIPER_BIN, "--model", PIPER_VOICE, "--output_file", out], input=text.encode(), capture_output=True, timeout=60, env=env)
        return r.returncode == 0 and Path(out).stat().st_size > 100
    except Exception as e:
        print(f"  Piper error: {e}"); return False

ENGINES = [("Kokoro", kokoro_speak), ("Edge", edge_speak), ("Piper", piper_speak)]

def norm_wav(src, dst):
    af = ("silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.02,areverse,"
          "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.02,areverse")
    r = run(["ffmpeg", "-y", "-i", src, "-af", af, "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", dst])
    return r.returncode == 0 and Path(dst).exists() and Path(dst).stat().st_size > 400

def duration_of(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True)
    try: return float(r.stdout.strip())
    except Exception: return 0.0

def synth_all(lines, tmp):
    for name, fn in ENGINES:   # one engine for the whole video, so the voice never changes mid-video
        print(f"Voice engine: {name}")
        segs = []
        for i, line in enumerate(lines):
            raw, wav = os.path.join(tmp, f"{name}_raw{i}.wav"), os.path.join(tmp, f"{name}_seg{i}.wav")
            if fn(clean_tts(line), raw) and norm_wav(raw, wav) and duration_of(wav) > 0.3: segs.append(wav)
            else: print(f"  line {i} failed on {name}"); break
        if len(segs) == len(lines): return segs
    return None

def concat_wavs(parts, out):
    lst = out + ".txt"
    with open(lst, "w") as f:
        for p in parts: f.write(f"file '{p}'\n")
    return run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c:a", "pcm_s16le", out]).returncode == 0

def silence(d, out):
    run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", f"{d:.3f}", "-c:a", "pcm_s16le", out])

def compute_env(wav, total):
    nf = int(math.ceil(total * FPS))
    if not wav: return [0.0] * nf
    with wave.open(wav, "rb") as w: sr = w.getframerate(); raw = w.readframes(w.getnframes())
    a = array.array("h"); a.frombytes(raw)
    win = int(sr / FPS); vals = []
    for i in range(nf):
        c = int(i / FPS * sr); seg = a[max(0, c - win // 2): min(len(a), c + win // 2)]
        vals.append(math.sqrt(sum(x * x for x in seg) / len(seg)) if seg else 0.0)
    ref = sorted(vals)[int(len(vals) * 0.92)] or 1.0
    return [round(min(1.0, v / ref) ** 0.8, 3) for v in vals]

# ============================ RENDER ============================
def render_video(story):
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    opts = Options()
    for a in ["--headless=new", "--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--window-size=1280,900", "--force-device-scale-factor=1",
              "--autoplay-policy=no-user-gesture-required", "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
              "--disable-backgrounding-occluded-windows", "--no-first-run", "--allow-file-access-from-files"]:
        opts.add_argument(a)
    driver = webdriver.Chrome(options=opts); driver.set_script_timeout(600)
    driver.get("file://" + os.path.abspath(write_renderer()))
    for _ in range(120):
        if driver.execute_script("return window._ready === true;"): break
        if driver.execute_script("return !!window._error;"):
            err = driver.execute_script("return window._error;"); driver.quit(); raise RuntimeError("Page error: " + str(err))
        time.sleep(1)
    else:
        driver.quit(); raise RuntimeError("Page never became ready")
    mp4 = str(OUT_DIR / "reel.mp4"); thumb = OUT_DIR / "thumb.jpg"
    try:
        lines = driver.execute_script("return window.setStory(arguments[0]).lines;", story)
        with tempfile.TemporaryDirectory() as tmp:
            segs = synth_all(lines, tmp)
            if not segs: raise RuntimeError("All voice engines failed")
            durs = [duration_of(s) for s in segs]
            print("Voice durations:", [round(d, 2) for d in durs])
            tl = driver.execute_script("return window.setVoice(arguments[0]);", durs)
            starts, total = tl["starts"], float(tl["total"])
            print(f"Video length: {total:.1f}s")
            if total > 59: raise RuntimeError("Video too long for a Short")
            parts, cursor, n = [], 0.0, 0
            for i, w in enumerate(segs):
                gap = max(0.0, starts[i] - cursor)
                if gap > 0.005: s = os.path.join(tmp, f"gap{n}.wav"); silence(gap, s); parts.append(s); n += 1
                parts.append(w); cursor = starts[i] + durs[i]
            voice_wav = os.path.join(tmp, "voice.wav")
            if not concat_wavs(parts, voice_wav): raise RuntimeError("Voice concat failed")
            driver.execute_script("window.setEnv(arguments[0]);", compute_env(voice_wav, total))
            try: thumb.write_bytes(base64.b64decode(driver.execute_script("return window.frameJPEG(arguments[0]);", min(1.8, total - .5))))
            except Exception as e: print("thumb failed:", e)
            print("Rendering sound effects and music...")
            b64a = driver.execute_async_script("var done=arguments[arguments.length-1]; window.renderAudioBase64().then(done).catch(function(){done(null);});")
            sfx = str(OUT_DIR / "sfx.raw")
            if b64a: open(sfx, "wb").write(base64.b64decode(b64a))
            else: run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{total:.3f}", "-f", "s16le", sfx])
            cmd = ["ffmpeg", "-y", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-", "-f", "s16le", "-ar", "48000", "-ac", "2", "-i", sfx, "-i", voice_wav]
            af = [f"[1:a]volume=0.55,apad=whole_dur={total:.3f}[sfx]", f"[2:a]aresample=48000,aformat=channel_layouts=stereo,apad=whole_dur={total:.3f}[voice]",
                  "[sfx][voice]amix=inputs=2:duration=longest:dropout_transition=0,volume=2,alimiter=limit=0.95[a]"]
            vf = "[0:v]scale=1080:1920:flags=lanczos,format=yuv420p[v]"
            cmd += ["-filter_complex", vf + ";" + ";".join(af), "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}", "-r", str(FPS),
                    "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", mp4]
            log = open(OUT_DIR / "ffmpeg.log", "wb"); proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=log)
            nframes = int(math.ceil(total * FPS)); print(f"Capturing {nframes} frames...")
            try:
                for i in range(nframes):
                    proc.stdin.write(base64.b64decode(driver.execute_script("return window.frameJPEG(arguments[0]);", i / FPS)))
                    if i % 120 == 0: print(f"  frame {i}/{nframes}")
                proc.stdin.close()
            except BrokenPipeError: print("ffmpeg closed the pipe early")
            proc.wait(); log.close()
    finally:
        driver.quit()
    try: os.remove(OUT_DIR / "sfx.raw")
    except Exception: pass
    if proc.returncode != 0 or not os.path.exists(mp4) or os.path.getsize(mp4) < 10000:
        print(open(OUT_DIR / "ffmpeg.log", errors="ignore").read()[-1500:]); raise RuntimeError("Encoding failed")
    print(f"Video: {os.path.getsize(mp4)/1024/1024:.1f} MB, {total:.1f}s")
    return mp4, total

# ============================ POST (YouTube + Facebook) ============================
def post_youtube(mp4, title, desc, tags, comment, privacy):
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    from google.oauth2.credentials import Credentials
    creds = Credentials(token=os.environ.get("YT_ACCESS_TOKEN") or None, refresh_token=os.environ.get("YT_REFRESH_TOKEN"),
                        token_uri="https://oauth2.googleapis.com/token", client_id=os.environ.get("YT_CLIENT_ID"), client_secret=os.environ.get("YT_CLIENT_SECRET"))
    yt = build("youtube", "v3", credentials=creds)
    req = yt.videos().insert(part="snippet,status", body={"snippet": {"title": title, "description": desc, "tags": tags, "categoryId": "26", "defaultLanguage": "en", "defaultAudioLanguage": "en"},
                             "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False}}, media_body=MediaFileUpload(mp4, mimetype="video/mp4", resumable=True))
    resp = None
    while resp is None:
        status, resp = req.next_chunk()
        if status: print(f"  YouTube upload {int(status.progress() * 100)}%")
    vid = resp.get("id", ""); print(f"  Uploaded: https://youtube.com/shorts/{vid}")
    th = OUT_DIR / "thumb.jpg"
    if th.exists():
        try: yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(th), mimetype="image/jpeg")).execute()
        except Exception as e: print(f"::warning::thumbnail failed: {str(e)[:100]}")
    if comment:
        for a in range(3):
            try:
                time.sleep(20); yt.commentThreads().insert(part="snippet", body={"snippet": {"videoId": vid, "topLevelComment": {"snippet": {"textOriginal": comment}}}}).execute(); print("  Comment posted"); break
            except Exception as e: print(f"::warning::comment attempt {a+1} failed: {str(e)[:100]}")
    return vid

def post_facebook(mp4, desc, title):
    page, tok = os.environ["FB_PAGE_ID"], os.environ["FB_PAGE_TOKEN"]
    base = f"https://graph.facebook.com/{FB_VER}/{page}/video_reels"
    r = requests.post(base, data={"upload_phase": "start", "access_token": tok}, timeout=60)
    if r.status_code >= 400: raise RuntimeError(f"FB start failed: {r.text[:300]}")
    j = r.json(); vid, up = j["video_id"], j["upload_url"]; size = os.path.getsize(mp4)
    with open(mp4, "rb") as f:
        u = requests.post(up, headers={"Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(size)}, data=f, timeout=900)
    if u.status_code >= 400: raise RuntimeError(f"FB upload failed: {u.text[:300]}")
    fin = requests.post(base, data={"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED", "description": desc, "title": title[:100], "access_token": tok}, timeout=120)
    if fin.status_code >= 400: raise RuntimeError(f"FB finish failed: {fin.text[:300]}")
    print(f"  Facebook Reel submitted: {vid}"); return vid


def write_renderer():
    """Unpack the built-in renderer page to out/farm_news.html and return its path."""
    import zlib
    p = OUT_DIR / "farm_news.html"
    p.write_bytes(zlib.decompress(base64.b64decode("".join(HTML_B64))))
    return str(p)

# ============================ MAIN ============================
def main():
    if not GEMINI_KEY: raise RuntimeError("GEMINI_API_KEY missing")
    yt_on = TARGETS in ("all", "youtube") and all(os.environ.get(k) for k in ("YT_REFRESH_TOKEN", "YT_CLIENT_ID", "YT_CLIENT_SECRET"))
    fb_on = TARGETS in ("all", "facebook") and all(os.environ.get(k) for k in ("FB_PAGE_ID", "FB_PAGE_TOKEN"))
    print(f"YouTube: {yt_on} | Facebook: {fb_on}")
    if not DRY and not (yt_on or fb_on): raise RuntimeError("Nothing to post to: set YouTube secrets and/or FB_PAGE_ID + FB_PAGE_TOKEN")
    hist = load_hist(); sig = gather_signals(); season = season_tokens()
    pool = candidates(hist, sig, season)[:5] + evergreen_candidates(hist, sig, season)[:4]
    pool.sort(key=lambda x: -x["score"])
    fmt = pick_format(hist); story = chosen = None
    for cand in pool:
        print(f"\nTrying [{cand['kind']}]: {cand['title']}")
        facts = build_facts(cand)
        if len(facts) < (300 if cand["kind"] == "news" else 150): print("  not enough facts, skipping"); continue
        story = make_script(cand, facts, fmt)
        if story: chosen = cand; break
    if not story: raise RuntimeError("No usable story found")
    print("\nScript:\n" + json.dumps(story, indent=2, ensure_ascii=False))
    mp4, total = render_video(story)
    if DRY: print("Dry run: not posting."); return
    tags_l = [t if t.startswith("#") else "#" + t for t in story.get("hashtags", [])[:6]]
    src_line = f"Source: {chosen['src']}" + (f" ({domain(chosen['url'])})" if chosen["kind"] == "news" else "")
    note = "Voice and visuals are computer-generated."
    desc = f"{story.get('caption', '')}\n\n{src_line}\n{note}\n\n{' '.join(tags_l)} #Shorts".strip()
    title = story["title"].strip()[:92]
    yt_id = fb_id = None; errors = []
    if yt_on:
        try: yt_id = post_youtube(mp4, title + " #Shorts" if len(title) < 85 else title, desc, [t.lstrip('#') for t in tags_l] + ["gardening", "homestead", "garden tips"], story.get("question", ""), YT_PRIVACY)
        except Exception as e: errors.append(f"YouTube: {e}"); print(f"::error::YouTube failed: {e}")
    if fb_on:
        try: fb_id = post_facebook(mp4, f"{title}\n\n{desc}", title)
        except Exception as e: errors.append(f"Facebook: {e}"); print(f"::error::Facebook failed: {e}")
    if yt_id or fb_id:
        hist.append({"uid": chosen["uid"], "title": chosen["title"], "url": chosen["url"], "source": chosen["src"], "kind": chosen["kind"], "format": fmt,
                     "date": dt.datetime.utcnow().strftime("%Y-%m-%d"), "yt_id": yt_id, "fb_id": fb_id})
        save_hist(hist); print("Saved to history.")
    if errors: raise RuntimeError("; ".join(errors))
    print("Done.")

# ============================ BUILT-IN RENDERER (Gus the gnome) ============================
# compressed copy of the renderer page. Do not edit by hand.
HTML_B64 = (
    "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"
)

if __name__ == "__main__":
    main()
