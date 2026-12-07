#!/usr/bin/env python3
"""Social media growth Shorts: pick a platform update (trend) or an evergreen beginner topic -> Gemini writes a beginner-friendly script with
visual scenes (phone mockups styled like Instagram / TikTok / Facebook, charts, comparisons, steps) -> voice -> render in headless Chrome with the
Sentinel presenter (3D, platform-colored skin) -> post to Facebook, or render only for the YouTube workflow."""
import os, sys, json, re, math, time, random, subprocess, base64, asyncio, hashlib, tempfile, glob
import html as htmllib, array, wave
import datetime as dt
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlparse, urljoin
import xml.etree.ElementTree as ET
import requests

# ============================ CONFIG ============================
FPS = 24
HTML_FILE = "growth.html"
POSTED_FILE = Path(os.environ.get("POSTED_FILE", "posted_growth.json"))
RENDER_ONLY = os.environ.get("RENDER_ONLY", "false").lower() == "true"
OUT_DIR = Path("out"); OUT_DIR.mkdir(exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
GEMINI_KEY = os.environ.get("GEMINI_API_KEY")
FB_TOKEN = os.environ.get("FB_PAGE_TOKEN_GROWTH") or os.environ.get("FB_PAGE_TOKEN")
FB_PAGE_ID = os.environ.get("FB_PAGE_ID_GROWTH") or os.environ.get("FB_PAGE_ID")
FB_VER = os.environ.get("FB_API_VERSION", "v24.0")
DRY = os.environ.get("DRY_RUN", "false").lower() == "true"
USE_IMAGES = os.environ.get("USE_IMAGES", "true").lower() == "true"
MODE = os.environ.get("MODE", "mix").lower()               # mix | trend | evergreen
PLATFORM_PICK = os.environ.get("TOPIC", "all").lower()      # all | instagram | tiktok | facebook
TREND_CHANCE = float(os.environ.get("TREND_CHANCE", "0.4"))
MAX_SECONDS = float(os.environ.get("MAX_SECONDS", "70"))
TTS_ORDER = os.environ.get("TTS_ORDER", "kokoro,edge,piper").split(",")
EDGE_RATE = os.environ.get("EDGE_RATE", "+6%")
KOKORO_DIR = Path.home() / ".cache/kokoro"
CUR = {"kokoro": os.environ.get("KOKORO_VOICE") or "am_michael", "edge": os.environ.get("EDGE_VOICE") or "en-US-GuyNeural"}
PERSONA_PICK = os.environ.get("PERSONA", "auto").lower()
FORMAT_PICK = os.environ.get("FORMAT", "auto").lower()
PIPER_BIN = str(Path.home() / ".cache/piper/piper"); PIPER_VOICE = str(Path.home() / ".cache/piper/en_US-jenny_dioco-medium.onnx")
MUSIC_EXT = ["mp3", "wav", "m4a", "aac", "ogg", "flac", "opus"]; MUSIC_VOLUME = float(os.environ.get("MUSIC_VOLUME", "0.06"))
HIST_KEEP = 1500

# Call to action: not on every video. Comment and share are the most common asks.
CTA_CHANCE = float(os.environ.get("CTA_CHANCE", "0.3"))
CTA_WEIGHTS = {"comment": 3.0, "share": 3.0, "save": 2.0, "follow": 1.5, "like": 0.5}
CTA_LINES = {
    "comment": ["Tell me in the comments which platform you want next.", "Drop a comment with the part that confused you.", "Comment your biggest struggle and I will cover it."],
    "share": ["Send this to a friend who is just starting out.", "Share this with someone who keeps asking about reach.", "Know a beginner? Share this with them."],
    "save": ["Save this so you can follow along later.", "Save this one for your next post."],
    "follow": ["Follow for a simple growth tip every day.", "Follow if you want the next one in this series."],
    "like": ["If this helped, tap like so more beginners see it."],
}

FEEDS = [
    ("Social Media Today", "https://www.socialmediatoday.com/feeds/news/"), ("Social Media Examiner", "https://www.socialmediaexaminer.com/feed/"),
    ("Hootsuite", "https://blog.hootsuite.com/feed/"), ("Sprout Social", "https://sproutsocial.com/insights/feed/"), ("Buffer", "https://buffer.com/resources/rss/"),
    ("Later", "https://later.com/blog/feed/"), ("Metricool", "https://metricool.com/feed/"), ("Agorapulse", "https://www.agorapulse.com/blog/feed/"),
    ("Search Engine Journal", "https://www.searchenginejournal.com/category/social-media/feed/"), ("Meta Newsroom", "https://about.fb.com/news/feed/"),
    ("TikTok Newsroom", "https://newsroom.tiktok.com/en-us/rss"),
]
STOP = set("this that with from have will about their they what when your into over more than been were after which would could says said just also new now first year years week next make made like".split())
PLAT_PATTERNS = {"instagram": r"instagram|reels?|\big\b|threads", "tiktok": r"tiktok|tik tok|fyp", "facebook": r"facebook|\bfb\b|meta business|meta\b|facebook reels|messenger"}
GENERAL_RE = r"social media|algorithm|engagement|followers|creators?|hashtags?|short[- ]form|influencers?|monetiz|analytics|reach|impressions|content strategy|youtube shorts"
def topic_regex(spec):
    spec = (spec or "all").lower()
    if spec in PLAT_PATTERNS: return re.compile(r"\b(" + PLAT_PATTERNS[spec] + r")", re.I)
    return re.compile(r"(" + "|".join(PLAT_PATTERNS.values()) + "|" + GENERAL_RE + ")", re.I)
TOPIC_RE = topic_regex(PLATFORM_PICK)
def detect_platform(text):
    t = text.lower(); score = {p: len(re.findall(rx, t)) for p, rx in PLAT_PATTERNS.items()}
    best = max(score, key=score.get)
    if score[best] == 0: return "general"
    if sorted(score.values())[-2] == score[best] and score[best] > 0: return "general"
    return best

# ---- evergreen topic bank: (topic, platform) where platform is any | instagram | tiktok | facebook. New ideas can also be brainstormed by Gemini. ----
ANY = ["what a hook is and how to write one", "why the first three seconds matter", "how often to post when you are new", "how to find your niche", "how to pick content pillars",
 "how to write captions that get comments", "how hashtags actually work", "what saves and shares tell the algorithm", "how to read your analytics without feeling lost", "why your views suddenly dropped",
 "what watch time and retention mean", "how to get your first one thousand followers", "how to batch create a week of content", "how to repurpose one video on three platforms", "how to use text on screen",
 "why captions and subtitles help", "how replying to comments helps reach", "what a call to action is and how to use one", "how to build a posting schedule you can keep", "what a content calendar is",
 "how to turn followers into customers", "how to use the link in your bio", "how to make a cover image people tap", "how to tell if a trend fits you", "what a shadowban is and which parts are myths",
 "how to collaborate with other creators", "how to ask for shares without begging", "how to write a bio that says what you do", "how to come up with ideas when you have none", "stories versus posts versus short videos",
 "what engagement rate is", "reach versus impressions explained", "how to do a simple content audit", "how to learn from competitors without copying", "how to stay consistent when growth is slow",
 "how to use polls and questions", "how to go live as a beginner", "how to film with just a phone", "how to get good lighting for free", "how to get clear audio on a phone", "how to edit fast with a free app",
 "how to write a script for a short video", "how to use storytelling in short videos", "what to know about music and copyright", "what a content series is and why it works", "how to use trending audio safely",
 "what UGC means", "how to find hashtags for your niche", "how to write a post people want to save", "how to use pinned posts", "how to find your best time to post", "how to avoid creator burnout",
 "how to handle negative comments", "how to keep your account secure", "why buying followers hurts you", "how to start a faceless account", "how to use AI tools for ideas without sounding fake",
 "how to make your very first video", "how to track growth every week", "how to make carousels people swipe", "how to use B-roll", "how to build a personal brand", "how to pick a username",
 "how to write a strong first line", "how to use questions to get comments", "how to use before and after content", "what a pattern interrupt is", "how to choose between quality and quantity",
 "how to find what your audience wants", "how to use a simple posting checklist", "how to measure what matters", "how to grow with a small budget", "how to make evergreen content", "how to use user questions as content"]
IG = ["how Instagram Reels reach people who do not follow you", "how to use Instagram Stories to build trust", "how to set up your Instagram bio so strangers follow", "why carousels get more saves",
 "what to put on your Instagram profile grid", "how to use collab posts to borrow an audience", "how to use Instagram Insights to see what works", "how to use keywords in your Instagram captions",
 "how to use Highlights like a mini website", "how to use the Instagram Reels cover", "how to use Instagram DMs to build relationships", "how to use the Instagram search bar to find ideas"]
TT = ["how the TikTok For You page tests your video with small groups first", "how to use sounds and trends on TikTok without copying", "what the first two seconds of a TikTok need", "how to reply to comments with videos on TikTok",
 "how to use Stitch and Duet to join conversations", "how to pick keywords for TikTok search", "how to use series and part twos on TikTok", "how to batch film a week of TikToks", "how to read TikTok analytics",
 "why TikTok views come in waves", "how to use TikTok captions and hashtags together", "how to turn a TikTok comment into a video idea"]
FB = ["how Facebook Reels reach people outside your friends", "how to grow a Facebook page from zero", "how to use Facebook Groups to build a community", "Facebook page versus Facebook profile for creators",
 "how to use Facebook Stories", "how to make Facebook posts people share", "how to schedule posts with Meta Business Suite", "how to read Facebook Page insights", "how to go live on Facebook",
 "how to write Facebook posts that get comments", "how to use Facebook events to grow", "how to reuse your Reels on Facebook"]
EVERGREEN = [(t, "any") for t in ANY] + [(t, "instagram") for t in IG] + [(t, "tiktok") for t in TT] + [(t, "facebook") for t in FB]
PLAT_WEIGHTS = {"instagram": 35, "tiktok": 33, "facebook": 32}
PLAT_LABEL = {"instagram": "Instagram", "tiktok": "TikTok", "facebook": "Facebook", "general": "social media"}

# Real, sourced stats the script may use (edit these as numbers change). Anything else must be labeled as an example.
STATS = [
 {"plat": "facebook", "text": "Reels account for 29 percent of the time people spend on Facebook", "big": "29%", "label": "of Facebook time is spent on Reels", "src": "Hootsuite 2026"},
 {"plat": "instagram", "text": "Reels account for 46 percent of the time people spend in the Instagram app", "big": "46%", "label": "of Instagram time is spent on Reels", "src": "Hootsuite 2026"},
 {"plat": "general", "text": "Share of marketers using each platform: Instagram 80 percent, Facebook 66 percent, YouTube 60 percent, TikTok 57 percent", "chart": {"kind": "hbar", "title": "Marketers using each platform", "labels": ["Instagram", "Facebook", "YouTube", "TikTok"], "values": [80, 66, 60, 57], "unit": "%"}, "src": "HubSpot 2026"},
 {"plat": "instagram", "text": "62 percent of marketers say short-form video drives the highest engagement on Instagram", "big": "62%", "label": "say short video wins on Instagram", "src": "HubSpot 2026"},
 {"plat": "tiktok", "text": "30 percent of marketers say humor drives the highest engagement on TikTok", "big": "30%", "label": "say humor wins on TikTok", "src": "HubSpot 2026"},
]

STYLE_OPTS = {
    "layout": ["stack", "cornerR", "cornerL", "big", "facecam", "peekR", "peekL", "top"], "capStyle": ["pop", "box", "clean", "neon"], "cardStyle": ["glass", "light", "dark", "sticker", "outline"],
    "palv": ["dark1", "dark2", "mid", "light"], "pattern": ["grid", "dots", "diag", "rings", "scan", "none"], "floaters": ["hearts", "icons", "plus", "none"],
    "trans": ["slide", "pop", "wipe", "drop", "flip", "fade"], "imgStyle": ["polaroid", "tilt", "full", "circle", "stack", "window"],
}
SKINS_BY_PLATFORM = {"facebook": ["fb_blue", "fb_white"], "instagram": ["ig_sunset", "ig_black"], "tiktok": ["tt_neon", "tt_duo"], "general": ["stealth", "white_black", "violet"]}
LIGHT_ALTS = ["#35E0FF", "#FFFFFF", "#FF3B30", "#FF8A1F", "#FFC21A", "#37E58B", "#2D7BFF", "#B16CFF", "#FF3DCB"]

# ============================ HELPERS ============================
def load_hist():
    if POSTED_FILE.exists():
        try: return json.loads(POSTED_FILE.read_text()).get("posted", [])
        except Exception: return []
    return []
def save_hist(h): POSTED_FILE.write_text(json.dumps({"posted": h[-HIST_KEEP:]}, indent=2) + "\n")
def tokens(t): return {w for w in re.findall(r"[a-z0-9]+", t.lower()) if len(w) > 3 and w not in STOP}
def overlap(a, b): return 0.0 if not a or not b else len(a & b) / min(len(a), len(b))
def domain(u):
    try: return urlparse(u).netloc.replace("www.", "")
    except Exception: return ""
def clean(s): return re.sub(r"\s+", " ", htmllib.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()
def txt(el): return clean(el.text) if el is not None and el.text else ""
def parse_date(s):
    if not s: return None
    try: return parsedate_to_datetime(s).timestamp()
    except Exception: pass
    try: return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except Exception: return None
def run(cmd): return subprocess.run(cmd, capture_output=True)
def pick_avoiding(options, hist, key, avoid=2):
    """Random choice that skips the last few values used for this key, so consecutive videos look different."""
    recent = [h.get(key) for h in hist[-avoid:]] if hist else []
    pool = [o for o in options if o not in recent] or list(options)
    return random.choice(pool)
def style_hist(hist, key): return [{key: (h.get("style") or {}).get(key)} for h in hist]
def wchoice(weights): return random.choices(list(weights), weights=list(weights.values()))[0]

# ============================ TREND SOURCES ============================
POOL = []   # every feed item (any age), used to ground evergreen topics with a real article when one matches
def fetch_rss(name, url):
    out = []
    try: r = requests.get(url, headers=UA, timeout=20); r.raise_for_status(); root = ET.fromstring(r.content)
    except Exception as e: print(f"  feed failed: {name}: {e}"); return out
    for el in root.iter():
        if el.tag.split("}")[-1] not in ("item", "entry"): continue
        d = {}
        for ch in el: d.setdefault(ch.tag.split("}")[-1], ch)
        title = txt(d.get("title")); link = ""
        if "link" in d: link = d["link"].get("href") or txt(d["link"])
        summ = txt(d.get("description")) or txt(d.get("summary")) or txt(d.get("content"))
        ts = parse_date(txt(d.get("pubDate")) or txt(d.get("published")) or txt(d.get("updated")))
        if title and link: out.append({"title": title, "url": link.strip(), "src": name, "summary": summ, "ts": ts})
    print(f"  {name}: {len(out)}"); return out
def gather_trends(hist, rx):
    print("Fetching sources..."); items = []
    for n, u in FEEDS: items += fetch_rss(n, u)
    POOL.extend(items); now = time.time(); seen = set(); cands = []
    for it in items:
        uid = hashlib.md5(it["url"].split("?")[0].encode()).hexdigest()[:16]
        if uid in seen: continue
        seen.add(uid); it["uid"] = uid
        if not rx.search(it["title"] + " " + it["summary"][:300]): continue
        age = (now - it["ts"]) / 3600 if it["ts"] else 24
        if age > 96 or age < -1: continue
        it["tok"] = tokens(it["title"]); it["age"] = max(0, age)
        if any(h.get("uid") == uid or overlap(it["tok"], tokens(h.get("title", ""))) >= 0.6 for h in hist): continue
        cands.append(it)
    for it in cands:
        others = {o["src"] for o in cands if o is not it and o["src"] != it["src"] and len(it["tok"] & o["tok"]) >= 3}
        it["score"] = 0.6 * max(0, 1 - it["age"] / 72) + 0.35 * min(len(others), 3) + (0.25 if re.search(r"instagram|tiktok|facebook|reels", it["title"], re.I) else 0) + random.random() * 0.1
    cands.sort(key=lambda x: -x["score"]); print(f"{len(cands)} trend candidates. Top 5:")
    for c in cands[:5]: print(f"  {c['score']:.2f} | {c['src']} | {c['title'][:80]}")
    return cands

# ============================ ARTICLE TEXT + IMAGES ============================
def fetch_page(url):
    try:
        r = requests.get(url, headers=UA, timeout=15)
        if r.status_code != 200 or "html" not in r.headers.get("content-type", ""): return ""
        return r.text
    except Exception: return ""
def article_text(page):
    t = re.sub(r"(?is)<(script|style|noscript|svg|nav|footer|header|form|aside)[^>]*>.*?</\1>", " ", page)
    paras = [clean(p) for p in re.findall(r"(?is)<p[^>]*>(.*?)</p>", t)]
    return " ".join(p for p in paras if len(p) > 60)[:4000]
BAD_IMG = re.compile(r"(logo|icon|avatar|sprite|pixel|tracking|placeholder|default|favicon|badge|banner-ad|\.svg|\.gif|gravatar|author)", re.I)
def extract_images(page, base):
    urls = []
    for pat in (r'<meta[^>]+(?:property|name)=["\'](?:og:image(?::secure_url)?|twitter:image)["\'][^>]*content=["\']([^"\']+)', r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\'](?:og:image|twitter:image)["\']'): urls += re.findall(pat, page, re.I)
    body = re.sub(r"(?is)<(script|style|nav|footer|header|aside)[^>]*>.*?</\1>", " ", page)
    for m in re.findall(r'<img[^>]+(?:data-src|src)=["\']([^"\']+)["\']', body, re.I)[:30]: urls.append(m)
    out, seen = [], set()
    for u in urls:
        u = urljoin(base, htmllib.unescape(u.strip()))
        if not u.startswith("http") or BAD_IMG.search(u) or u in seen: continue
        seen.add(u); out.append(u)
    return out
def prepare_images(urls, tmp, maxn=3):
    got, hashes = [], set()
    for i, u in enumerate(urls[:10]):
        if len(got) >= maxn: break
        try:
            r = requests.get(u, headers=UA, timeout=15, stream=True)
            if r.status_code != 200 or "image" not in r.headers.get("content-type", ""): continue
            data = r.raw.read(8_000_000, decode_content=True); h = hashlib.md5(data).hexdigest()
            if h in hashes or len(data) < 15_000: continue
            raw, jpg = os.path.join(tmp, f"img{i}.bin"), os.path.join(tmp, f"img{i}.jpg"); open(raw, "wb").write(data)
            pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", raw], capture_output=True, text=True)
            w, hh = [int(x) for x in pr.stdout.strip().split(",")[:2]]
            if w < 600 or hh < 340 or not 0.55 < w / hh < 2.6: continue
            if run(["ffmpeg", "-y", "-i", raw, "-frames:v", "1", "-vf", "scale='min(1080,iw)':-2", "-q:v", "3", jpg]).returncode != 0: continue
            hashes.add(h); got.append("data:image/jpeg;base64," + base64.b64encode(open(jpg, "rb").read()).decode()); print(f"  image ok: {w}x{hh} {u[:80]}")
        except Exception as e: print(f"  image skipped: {e}")
    return got

# ============================ HOOKS, FORMATS, PERSONAS ============================
HOOKS = {
 "bold_claim": ("Open with a bold, specific claim that challenges a common habit. Shape: 'Your hashtags are not why nobody sees you.'", ["slam", "stamp", "glitch", "swipe"]),
 "question": ("Open with a question a beginner is quietly asking. Shape: 'Why do your posts get ten views?'", ["bubble", "comment", "typewriter"]),
 "mistake": ("Call out one specific mistake. Shape: 'Stop doing this on your first post.'", ["stamp", "slam", "glitch"]),
 "secret": ("Open with something beginners are rarely told. Shape: 'Nobody explains how reach really starts.'", ["typewriter", "notif", "swipe"]),
 "promise": ("Promise one clear outcome in one sentence. Shape: 'Here is how to get more saves this week.'", ["slam", "swipe", "notif"]),
 "scenario": ("Open mid-scene with a relatable moment. Shape: 'You post. Ten views. Silence.'", ["bubble", "typewriter", "comment"]),
 "myth": ("Open by busting a popular myth. Shape: 'More hashtags do not mean more reach.'", ["stamp", "glitch", "slam"]),
 "challenge": ("Open with a small challenge. Shape: 'Try this for seven days.'", ["notif", "swipe", "stamp"]),
 "versus": ("Open with a tease that sets two things against each other. Shape: 'Instagram or TikTok for beginners?'", ["swipe", "slam", "glitch"]),
 "audience": ("Speak to a specific audience. Shape: 'Under one thousand followers? Watch this.'", ["notif", "slam", "comment"]),
 "list": ("Open with a countdown. Shape: 'Three things killing your reach.'", ["swipe", "slam", "typewriter"]),
 "stat": ("Open with the surprising sourced number from the material. Shape: 'Almost half of Instagram time is Reels.'", ["counter", "slam", "glitch"]),
}
SCENE_SPEC = """SCENES: every beat after the first has a "scene" that is drawn on screen while it is spoken. Types and fields (keep every text short, digits are fine on screen):
- text: {big (max 6 words), small (max 10 words, optional)}
- stat: {big ("29%" or "3 sec"), label (max 8 words), source (exact source name or ""), example (true if not a real sourced number)}
- chart: {kind: bar|hbar|line|donut|funnel, title (max 7 words), labels [2-6 short], values [numbers, same count], unit ("%" or ""), source (or ""), example (true if made up for illustration)}
- compare: {a, b (two things, e.g. "Instagram","TikTok"), rows [2-4 of {label, a, b, win: "a"|"b"|"tie"}], each cell max 5 words}
- steps: {title (max 6 words), items [2-4 steps, max 8 words each]}
- checklist: {title, items [2-5 items, max 7 words each]}
- dodont: {dont [1-3 short], do [1-3 short]}
- myth: {myth (max 12 words), fact (max 14 words)}
- term: {word (max 3 words), meaning (max 14 words), example (max 14 words)}
- post: {title ("Weak hook" or "Strong hook"), verdict: good|bad|none, text (example caption, max 28 words), tags [0-4 words without #], platform: instagram|tiktok|facebook}
- plan: {title, days [3-7 of {d: "Mon", t: "max 4 words"}]}
- phone: {platform: instagram|tiktok|facebook, screen: feed|reel|profile|composer|insights|comments|search, tap (button to highlight; feed: create|like|comment|share|save|profile|post; reel: like|comment|share|follow|profile; profile: follow|followers|bio|grid; composer: record|audio|caption|hashtag|post|share; insights: views|reach|saves|shares|follows|chart; comments: input|like|reply; search: bar|chip|result), note (max 9 words), typed (text typed on screen, max 8 words)}
- photo: {caption (max 8 words)}  (only when the material has pictures; otherwise do not use)
Mix scene types: use at least 3 different types, never the same type more than twice in a row. Prefer phone, chart, compare, steps, post and dodont because beginners need to SEE things."""
RULES = """HARD RULES:
1. Audience is a complete beginner who knows nothing. Define any term the first time you use it, in plain words. Short sentences. No jargon without a one-line explanation.
2. No greeting, no intro, no "so", no "today", no "guys", no "welcome".
3. Facts: use ONLY facts in the SOURCE MATERIAL or the DATA list. Never invent statistics, studies, percentages, follower counts or results. General well-known principles are fine, but keep how-to steps generic (open the app, tap create) and never claim exact menu paths or button names unless the material states them. If a number is only an illustration, set "example": true in that scene. Never promise results (no "go viral", "guaranteed", "overnight").
4. WRITE FOR THE EAR for text to speech: punctuate every beat; spell numbers as words in "say" ("thirty percent", "three seconds"); no symbols, hashtags, emoji, parentheses or slashes in "say". Say "R O I" style letters only for rare acronyms, otherwise avoid acronyms.
5. Never mention being AI, scripts, this video, this channel, subscribing, following or liking. (Calls to action are added separately.)
6. "mood" per beat from: neutral, happy, surprised, suspicious, smug, angry, sad, scanning. Use neutral for at least half of the beats.
7. Beat 1 is the hook and its scene is added automatically. Give "hook_text" (max 8 words, ALL on screen text) and make beat 1 spoken 6 to 14 words in the same style.
8. Be specific and practical. Every video must leave the viewer able to DO one small thing."""
SCHEMA = """Return ONLY JSON:
{"label":"TIP|UPDATE|MYTH|MISTAKES|HOW-TO|VERSUS|BASICS|DATA|PLAN|EXAMPLE","platform":"instagram|tiktok|facebook|general","headline":"title under 11 words","hook_text":"max 8 words","beats":[{"say":"...","mood":"neutral","scene":{"type":"..."}}],"caption":"1-2 sentence caption, no emoji","hashtags":["#tag","#tag","#tag","#tag","#tag"]}"""
INTRO = "You write the voiceover and on-screen scenes for a short video channel that teaches complete beginners how to grow on Instagram, TikTok and Facebook. The narrator is a serious but friendly android analyst who keeps things simple and clear."
PERSONAS = {
 "coach": "- Direct and encouraging. Short commands. Treats the viewer like someone who can do this.\n- Never hypes. Calm confidence.",
 "analyst": "- Calm and data-minded. Likes a clear comparison. Says plainly what is known and what is not.\n- Dry, precise, never cold.",
 "mentor": "- Patient and warm. Explains like to a friend who just started. May use one everyday comparison at most.\n- Never talks down.",
 "insider": "- Quietly knowing. Shares what most beginners miss. A little wry.\n- Always honest about what is not proven.",
 "skeptic": "- Dry and skeptical of quick fixes and myths. Asks what you actually get.\n- Fair: gives credit when something works.",
 "plain": "- The simplest possible words. Every term defined in five words or fewer.\n- Friendly, slow and clear.",
}
FORMATS = {
 "quick_tip": {"label": "TIP", "beats": (4, 5), "words": (28, 62), "trend": True, "ever": True, "desc": """FORMAT: QUICK TIP (about 20 to 30 seconds)
- 4 or 5 beats, 28 to 60 spoken words total, each beat 5 to 13 words.
- Beat 1 hook. Beat 2 the tip in one plain sentence (scene text or term). Beat 3 show it (scene phone, post or steps). Beat 4 why it helps a beginner (scene stat, chart or dodont).
- Last beat: one tiny action for today, ending with a short question."""},
 "update_alert": {"label": "UPDATE", "beats": (5, 6), "words": (62, 112), "trend": True, "ever": False, "desc": """FORMAT: UPDATE ALERT (about 35 to 40 seconds)
- 5 or 6 beats, 62 to 110 spoken words total.
- Beat 1 hook. Beat 2 what changed (scene phone or text). Beat 3 who it affects. Beat 4 why it matters (scene stat/chart ONLY with numbers from the material). Beat 5 what a beginner should do (scene steps or checklist). Last beat: short question."""},
 "mistakes": {"label": "MISTAKES", "beats": (5, 6), "words": (70, 118), "trend": True, "ever": True, "desc": """FORMAT: COMMON MISTAKES (about 40 seconds)
- 5 or 6 beats, 70 to 115 spoken words total.
- Beat 1 hook. Beats 2 and 3: two mistakes, each with scene dodont or post (bad example). Beat 4 the fix (scene steps or phone). Beat 5 a simple rule to remember (scene text). Last beat: short question."""},
 "myth_vs_fact": {"label": "MYTH", "beats": (4, 5), "words": (52, 98), "trend": True, "ever": True, "desc": """FORMAT: MYTH VERSUS FACT (about 30 to 35 seconds)
- 4 or 5 beats, 52 to 95 spoken words total.
- Beat 1 hook. Beat 2 the myth and the fact (scene myth). Beat 3 why people believe it (scene text or term). Beat 4 what to do instead (scene steps, phone or dodont). Last beat: short question."""},
 "how_to": {"label": "HOW-TO", "beats": (7, 8), "words": (112, 160), "trend": True, "ever": True, "desc": """FORMAT: HOW-TO WALKTHROUGH (about 50 to 60 seconds)
- 7 or 8 beats, 112 to 158 spoken words total, each beat 10 to 24 words.
- Beat 1 hook. Beat 2 why this matters (scene stat or text). Beats 3 to 5 the steps, each as a scene phone with the right tap highlighted, or steps. Beat 6 a pro tip (scene post or dodont). Beat 7 quick recap (scene checklist). Last beat: short question."""},
 "versus": {"label": "VERSUS", "beats": (6, 7), "words": (85, 138), "trend": True, "ever": True, "desc": """FORMAT: VERSUS (about 45 to 55 seconds)
- 6 or 7 beats, 85 to 135 spoken words total. Compare two platforms (or two approaches) for a total beginner.
- Beat 1 hook. Beat 2 the main difference (scene compare). Beat 3 a second difference (scene chart or compare). Beat 4 who each is best for (scene dodont or steps). Beat 5 a simple recommendation (scene text). Last beat: short question."""},
 "basics": {"label": "BASICS", "beats": (8, 9), "words": (125, 165), "trend": False, "ever": True, "desc": """FORMAT: BEGINNER BASICS (about 60 to 70 seconds)
- 8 or 9 beats, 125 to 165 spoken words total, each beat 10 to 22 words. Teach one idea from zero.
- Beat 1 hook. Beat 2 define the term (scene term). Beat 3 a plain example (scene post or phone). Beat 4 why it matters (scene chart/stat; example data must say example). Beat 5 a common mistake (scene dodont). Beat 6 how to do it in three steps (scene steps or phone). Beat 7 a simple plan (scene checklist or plan). Last beat: short question."""},
 "data_story": {"label": "DATA", "beats": (5, 6), "words": (70, 115), "trend": True, "ever": False, "desc": """FORMAT: DATA STORY (about 40 seconds)
- 5 or 6 beats, 70 to 115 spoken words total. Built around ONE real number or chart from the DATA or the material.
- Beat 1 hook. Beat 2 the number (scene stat). Beat 3 the chart (scene chart with the same source). Beat 4 what it means in plain words (scene text). Beat 5 what a beginner should do (scene steps or dodont). Last beat: short question."""},
 "week_plan": {"label": "PLAN", "beats": (6, 7), "words": (90, 140), "trend": False, "ever": True, "desc": """FORMAT: SEVEN DAY PLAN (about 45 to 55 seconds)
- 6 or 7 beats, 90 to 138 spoken words total.
- Beat 1 hook. Beat 2 the goal in one sentence (scene text). Beats 3 and 4 the plan day by day (scene plan, then phone or steps). Beat 5 how to know it is working (scene phone insights or chart). Beat 6 one rule to protect consistency (scene dodont). Last beat: short question."""},
 "before_after": {"label": "EXAMPLE", "beats": (5, 6), "words": (62, 110), "trend": False, "ever": True, "desc": """FORMAT: BEFORE AND AFTER (about 35 to 40 seconds)
- 5 or 6 beats, 62 to 110 spoken words total.
- Beat 1 hook. Beat 2 the weak version (scene post with verdict bad). Beat 3 what is wrong with it (scene dodont). Beat 4 the stronger version (scene post with verdict good). Beat 5 the one rule behind the change (scene text or term). Last beat: short question."""},
}
BAD_START = re.compile(r"^(hey|hi|hello|so|ok|okay|yo|welcome|guys|today|alright|listen|well)\b", re.I)
BAD_ANY = re.compile(r"\b(as an ai|language model|this video|this channel|subscribe|follow (us|me|for)|like and share|smash|let that sink in|you won'?t believe|go viral|viral overnight|guaranteed|overnight success|get rich|10k followers fast|secret hack)\b", re.I)

# ============================ TOPIC CHOICE ============================
def ask_gemini(prompt, tokens_out=8192, temp=0.85):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_KEY}"
    body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": temp, "topP": 0.95, "maxOutputTokens": tokens_out, "responseMimeType": "application/json", "thinkingConfig": {"thinkingBudget": 0}}}
    try: r = requests.post(url, json=body, timeout=120); r.raise_for_status(); return r.json()["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as e: print(f"  Gemini error: {e}"); return None
def parse_json(raw):
    try: return json.loads(re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip())
    except Exception: return None
def brainstorm(platform, hist):
    """Fresh evergreen idea from Gemini, so the channel never runs out of topics."""
    recent = [h.get("seed") or h.get("title", "") for h in hist[-60:]]
    p = f"Suggest ONE new evergreen beginner topic about growing on {PLAT_LABEL.get(platform, 'social media')}. It must be practical, true for years, and different from all of these:\n- " + "\n- ".join(x for x in recent if x)[:2500] + '\nReturn ONLY JSON: {"topic":"how to ... (max 14 words)"}'
    j = parse_json(ask_gemini(p, 300, 1.0) or "") or {}
    t = str(j.get("topic", "")).strip()
    return t if 8 < len(t) < 120 else None
def related_article(topic, platform):
    tk = tokens(topic); best, bs = None, 0
    for it in POOL:
        s = len(tk & tokens(it["title"] + " " + it["summary"][:200]))
        if platform in PLAT_PATTERNS and not re.search(PLAT_PATTERNS[platform], (it["title"] + it["summary"]).lower()): s -= 1
        if s > bs: best, bs = it, s
    return best if best and bs >= 2 else None
def relevant_stats(platform):
    return [s for s in STATS if s["plat"] in (platform, "general")][:3]
def build_trend_facts(c):
    parts = [f"MODE: trend (a recent update or story)", f"Headline: {c['title']}", f"Source: {c['src']}"]
    if c["summary"]: parts.append("Summary: " + c["summary"][:800])
    page = fetch_page(c["url"])
    if page:
        art = article_text(page)
        if art: parts.append("Article text: " + art)
    return "\n".join(parts), (extract_images(page, c["url"]) if page else [])
def build_ever_facts(topic, platform, fmt, other):
    parts = ["MODE: evergreen (no news story; teach a well-established beginner idea)", f"TOPIC: {topic}", f"PLATFORM: {PLAT_LABEL.get(platform, 'all platforms')}"]
    if fmt == "versus": parts.append(f"COMPARE: {PLAT_LABEL.get(platform)} versus {PLAT_LABEL.get(other)}")
    st = relevant_stats(platform)
    if st: parts.append("DATA YOU MAY USE (real, cite the source exactly):\n" + "\n".join(f"- {s['text']} (source: {s['src']})" for s in st))
    art = related_article(topic, platform); imgs = []; src = ""
    if art:
        page = fetch_page(art["url"]); txt_ = article_text(page) if page else ""
        if txt_: parts.append(f"REFERENCE ARTICLE (from {art['src']}, you may use its facts):\n{txt_[:2500]}"); src = art["src"]; imgs = extract_images(page, art["url"])
    parts.append("NO other statistics are available. Illustrative numbers must be marked example. Keep steps generic and safe.")
    return "\n".join(parts), imgs, src
def choose_format(hist, mode, has_data, forced):
    if forced in FORMATS: return forced
    opts = [k for k, f in FORMATS.items() if (f["trend"] if mode == "trend" else f["ever"]) and (has_data or k != "data_story")]
    recent = [h.get("format") for h in hist[-3:]]
    pool = [k for k in opts if k not in recent] or opts
    return random.choice(pool)

# ============================ SCRIPT WRITING ============================
def num_words(n):
    ones = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(); tens = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
    def u100(x): return ones[x] if x < 20 else tens[x // 10] + ("" if x % 10 == 0 else " " + ones[x % 10])
    if 1900 <= n <= 2099: return u100(n // 100) + " " + (u100(n % 100) if n % 100 >= 10 else ("hundred" if n % 100 == 0 else "oh " + ones[n % 100]))
    if n < 100: return u100(n)
    if n < 1000: return ones[n // 100] + " hundred" + ("" if n % 100 == 0 else " " + u100(n % 100))
    if n < 1_000_000: return num_words(n // 1000) + " thousand" + ("" if n % 1000 == 0 else " " + num_words(n % 1000))
    return str(n)
def spell_digits(s): return re.sub(r"(?<![\w.])\d{1,6}(?![\w.])", lambda m: num_words(int(m.group())), s)
def known_sources(ctx): return {s["src"].lower() for s in STATS} | ({ctx["source"].lower()} if ctx.get("source") else set())
def ground_scenes(story, ctx):
    """Charts and stats may only claim a source we actually have; everything else is labeled as an example."""
    ok = known_sources(ctx)
    for b in story["beats"]:
        sc = b.get("scene") or {}
        if sc.get("type") in ("stat", "chart"):
            if str(sc.get("source", "")).strip().lower() not in ok: sc["source"] = ""; sc["example"] = True
            elif sc.get("example"): sc["source"] = ""
def validate(s, fmt, hook, has_images):
    try:
        f = FORMATS[fmt]; beats = s["beats"]; lo_b, hi_b = f["beats"]
        if not lo_b <= len(beats) <= hi_b: return f"need {lo_b} to {hi_b} beats"
        for b in beats: b["say"] = spell_digits(str(b["say"]))
        words = sum(len(b["say"].split()) for b in beats); lo, hi = f["words"]
        if not lo <= words <= hi: return f"spoken words must be {lo} to {hi} (got {words})"
        if BAD_START.search(beats[0]["say"].strip()): return "first beat starts with a greeting or filler"
        if any(BAD_ANY.search(b["say"]) for b in beats): return "contains a banned phrase or a hype promise"
        if not s.get("headline") or len(s["headline"].split()) > 12: return "headline missing or too long"
        ht = str(s.get("hook_text", "")).strip()
        if not ht or len(ht.split()) > 9: return "hook_text missing or longer than 8 words"
        if len(beats[0]["say"].split()) > 16: return "beat 1 too long"
        if not any(re.search(r"[,.!?]", b["say"]) for b in beats): return "no punctuation in the script"
        types = [str((b.get("scene") or {}).get("type", "")) for b in beats[1:]]
        for i, t in enumerate(types):
            if t == "photo" and not has_images: b = beats[i + 1]; b["scene"] = {"type": "text", "big": " ".join(b["say"].split()[:4])}; types[i] = "text"
        if len(set(types)) < min(3, len(types)): return "use at least 3 different scene types"
        for i in range(2, len(types)):
            if types[i] == types[i - 1] == types[i - 2]: return "same scene type three times in a row"
        return None
    except Exception as e: return f"bad structure: {e}"
def make_script(ctx, facts, persona, fmt, hook_key, has_images):
    feedback = ""; hook_text = HOOKS[hook_key][0]
    for attempt in range(3):
        extra = f"\nTARGET PLATFORM: {PLAT_LABEL.get(ctx['platform'])}. Set \"platform\" in the JSON to \"{ctx['platform']}\"." + ("\nCOMPARE TWO PLATFORMS: " + PLAT_LABEL[ctx['platform']] + " and " + PLAT_LABEL[ctx['other']] + "." if fmt == "versus" else "")
        prompt = (f"{INTRO}\n\nNARRATOR PERSONALITY:\n{PERSONAS[persona]}\n\n{FORMATS[fmt]['desc']}\n\nHOOK STYLE FOR BEAT 1 AND hook_text: {hook_text}\n\n{SCENE_SPEC}\n\n{RULES}\n\n{SCHEMA}\n{extra}\n\nSOURCE MATERIAL:\n{facts}\n{feedback}")
        raw = ask_gemini(prompt)
        if not raw: continue
        s = parse_json(raw)
        if not isinstance(s, dict): feedback = "\nYour last answer was not valid JSON. Return only the JSON object."; continue
        err = validate(s, fmt, hook_key, has_images)
        if err: print(f"  script rejected: {err}"); feedback = f"\nYour last answer was rejected: {err}. Fix it."; continue
        ground_scenes(s, ctx); return s
    return None

# ============================ STYLE PICKS (so consecutive videos never look alike) ============================
def pick_styles(hist, platform, hook_key):
    h = hist[-3:]; st = {}
    for k, opts in STYLE_OPTS.items():
        recent = [(x.get("style") or {}).get(k) for x in h[-2:]]; pool = [o for o in opts if o not in recent] or opts; st[k] = random.choice(pool)
    rs = [(x.get("style") or {}).get("skin") for x in h[-1:]]; sk = [o for o in SKINS_BY_PLATFORM[platform] if o not in rs] or SKINS_BY_PLATFORM[platform]; st["skin"] = random.choice(sk)
    st["tilt"] = random.random() < 0.5; st["light"] = random.choice(LIGHT_ALTS) if random.random() < 0.3 else None; st["eyes"] = random.choice(LIGHT_ALTS) if random.random() < 0.2 else "match"
    rv = [(x.get("style") or {}).get("hookVis") for x in h[-2:]]; vp = [v for v in HOOKS[hook_key][1] if v not in rv] or HOOKS[hook_key][1]; st["hookVis"] = random.choice(vp)
    return st

# ============================ EMBEDDED RENDERER PAGE ============================
HTML_SRC = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Growth Shorts renderer</title>
<script src="three.min.js"></script>
<style>
  html,body{margin:0;height:100%;background:#0a0818;color:#ece9ff;font:14px system-ui,sans-serif}
  #app{display:flex;flex-direction:column;height:100%}
  canvas#c{flex:1;min-height:0;width:100%;object-fit:contain;background:#0a0818}
  #bar{display:flex;gap:10px;align-items:center;padding:8px 12px;background:#15112f}
  #bar button{background:#2a2160;color:#ece9ff;border:1px solid #4b3fa0;border-radius:6px;padding:6px 14px;font:inherit;cursor:pointer}
  #seek{flex:1;accent-color:#ffc93c}
</style>
</head>
<body>
<div id="app">
  <canvas id="c" width="720" height="1280"></canvas>
  <div id="bar"><button id="play">Play</button><input id="seek" type="range" min="0" max="30" step="0.01" value="0" aria-label="Scrub"><span id="time">0.0</span></div>
</div>
<script>
(function () {
const T3 = THREE, TAU = Math.PI * 2, PI = Math.PI;

// ======================= helpers =======================
const C = (h) => new T3.Color(h).convertSRGBToLinear();
const sRGB = (t) => { t.encoding = T3.sRGBEncoding; t.anisotropy = 4; return t; };
const M = (c, o) => new T3.MeshStandardMaterial(Object.assign({ color: C(c), metalness: 0.1, roughness: 0.5 }, o || {}));
const MP = (c, o) => new T3.MeshPhysicalMaterial(Object.assign({ color: C(c), metalness: 0, roughness: 0.3, clearcoat: 1, clearcoatRoughness: 0.08 }, o || {}));
const BM = (c, o) => new T3.MeshBasicMaterial(Object.assign({ color: C(c) }, o || {}));
const GLOW = (c, i) => new T3.MeshStandardMaterial({ color: C(c), emissive: C(c), emissiveIntensity: i || 2, roughness: 0.4 });
const G = (p, x = 0, y = 0, z = 0) => { const g = new T3.Group(); g.position.set(x, y, z); p.add(g); return g; };
const S = (p, m, x = 0, y = 0, z = 0, sx = 1, sy = 1, sz = 1, r = 1) => { const o = new T3.Mesh(new T3.SphereGeometry(r, 40, 30), m); o.position.set(x, y, z); o.scale.set(sx, sy, sz); p.add(o); return o; };
const CY = (p, m, rt, rb, h, x = 0, y = 0, z = 0) => { const o = new T3.Mesh(new T3.CylinderGeometry(rt, rb, h, 32), m); o.position.set(x, y, z); p.add(o); return o; };
const CO = (p, m, r, h, x = 0, y = 0, z = 0, seg = 24) => { const o = new T3.Mesh(new T3.ConeGeometry(r, h, seg), m); o.position.set(x, y, z); p.add(o); return o; };
const TO = (p, m, R, r, x = 0, y = 0, z = 0, arc = TAU) => { const o = new T3.Mesh(new T3.TorusGeometry(R, r, 16, 64, arc), m); o.position.set(x, y, z); p.add(o); return o; };
const BXM = (p, m, w, h, d, x = 0, y = 0, z = 0) => { const o = new T3.Mesh(new T3.BoxGeometry(w, h, d), m); o.position.set(x, y, z); p.add(o); return o; };
// smooth lathe-turned shape: pts are [radius, y]
function LA(p, m, pts, seg, x = 0, y = 0, z = 0) {
  m.side = T3.DoubleSide;
  const sp = new T3.SplineCurve(pts.map((a) => new T3.Vector2(a[0], a[1])));
  const o = new T3.Mesh(new T3.LatheGeometry(sp.getPoints(pts.length * 10), seg || 40), m); o.position.set(x, y, z); p.add(o); return o;
}
function tex2(w, h, fn) { const c = document.createElement('canvas'); c.width = w; c.height = h; fn(c.getContext('2d'), w, h); return sRGB(new T3.CanvasTexture(c)); }
const chartTex = () => tex2(256, 192, (g, w, h) => { g.fillStyle = '#07101f'; g.fillRect(0, 0, w, h); g.strokeStyle = 'rgba(120,200,255,.18)'; g.lineWidth = 2; for (let i = 1; i < 5; i++) { g.beginPath(); g.moveTo(0, i * 38); g.lineTo(w, i * 38); g.stroke(); }
  g.strokeStyle = '#4ADE80'; g.lineWidth = 8; g.lineJoin = 'round'; g.lineCap = 'round'; g.beginPath(); g.moveTo(20, 160); g.lineTo(80, 120); g.lineTo(130, 135); g.lineTo(190, 70); g.lineTo(235, 30); g.stroke();
  g.fillStyle = '#35E0FF'; g.font = '800 20px system-ui'; g.fillText('REACH +248%', 14, 26); });
const textTex = (txt, bg, fg, size = 64) => tex2(256, 128, (g, w, h) => { g.fillStyle = bg; g.fillRect(0, 0, w, h); g.fillStyle = fg; g.font = `900 ${size}px system-ui`; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(txt, w / 2, h / 2 + 4); });
function glowSprite(col, size, op) {
  const c = document.createElement('canvas'); c.width = c.height = 64; const g = c.getContext('2d'), gr = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  gr.addColorStop(0, col); gr.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = gr; g.fillRect(0, 0, 64, 64);
  const sp = new T3.Sprite(new T3.SpriteMaterial({ map: sRGB(new T3.CanvasTexture(c)), blending: T3.AdditiveBlending, transparent: true, depthWrite: false, opacity: op || 0.6 })); sp.scale.set(size, size, 1); return sp;
}
function holoScreen(parent, x, y, z, ry) {
  const g = G(parent, x, y, z); g.rotation.y = ry;
  const pl = new T3.Mesh(new T3.PlaneGeometry(0.9, 0.68), new T3.MeshBasicMaterial({ map: chartTex(), transparent: true, opacity: 0.88, side: T3.DoubleSide })); g.add(pl);
  g.add(new T3.LineSegments(new T3.EdgesGeometry(new T3.PlaneGeometry(0.9, 0.68)), new T3.LineBasicMaterial({ color: C('#35E0FF') })));
  return g;
}
// studio reflection environment so metal and ceramic look real
function makeEnv(rd) {
  const sc = new T3.Scene();
  const c = document.createElement('canvas'); c.width = 512; c.height = 256; const g = c.getContext('2d'), gr = g.createLinearGradient(0, 0, 0, 256);
  gr.addColorStop(0, '#0a0e26'); gr.addColorStop(0.42, '#27408f'); gr.addColorStop(0.5, '#9cc2ff'); gr.addColorStop(0.58, '#27408f'); gr.addColorStop(1, '#04050c'); g.fillStyle = gr; g.fillRect(0, 0, 512, 256);
  sc.add(new T3.Mesh(new T3.SphereGeometry(30, 48, 24), new T3.MeshBasicMaterial({ map: sRGB(new T3.CanvasTexture(c)), side: T3.BackSide })));
  const box = (w, h, col, x, y, z) => { const m = new T3.Mesh(new T3.PlaneGeometry(w, h), new T3.MeshBasicMaterial({ color: new T3.Color(col[0], col[1], col[2]), side: T3.DoubleSide })); m.position.set(x, y, z); m.lookAt(0, 0, 0); sc.add(m); };
  box(10, 6, [6, 6, 6.5], 8, 9, 12); box(2, 14, [0, 3, 4], -14, 2, 6); box(2, 14, [4, 0.8, 3], 14, 2, -10); box(14, 2, [2.5, 2.5, 3], 0, 14, -4);
  const pm = new T3.PMREMGenerator(rd); const env = pm.fromScene(sc, 0.03).texture; pm.dispose(); return env;
}

// ======================= articulated hand (palm + 4 fingers x 3 joints + 3-joint thumb) =======================
function buildHand(p, s, c) {
  const k = c.k || 1, g = G(p, 0, 0, 0), r = 0.0125 * k;
  S(g, c.seg, 0, -0.065 * k, 0, 0.056 * k, 0.062 * k, 0.026 * k);
  BXM(g, c.back, 0.1 * k, 0.085 * k, 0.012 * k, 0, -0.07 * k, -0.022 * k);
  CY(g, c.joint, 0.044 * k, 0.05 * k, 0.03 * k, 0, -0.005 * k, 0);
  const seg = (parent, len, rad, last) => { CY(parent, c.seg, rad * 0.88, rad, len, 0, -len / 2, 0); S(parent, c.joint, 0, 0, 0, rad * 1.1, rad * 1.1, rad * 1.1); if (last) S(parent, c.tip, 0, -len, 0, rad * 0.9, rad * 0.9, rad * 0.9); };
  const fingers = [[-0.04, [0.042, 0.03, 0.024]], [-0.013, [0.047, 0.034, 0.026]], [0.013, [0.044, 0.032, 0.025]], [0.04, [0.036, 0.026, 0.021]]].map(([x, L]) => {
    const root = G(g, x * k, -0.115 * k, 0), a = G(root, 0, 0, 0), b = G(a, 0, -L[0] * k, 0), d = G(b, 0, -L[1] * k, 0);
    seg(a, L[0] * k, r); seg(b, L[1] * k, r * 0.92); seg(d, L[2] * k, r * 0.85, true); return { root, a, b, d };
  });
  const troot = G(g, -s * 0.052 * k, -0.045 * k, 0.004 * k), ta = G(troot, 0, 0, 0), tb = G(ta, 0, -0.034 * k, 0), td = G(tb, 0, -0.03 * k, 0);
  seg(ta, 0.034 * k, r * 1.15); seg(tb, 0.03 * k, r * 1.05); seg(td, 0.025 * k, r * 0.95, true);
  return { g, fingers, thumb: { root: troot, a: ta, b: tb, d: td }, s };
}
function poseHand(h, curl, th, spread) {
  h.fingers.forEach((f, i) => { const c = Array.isArray(curl) ? curl[i] : curl; f.root.rotation.z = (i - 1.5) * (spread || 0) * 0.12; f.a.rotation.x = -c * 1.25; f.b.rotation.x = -c * 1.45; f.d.rotation.x = -c * 1.0; });
  const t = h.thumb; t.root.rotation.z = -h.s * (0.75 - th * 0.35); t.root.rotation.x = -0.15 - th * 0.35; t.a.rotation.x = -th * 0.5; t.b.rotation.x = -th * 0.7; t.d.rotation.x = -th * 0.6;
}

const SKINS = {
  stealth: { arm: { base: '#1a1e29' }, plate: { base: '#303848' }, metal: 0.9, rough: 0.3, under: '#0d0f15', light: '#35E0FF' },
  white_black: { arm: { base: '#EEF0F5', design: 'circuit', dc: '#12141a', rep: [2, 2] }, plate: { base: '#D3D7E2', design: 'grid', dc: '#15171c', rep: [3, 3] }, metal: 0.5, rough: 0.3, under: '#262a33', light: '#2D7BFF' },
  violet: { arm: { base: '#150f26', design: 'circuit', dc: '#8a5bff', rep: [2, 2] }, plate: { base: '#241a45' }, metal: 0.85, rough: 0.3, under: '#0a0714', light: '#B16CFF' },
  fb_blue: { arm: { base: '#1877F2', design: 'stripes', dc: '#ffffff', sw: 12, rep: [5, 1] }, plate: { base: '#F4F8FF' }, metal: 0.55, rough: 0.28, under: '#0a2a66', light: '#FFFFFF' },
  fb_white: { arm: { base: '#F2F6FF', design: 'circuit', dc: '#1877F2', rep: [2, 2] }, plate: { base: '#1877F2' }, metal: 0.5, rough: 0.3, under: '#0a2a66', light: '#1877F2' },
  ig_sunset: { arm: { base: '#D62976', design: 'grad', cols: ['#FEDA75', '#FA7E1E', '#D62976', '#962FBF', '#4F5BD5'] }, plate: { base: '#1a0f1f' }, metal: 0.6, rough: 0.3, under: '#12081a', light: '#FEDA75' },
  ig_black: { arm: { base: '#0f0b12', design: 'stripes', dc: '#E1306C', sw: 14, rep: [5, 1] }, plate: { base: '#2a1030', design: 'grad', cols: ['#962FBF', '#D62976', '#FA7E1E'] }, metal: 0.7, rough: 0.3, under: '#0a060d', light: '#FA7E1E' },
  tt_neon: { arm: { base: '#08090d', design: 'stripes2', dc: '#25F4EE', dc2: '#FE2C55', sw: 10, rep: [5, 1] }, plate: { base: '#14161d' }, metal: 0.8, rough: 0.3, under: '#050507', light: '#25F4EE', eye: '#FE2C55' },
  tt_duo: { arm: { base: '#0b0c10', design: 'carbon', rep: [8, 8] }, plate: { base: '#FE2C55' }, metal: 0.7, rough: 0.3, under: '#050507', light: '#FE2C55', eye: '#25F4EE' },
};
const EXPR = {
  Neutral:    { stern: [0.1, 0.1], sy: [1, 1], sx: 1, oy: 0, browS: [0.2, 0.2], browY: [0, 0], smile: 0, tilt: 0, open: 0, scan: 0 },
  Angry:      { stern: [0.4, 0.4], sy: [0.7, 0.7], sx: 1.1, oy: -0.004, browS: [0.5, 0.5], browY: [-0.012, -0.012], smile: -0.6, tilt: 0, open: 0, scan: 0 },
  Happy:      { stern: [-0.2, -0.2], sy: [0.6, 0.6], sx: 1.05, oy: 0.004, browS: [-0.05, -0.05], browY: [0.012, 0.012], smile: 1, tilt: 0, open: 0.2, scan: 0 },
  Sad:        { stern: [-0.38, -0.38], sy: [0.9, 0.9], sx: 0.95, oy: -0.008, browS: [-0.35, -0.35], browY: [0.006, 0.006], smile: -1, tilt: 0, open: 0, scan: 0 },
  Surprised:  { stern: [0, 0], sy: [1.9, 1.9], sx: 0.8, oy: 0.006, browS: [0, 0], browY: [0.035, 0.035], smile: 0, tilt: 0, open: 0.7, scan: 0 },
  Suspicious: { stern: [0.05, 0.3], sy: [1, 0.4], sx: 1, oy: 0, browS: [-0.12, 0.45], browY: [0.02, -0.008], smile: -0.2, tilt: 0.4, open: 0, scan: 0 },
  Smug:       { stern: [0.05, 0.05], sy: [0.45, 0.45], sx: 1.1, oy: -0.004, browS: [0.12, 0.25], browY: [0, 0], smile: 0.5, tilt: -0.5, open: 0, scan: 0 },
  Scanning:   { stern: [0.12, 0.12], sy: [0.8, 0.8], sx: 1.2, oy: 0, browS: [0.2, 0.2], browY: [0, 0], smile: 0, tilt: 0, open: 0, scan: 1 },
};
const NAME = { neutral: 'Neutral', happy: 'Happy', surprised: 'Surprised', suspicious: 'Suspicious', smug: 'Smug', angry: 'Angry', sad: 'Sad', scanning: 'Scanning' };
const RS = { sx: 0.05, sz: 0.15, ex: -0.25, ry: -PI / 2, c: [0.5, 0.55, 0.6, 0.66], th: 0.4, sp: 0, osc: 0 }, LS = { sx: 0.05, sz: -0.15, ex: -0.25, ry: PI / 2, c: [0.5, 0.55, 0.6, 0.66], th: 0.4, sp: 0, osc: 0 };
const OPEN_R = { sx: -0.5, sz: 0.5, ex: -1.0, ry: 0, c: [0.12, 0.1, 0.14, 0.18], th: 0.1, sp: 0.9, osc: 0 }, OPEN_L = { sx: -0.5, sz: -0.5, ex: -1.0, ry: 0, c: [0.14, 0.12, 0.16, 0.2], th: 0.12, sp: 0.9, osc: 0 };
const POSES = {
  rest: { R: RS, L: LS }, present: { R: OPEN_R, L: LS }, explain: { R: OPEN_R, L: OPEN_L },
  point: { R: { sx: -0.95, sz: 0.3, ex: -0.5, ry: PI, c: [0.0, 0.95, 0.95, 0.95], th: 0.75, sp: 0.3, osc: 0 }, L: LS },
  wave: { R: { sx: -0.2, sz: 2.35, ex: -0.5, ry: 0, c: [0.05, 0.05, 0.05, 0.05], th: 0.05, sp: 1.2, osc: 1 }, L: LS },
};
function patTex(d) {
  const t = tex2(256, 256, (g, w, h) => {
    g.fillStyle = d.base; g.fillRect(0, 0, w, h); const dc = d.dc || '#ffffff'; g.strokeStyle = dc; g.fillStyle = dc;
    let seed = 7; const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
    if (d.design === 'stripes') { const sw = d.sw || 12; g.fillRect(w / 2 - sw - 8, 0, sw, h); g.fillRect(w / 2 + 8, 0, sw, h); }
    else if (d.design === 'stripes2') { const sw = d.sw || 10; g.fillStyle = dc; g.fillRect(w / 2 - sw - 10, 0, sw, h); g.fillStyle = d.dc2 || '#fff'; g.fillRect(w / 2 + 2, 0, sw, h); }
    else if (d.design === 'grad') { const gr = g.createLinearGradient(0, 0, 0, h); d.cols.forEach((cc, i) => gr.addColorStop(i / Math.max(1, d.cols.length - 1), cc)); g.fillStyle = gr; g.fillRect(0, 0, w, h); }
    else if (d.design === 'circuit') { g.lineWidth = 3; for (let i = 0; i < 26; i++) { let x = Math.floor(rnd() * 16) * 16, y = Math.floor(rnd() * 16) * 16; g.beginPath(); g.moveTo(x, y); for (let k = 0; k < 4; k++) { if (rnd() < 0.5) x += (rnd() < 0.5 ? -1 : 1) * 16 * (1 + Math.floor(rnd() * 3)); else y += (rnd() < 0.5 ? -1 : 1) * 16 * (1 + Math.floor(rnd() * 3)); g.lineTo(x, y); } g.stroke(); g.beginPath(); g.arc(x, y, 5, 0, TAU); g.fill(); } }
    else if (d.design === 'grid') { g.lineWidth = 2; for (let i = 0; i <= 256; i += 64) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i, 256); g.stroke(); g.beginPath(); g.moveTo(0, i); g.lineTo(256, i); g.stroke(); } }
    else if (d.design === 'carbon') { for (let y = 0; y < 256; y += 8) for (let x = 0; x < 256; x += 8) { g.fillStyle = ((x + y) / 8) % 2 === 0 ? 'rgba(255,255,255,.07)' : 'rgba(0,0,0,.25)'; g.fillRect(x, y, 8, 8); } }
  });
  t.wrapS = t.wrapT = T3.RepeatWrapping; const r = d.rep || [1, 1]; t.repeat.set(r[0], r[1]); return t;
}
function buildBot(parent, rim, envOK) {
  const root = G(parent, 0, 0, 0), em = envOK ? 1 : 0.35;
  const arm = new T3.MeshStandardMaterial({ color: 0xffffff, map: patTex(SKINS.stealth.arm), metalness: 0.9 * em, roughness: 0.3 });
  const plate = new T3.MeshStandardMaterial({ color: 0xffffff, map: patTex(SKINS.stealth.plate), metalness: 0.9 * em, roughness: 0.3 });
  const under = M('#0d0f15', { metalness: 0.5, roughness: 0.55 }), trim = GLOW('#35E0FF', 2.2), glass = MP('#04050a', { roughness: 0.08 }), eyeM = GLOW('#9FF3FF', 3);
  [-1, 1].forEach((s) => {
    S(root, arm, s * 0.19, -1.43, 0.1, 0.15, 0.085, 0.29); LA(root, plate, [[0.135, -1.4], [0.1, -1.2], [0.085, -1.0], [0.11, -0.84]], 36, s * 0.19);
    S(root, arm, s * 0.19, -0.8, 0.02, 0.125, 0.125, 0.14); S(root, trim, s * 0.19, -0.8, 0.15, 0.03, 0.03, 0.02); LA(root, arm, [[0.11, -0.78], [0.15, -0.55], [0.17, -0.3], [0.15, -0.12]], 36, s * 0.19);
  });
  LA(root, plate, [[0.2, -0.22], [0.3, -0.12], [0.36, 0.05], [0.3, 0.14]], 40).scale.z = 0.68;
  LA(root, arm, [[0.3, 0.08], [0.4, 0.25], [0.5, 0.55], [0.53, 0.78], [0.4, 0.97], [0.18, 1.02]], 48).scale.z = 0.62;
  const core = G(root, 0, 0.5, 0.325); TO(core, plate, 0.11, 0.03); S(core, trim, 0, 0, 0, 0.065, 0.065, 0.04); const coreSp = glowSprite('rgba(255,255,255,1)', 0.5, 0.7); core.add(coreSp);
  [-1, 1].forEach((s) => { S(root, plate, s * 0.58, 0.9, 0, 0.25, 0.2, 0.27); TO(root, trim, 0.22, 0.007, s * 0.58, 0.8, 0).rotation.x = PI / 2; });
  CY(root, under, 0.08, 0.095, 0.22, 0, 1.06, 0);
  const head = G(root, 0, 1.1, 0); S(head, arm, 0, 0.16, 0, 0.22, 0.27, 0.25);
  const vis = new T3.Mesh(new T3.SphereGeometry(1, 40, 16, PI / 2 - 0.9, 1.8, PI * 0.33, PI * 0.24), glass); vis.position.set(0, 0.16, 0); vis.scale.set(0.226, 0.276, 0.256); head.add(vis);
  const ec = { rx: 0.228, ry: 0.278, rz: 0.258, cy: 0.16 }, ell = (phi, th) => new T3.Vector3(-ec.rx * Math.cos(phi) * Math.sin(th), ec.cy + ec.ry * Math.cos(th), ec.rz * Math.sin(phi) * Math.sin(th));
  const eyes = [-1, 1].map((sg) => { const phiC = PI / 2 + sg * 0.4, P = ell(phiC, PI * 0.44), piv = G(head, P.x, P.y, P.z); piv.userData.base = P.clone();
    const m = new T3.Mesh(new T3.SphereGeometry(1, 24, 6, phiC - 0.24, 0.48, PI * 0.415, PI * 0.05), eyeM); m.position.set(-P.x, ec.cy - P.y, -P.z); m.scale.set(ec.rx, ec.ry, ec.rz); piv.add(m); return piv; });
  const hs = glowSprite('rgba(255,255,255,1)', 0.55, 0.35); hs.position.set(0, 0.21, 0.29); head.add(hs);
  const bars = []; for (let i = 0; i < 7; i++) bars.push(BXM(head, trim, 0.022, 0.04, 0.02, (i - 3) * 0.04, 0, 0.205)); const brows = [];
  [-1, 1].forEach((s) => { S(head, plate, s * 0.14, 0.03, 0.12, 0.07, 0.12, 0.13); CY(head, plate, 0.07, 0.07, 0.07, s * 0.225, 0.16, 0).rotation.z = PI / 2; TO(head, trim, 0.05, 0.008, s * 0.262, 0.16, 0).rotation.y = PI / 2; brows.push(BXM(head, plate, 0.17, 0.035, 0.06, s * 0.09, 0.34, 0.21)); });
  CY(head, under, 0.012, 0.012, 0.35, 0.23, 0.42, -0.05); S(head, trim, 0.23, 0.6, -0.05, 0.025, 0.025, 0.025);
  const mkArm = (s) => { const sh = G(root, s * 0.58, 0.85, 0); S(sh, arm, 0, 0, 0, 0.11, 0.11, 0.11); LA(sh, arm, [[0.075, -0.5], [0.095, -0.3], [0.115, -0.1], [0.1, 0]], 28);
    const el = G(sh, 0, -0.5, 0); S(el, plate, 0, 0, 0, 0.095, 0.095, 0.095); LA(el, plate, [[0.075, -0.5], [0.115, -0.42], [0.1, -0.25], [0.085, -0.05]], 28); TO(el, trim, 0.1, 0.007, 0, -0.43, 0).rotation.x = PI / 2;
    const hd = buildHand(el, s, { k: 1.25, seg: arm, joint: plate, tip: trim, back: plate }); hd.g.position.set(0, -0.5, 0); return { sh, el, hd }; };
  const R = mkArm(1), L = mkArm(-1);
  let lightHex = '#35E0FF', eyeSel = 'match', eyeOverride = null, fireAmt = 0;
  const st = JSON.parse(JSON.stringify(EXPR.Neutral)), ps = JSON.parse(JSON.stringify(POSES.rest)), base = new T3.Color(), red = C('#FF3D5E');
  const refreshEyes = () => { const hex = eyeSel === 'match' ? (eyeOverride || lightHex) : eyeSel, on = !!hex; base.copy(C(on ? hex : '#050505')); eyeM.emissiveIntensity = on ? 3 : 0; hs.material.color.copy(base); hs.material.opacity = on ? 0.35 : 0; };
  const lerpObj = (a, b, k) => { Object.keys(b).forEach((key) => { const v = b[key]; if (Array.isArray(v)) v.forEach((x, i) => { a[key][i] += (x - a[key][i]) * k; }); else if (typeof v === 'number') a[key] += (v - a[key]) * k; }); };
  const api = {
    setSkin(name) { const sk = SKINS[name] || SKINS.stealth; arm.map = patTex(sk.arm); plate.map = patTex(sk.plate); arm.metalness = sk.metal * em; plate.metalness = sk.metal * em; arm.roughness = sk.rough; plate.roughness = Math.min(0.6, sk.rough + 0.02); under.color.copy(C(sk.under)); arm.needsUpdate = true; plate.needsUpdate = true; eyeOverride = sk.eye || null; api.setLight(sk.light); return sk; },
    setLight(hex) { lightHex = hex; const on = !!hex; trim.color.copy(C(on ? hex : '#101114')); trim.emissive.copy(C(on ? hex : '#000000')); trim.emissiveIntensity = on ? 2.2 : 0; coreSp.material.color.copy(C(on ? hex : '#000000')); coreSp.material.opacity = on ? 0.7 : 0; rim.color.copy(C(on ? hex : '#202a40')); refreshEyes(); },
    setEyes(sel) { eyeSel = sel; refreshEyes(); },
    update(t, o, b, ctl) {
      lerpObj(st, EXPR[NAME[ctl.expr]] || EXPR.Neutral, 0.14); lerpObj(ps, POSES[ctl.pose] || POSES.present, 0.12);
      head.rotation.y = ctl.look * 0.9 + Math.sin(t * 0.8) * 0.06 + Math.sin(t * 1.4) * 0.12 * st.scan; head.rotation.x = Math.sin(t * 1.1) * 0.02 - o * 0.03; root.rotation.y = ctl.look * 0.5 + Math.sin(t * 0.7) * 0.06;
      eyes.forEach((p, i) => { const sg = i ? 1 : -1; p.rotation.z = sg * st.stern[i]; p.scale.set(st.sx, Math.max(0.04, st.sy[i] * (1 - b)), 1); p.position.set(p.userData.base.x + Math.sin(t * 2.2) * 0.04 * st.scan, p.userData.base.y + st.oy, p.userData.base.z); brows[i].rotation.z = sg * st.browS[i]; brows[i].position.y = 0.34 + st.browY[i]; });
      const f = ctl.fire || 0; eyeM.color.copy(base).lerp(red, f); eyeM.emissive.copy(eyeM.color); eyeM.emissiveIntensity = (base.r + base.g + base.b > 0.001 || f > 0 ? 3 : 0) + o * 1.5 + f * 4;
      bars.forEach((bb, i) => { const d = (i - 3) / 3; bb.position.y = st.smile * 0.012 * (d * d - 0.3) + st.tilt * d * 0.006; bb.scale.y = 0.4 + (o + st.open) * (0.5 + 2.5 * Math.abs(Math.sin(t * 22 + i * 1.7))); });
      core.scale.setScalar(1 + Math.sin(t * 3) * 0.08);
      [[R, ps.R, 1], [L, ps.L, -1]].forEach(([A, P, sg]) => { const w = Math.sin(t * 7) * 0.18 * P.osc; A.sh.rotation.set(P.sx + Math.sin(t * 2.2) * (0.03 + o * 0.08), 0, P.sz + sg * 0 + w); A.el.rotation.set(P.ex + Math.sin(t * 2.9) * (0.03 + o * 0.1), 0, 0); A.hd.g.rotation.y = P.ry; poseHand(A.hd, P.c.map((v, i) => v + Math.sin(t * 5 + i) * o * 0.05), P.th, P.sp); });
    },
  };
  api.setSkin('stealth'); return { api, eyes, root };
}
function create(size) {
  const canvas = document.createElement('canvas'); canvas.width = canvas.height = size;
  const rd = new T3.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: true }); rd.setPixelRatio(1); rd.setSize(size, size, false); rd.setClearColor(0x000000, 0);
  rd.outputEncoding = T3.sRGBEncoding; rd.toneMapping = T3.ACESFilmicToneMapping; rd.toneMappingExposure = 1.05;
  const scene = new T3.Scene(), cam = new T3.PerspectiveCamera(35, 1, 0.1, 60); let envOK = true; try { scene.environment = makeEnv(rd); } catch (e) { envOK = false; console.log('env failed: ' + e); }
  scene.add(new T3.AmbientLight(0xffffff, envOK ? 0.25 : 0.7)); const key = new T3.DirectionalLight(0xffffff, envOK ? 0.9 : 1.1); key.position.set(2.5, 3.5, 5); scene.add(key);
  const rim = new T3.PointLight(0x35e0ff, 1.4, 14); rim.position.set(-3, 1.5, -2); scene.add(rim); const rim2 = new T3.PointLight(0xff3dcb, 1.0, 14); rim2.position.set(3, 0.5, -2); scene.add(rim2);
  const pivot = new T3.Group(); scene.add(pivot); const B = buildBot(pivot, rim, envOK), api = B.api, up = api.update;
  const v = new T3.Vector3(); let pts = { eyeL: { x: 0, y: 0 }, eyeR: { x: 0, y: 0 } };
  api.update = function (t, o, b, ctl) {
    up(t, o, b, ctl); cam.position.set(0, ctl.camY, ctl.camZ); cam.lookAt(0, ctl.camY - 0.05, 0); rd.render(scene, cam);
    const pj = (obj) => { obj.getWorldPosition(v); v.project(cam); return { x: (v.x * 0.5 + 0.5) * size, y: (-v.y * 0.5 + 0.5) * size }; }; pts = { eyeL: pj(B.eyes[0]), eyeR: pj(B.eyes[1]) };
  };
  api.eyePoints = () => pts; api.canvas = canvas; api.envOK = envOK; return api;
}
window.BOT3D = { create };
})();

</script>
<script>
const CW = 720, CH = 1280, FPS = 24, TAU = Math.PI * 2, PI = Math.PI;
const cl = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const lerp = (a, b, t) => a + (b - a) * t;
const easeOut = (t) => 1 - Math.pow(1 - t, 3);
const easeBack = (t) => { const c = 1.70158; return 1 + (c + 1) * Math.pow(t - 1, 3) + c * Math.pow(t - 1, 2); };
const easeInOut = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
const hexRGB = (h) => { h = String(h || '#000'); if (h[0] !== '#') return [0, 0, 0]; if (h.length === 4) h = '#' + h[1] + h[1] + h[2] + h[2] + h[3] + h[3]; const n = parseInt(h.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; };
const hexA = (h, a) => { const [r, g, b] = hexRGB(h); return `rgba(${r},${g},${b},${a})`; };
const mixHex = (a, b, t) => { const A = hexRGB(a), B = hexRGB(b); return '#' + [0, 1, 2].map((i) => Math.round(lerp(A[i], B[i], t)).toString(16).padStart(2, '0')).join(''); };
const isLightHex = (h) => { const [r, g, b] = hexRGB(h); return (r * 299 + g * 587 + b * 114) / 1000 > 150; };
const FONT = '"Montserrat", "Arial Black", Impact, sans-serif';
const EMOJI = '"Noto Color Emoji", "Apple Color Emoji", "Segoe UI Emoji", sans-serif';
function seeded(seed) { let a = (seed >>> 0) || 1; return () => { a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
const cv = document.getElementById('c');
const ctx = cv.getContext('2d');

// ---------- drawing helpers ----------
function rr(c, x, y, w, h, r) { c.beginPath(); c.roundRect(x, y, w, h, Math.max(0, Math.min(r, w / 2, h / 2))); }
function tx(c, s, x, y, size, col, weight, al, base) { c.font = `${weight || 800} ${size}px ${FONT}`; c.fillStyle = col; c.textAlign = al || 'left'; c.textBaseline = base || 'alphabetic'; c.fillText(s, x, y); }
function wrapText(c, text, maxW) { const words = String(text).split(/\s+/), lines = []; let cur = ''; for (const w of words) { const t = cur ? cur + ' ' + w : w; if (c.measureText(t).width > maxW && cur) { lines.push(cur); cur = w; } else cur = t; } if (cur) lines.push(cur); return lines; }
function fitWrap(c, text, maxW, maxH, start, min, lh = 1.12, weight = 900) { let s = start; for (;;) { c.font = `${weight} ${s}px ${FONT}`;
const L = wrapText(c, text, maxW); if (L.length * s * lh <= maxH || s <= min) return { size: s, lines: L, lh, weight }; s -= 2; } }
function fit1(c, text, maxW, start, min, weight = 900) { let s = start; for (;;) { c.font = `${weight} ${s}px ${FONT}`; if (c.measureText(text).width <= maxW || s <= min) return s; s -= 2; } }
function drawLines(c, f, x, y, col, al) { c.font = `${f.weight} ${f.size}px ${FONT}`; c.fillStyle = col; c.textAlign = al || 'left'; c.textBaseline = 'alphabetic'; f.lines.forEach((l, i) => c.fillText(l, x, y + i * f.size * f.lh)); }
function blob(c, x, y, r, col, a) { if (a <= 0.001) return; const g = c.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, hexA(col, a)); g.addColorStop(1, hexA(col, 0)); c.fillStyle = g; c.fillRect(x - r, y - r, r * 2, r * 2); }
function countUp(big, lt) { const m = /^([^0-9-]*)(-?[\d,]*\.?\d+)(.*)$/.exec(big); if (!m) return big; const num = parseFloat(m[2].replace(/,/g, '')), dec = (m[2].split('.')[1] || '').length, k = easeOut(cl(lt / 0.9)), v = num * k; const s = dec ? v.toFixed(dec) : (m[2].includes(',') ? Math.round(v).toLocaleString('en-US') : String(Math.round(v))); return m[1] + s + m[3]; }
function coverDraw(c, img, x, y, w, h, zoom, px, py) { const s = Math.max(w / img.width, h / img.height) * zoom, dw = img.width * s, dh = img.height * s; c.drawImage(img, x + (w - dw) / 2 + (px || 0), y + (h - dh) / 2 + (py || 0), dw, dh); }
function pill(c, x, y, w, h, fill, label, tc, size, weight) { rr(c, x, y, w, h, h / 2); c.fillStyle = fill; c.fill(); if (label) tx(c, label, x + w / 2, y + h / 2 + size * 0.36, size, tc, weight || 800, 'center'); }
function chip(c, label, cx, cy, fill, fg, size) { c.font = `800 ${size}px ${FONT}`; const w = c.measureText(label).width + size * 1.6, h = size * 1.9; pill(c, cx - w / 2, cy - h / 2, w, h, fill, label, fg, size, 800); return w; }
function strokeP(c, col, lw) { c.strokeStyle = col; c.lineWidth = lw; c.lineJoin = 'round'; c.lineCap = 'round'; c.stroke(); }

// ---------- icons (centered at x,y, size s) ----------
function icoHeart(c, x, y, s, col, fill) { c.save(); c.translate(x, y); c.beginPath(); c.moveTo(0, s * 0.9); c.bezierCurveTo(-s * 1.5, -s * 0.1, -s * 0.7, -s * 1.1, 0, -s * 0.35); c.bezierCurveTo(s * 0.7, -s * 1.1, s * 1.5, -s * 0.1, 0, s * 0.9); c.closePath(); if (fill) { c.fillStyle = col; c.fill(); } else strokeP(c, col, s * 0.18); c.restore(); }
function icoComment(c, x, y, s, col, fill) { c.save(); c.translate(x, y); c.beginPath(); c.ellipse(0, -s * 0.1, s, s * 0.85, 0, 0, TAU); c.moveTo(-s * 0.5, s * 0.6); c.lineTo(-s * 0.95, s * 1.1); c.lineTo(-s * 0.1, s * 0.78); if (fill) { c.fillStyle = col; c.fill(); } else strokeP(c, col, s * 0.18); c.restore(); }
function icoShare(c, x, y, s, col, fill) { c.save(); c.translate(x, y); c.beginPath(); c.moveTo(-s, -s * 0.15); c.lineTo(s, -s * 0.95); c.lineTo(s * 0.35, s * 0.95); c.lineTo(-s * 0.05, s * 0.2); c.closePath(); if (fill) { c.fillStyle = col; c.fill(); } else { strokeP(c, col, s * 0.18); c.beginPath(); c.moveTo(-s * 0.05, s * 0.2); c.lineTo(s, -s * 0.95); strokeP(c, col, s * 0.14); } c.restore(); }
function icoSave(c, x, y, s, col, fill) { c.save(); c.translate(x, y); c.beginPath(); c.moveTo(-s * 0.7, -s); c.lineTo(s * 0.7, -s); c.lineTo(s * 0.7, s); c.lineTo(0, s * 0.45); c.lineTo(-s * 0.7, s); c.closePath(); if (fill) { c.fillStyle = col; c.fill(); } else strokeP(c, col, s * 0.18); c.restore(); }
function icoPlus(c, x, y, s, col, lw) { c.save(); c.beginPath(); c.moveTo(x - s, y); c.lineTo(x + s, y); c.moveTo(x, y - s); c.lineTo(x, y + s); strokeP(c, col, lw || s * 0.3); c.restore(); }
function icoSearch(c, x, y, s, col) { c.save(); c.beginPath(); c.arc(x - s * 0.15, y - s * 0.15, s * 0.7, 0, TAU); c.moveTo(x + s * 0.4, y + s * 0.4); c.lineTo(x + s * 0.95, y + s * 0.95); strokeP(c, col, s * 0.2); c.restore(); }
function icoHome(c, x, y, s, col, fill) { c.save(); c.beginPath(); c.moveTo(x - s, y); c.lineTo(x, y - s); c.lineTo(x + s, y); c.lineTo(x + s * 0.75, y); c.lineTo(x + s * 0.75, y + s * 0.9); c.lineTo(x - s * 0.75, y + s * 0.9); c.lineTo(x - s * 0.75, y); c.closePath(); if (fill) { c.fillStyle = col; c.fill(); } else strokeP(c, col, s * 0.18); c.restore(); }
function icoPlay(c, x, y, s, col) { c.save(); c.beginPath(); c.moveTo(x - s * 0.6, y - s * 0.8); c.lineTo(x + s * 0.8, y); c.lineTo(x - s * 0.6, y + s * 0.8); c.closePath(); c.fillStyle = col; c.fill(); c.restore(); }
function icoNote(c, x, y, s, col) { c.save(); c.beginPath(); c.arc(x - s * 0.35, y + s * 0.6, s * 0.4, 0, TAU); c.fillStyle = col; c.fill(); c.beginPath(); c.moveTo(x + s * 0.05, y + s * 0.6); c.lineTo(x + s * 0.05, y - s * 0.8); c.lineTo(x + s * 0.7, y - s * 0.55); strokeP(c, col, s * 0.2); c.restore(); }
function icoCheck(c, x, y, s, col, lw) { c.save(); c.beginPath(); c.moveTo(x - s * 0.8, y); c.lineTo(x - s * 0.2, y + s * 0.6); c.lineTo(x + s * 0.85, y - s * 0.6); strokeP(c, col, lw || s * 0.35); c.restore(); }
function icoCross(c, x, y, s, col, lw) { c.save(); c.beginPath(); c.moveTo(x - s * 0.7, y - s * 0.7); c.lineTo(x + s * 0.7, y + s * 0.7); c.moveTo(x + s * 0.7, y - s * 0.7); c.lineTo(x - s * 0.7, y + s * 0.7); strokeP(c, col, lw || s * 0.35); c.restore(); }
function icoDots(c, x, y, s, col) { c.fillStyle = col; [-1, 0, 1].forEach((k) => { c.beginPath(); c.arc(x + k * s * 0.7, y, s * 0.2, 0, TAU); c.fill(); }); }
function avatar(c, x, y, r, col, ring) {
  c.save();
  if (ring) { const g = c.createLinearGradient(x - r, y + r, x + r, y - r); ring.forEach((cc, i) => g.addColorStop(i / Math.max(1, ring.length - 1), cc)); c.strokeStyle = g; c.lineWidth = Math.max(2, r * 0.12); c.beginPath(); c.arc(x, y, r * 1.12, 0, TAU); c.stroke(); }
  c.beginPath(); c.arc(x, y, r, 0, TAU); c.fillStyle = col; c.fill(); c.clip();
  c.fillStyle = 'rgba(255,255,255,0.55)'; c.beginPath(); c.arc(x, y - r * 0.18, r * 0.34, 0, TAU); c.fill(); c.beginPath(); c.ellipse(x, y + r * 0.85, r * 0.7, r * 0.55, 0, 0, TAU); c.fill();
  c.restore();
}

// ---------- platform themes (colors only, no logos) ----------
const THEMES = {
  instagram: { id: 'instagram', name: 'Instagram', acc: '#E1306C', grad: ['#FEDA75', '#FA7E1E', '#D62976', '#962FBF', '#4F5BD5'] },
  tiktok: { id: 'tiktok', name: 'TikTok', acc: '#FE2C55', acc2: '#25F4EE' },
  facebook: { id: 'facebook', name: 'Facebook', acc: '#1877F2', acc2: '#42B72A' },
  general: { id: 'general', name: 'Social Media', acc: '#7C5CFF', acc2: '#35E0FF' },
};
const ACCS = { instagram: ['#E1306C', '#FA7E1E', '#962FBF', '#FEDA75'], tiktok: ['#FE2C55', '#25F4EE', '#B26BFF', '#FFD84D'], facebook: ['#1877F2', '#42B72A', '#FFC83D', '#8BB8FF'], general: ['#7C5CFF', '#35E0FF', '#FF3DCB', '#FFD84D'] };
const HIS = { instagram: '#FEDA75', tiktok: '#25F4EE', facebook: '#FFC83D', general: '#FFD84D' };
const BGV = {
  instagram: { dark1: ['#12061f', '#3b0f4f'], dark2: ['#0a0a0a', '#1c1c24'], mid: ['#962FBF', '#E1306C'], light: ['#fff1f5', '#ffd9e6'] },
  tiktok: { dark1: ['#05070d', '#0b1a24'], dark2: ['#000000', '#1a0a12'], mid: ['#0b1a24', '#3a0f2a'], light: ['#f2fdff', '#ffe8ee'] },
  facebook: { dark1: ['#06142e', '#0b3a8a'], dark2: ['#0b0f17', '#1b2433'], mid: ['#1877F2', '#0a4aa8'], light: ['#eef4ff', '#d7e6ff'] },
  general: { dark1: ['#0b0720', '#251046'], dark2: ['#07090f', '#171c2b'], mid: ['#5b3cff', '#b14cff'], light: ['#f4f2ff', '#e2deff'] },
};
const LABELS = { TIP: '#4ADE80', UPDATE: '#FF6B57', MYTH: '#FFC93C', MISTAKES: '#FF5C7A', 'HOW-TO': '#35E0FF', VERSUS: '#B26BFF', BASICS: '#8BB8FF', DATA: '#4DE1FF', PLAN: '#FF9F1C', EXAMPLE: '#FF3DCB' };
const CARDS = {
  glass: { fill: 'rgba(14,12,34,0.74)', stroke: 'acc', lw: 3, fg: '#FFFFFF', sub: 'rgba(255,255,255,0.72)', line: 'rgba(255,255,255,0.16)', shadow: true },
  light: { fill: '#FFFFFF', stroke: 'rgba(0,0,0,0.10)', lw: 2, fg: '#15122b', sub: '#5b5d73', line: 'rgba(0,0,0,0.10)', shadow: true },
  dark: { fill: '#14122b', stroke: 'rgba(255,255,255,0.14)', lw: 2, fg: '#FFFFFF', sub: '#a9acc8', line: 'rgba(255,255,255,0.14)', shadow: true },
  sticker: { fill: '#FFFFFF', stroke: '#111111', lw: 6, fg: '#111111', sub: '#444444', line: 'rgba(0,0,0,0.2)', shadow: false },
  outline: { fill: 'rgba(0,0,0,0.30)', stroke: 'hi', lw: 5, fg: '#FFFFFF', sub: 'rgba(255,255,255,0.8)', line: 'rgba(255,255,255,0.2)', shadow: false },
};
const LAYOUTS = {
  stack:   { cr: [28, 112, 664, 650], cap: { x: 360, y: 838, w: 650 }, cam: 'full', mode: 'norm', anch: [[360, 1068, 0.8], [195, 1078, 0.72], [525, 1078, 0.72]] },
  cornerR: { cr: [28, 112, 664, 830], cap: { x: 290, y: 1062, w: 520 }, cam: 'full', mode: 'norm', anch: [[585, 1070, 0.62], [610, 995, 0.58], [545, 1085, 0.66]] },
  cornerL: { cr: [28, 112, 664, 830], cap: { x: 430, y: 1062, w: 520 }, cam: 'full', mode: 'norm', anch: [[135, 1070, 0.62], [110, 995, 0.58], [175, 1085, 0.66]] },
  big:     { cr: [60, 112, 600, 500], cap: { x: 360, y: 668, w: 640 }, cam: 'full', mode: 'norm', anch: [[360, 1020, 1.12], [270, 1020, 1.02], [450, 1020, 1.02]] },
  facecam: { cr: [28, 352, 664, 720], cap: { x: 360, y: 1160, w: 650 }, cam: 'face', mode: 'circle', circle: { x: 586, y: 232, r: 112 }, anch: [[586, 232, 1]] },
  peekR:   { cr: [28, 112, 664, 800], cap: { x: 300, y: 1080, w: 540 }, cam: 'full', mode: 'norm', anch: [[700, 1000, 1.05], [680, 905, 1.0]] },
  peekL:   { cr: [28, 112, 664, 800], cap: { x: 420, y: 1080, w: 540 }, cam: 'full', mode: 'norm', anch: [[20, 1000, 1.05], [40, 905, 1.0]] },
  top:     { cr: [28, 400, 664, 690], cap: { x: 360, y: 1160, w: 650 }, cam: 'full', mode: 'norm', anch: [[360, 250, 0.66], [190, 262, 0.6], [530, 262, 0.6]] },
};
const CAMS = { full: [0.1, 7.8], bust: [0.6, 5.4], face: [1.25, 3.5] };
const SCENE_TYPES = ['text', 'stat', 'chart', 'compare', 'steps', 'checklist', 'dodont', 'myth', 'term', 'post', 'plan', 'phone', 'photo', 'hook', 'cta'];
const MOODS = ['neutral', 'happy', 'surprised', 'suspicious', 'smug', 'angry', 'sad', 'scanning'];
const LEAD = 0.15, GAP = 0.12, TAIL = 0.7;

let STORY = null, BEATS = [], TL = null, ENV = null, DURS = [], IMGS = [], BGBLUR = null, STYLE = null, TH = THEMES.general, ACC = ACCS.general, HI = '#FFD84D';
let BGC = ['#0b0720', '#251046'], LIGHTBG = false, LAYOUT = LAYOUTS.stack, RND = Math.random, EVENTS = [], CTA = null, PTS = null, BOT = null, ANCH = [], FLOAT = [];

// ---------- scene normalizing (never trust the model) ----------
const sstr = (v, n) => String(v == null ? '' : v).replace(/\s+/g, ' ').trim().slice(0, n || 80);
const sarr = (v, n, m) => (Array.isArray(v) ? v : []).slice(0, n).map((x) => sstr(x, m)).filter(Boolean);
function normScene(sc, say) {
  if (!sc || typeof sc !== 'object') sc = {};
  const fallback = () => ({ type: 'text', big: sstr(say.split(/\s+/).slice(0, 5).join(' '), 40), small: '' });
  const t = SCENE_TYPES.includes(sc.type) ? sc.type : 'text', o = { type: t };
  const plat = ['instagram', 'tiktok', 'facebook'].includes(sc.platform) ? sc.platform : '';
  switch (t) {
    case 'text': o.big = sstr(sc.big, 44); o.small = sstr(sc.small, 80); if (!o.big) return fallback(); break;
    case 'stat': o.big = sstr(sc.big, 14); o.label = sstr(sc.label, 60); o.source = sstr(sc.source, 40); o.example = !!sc.example || !o.source; if (!o.big) return fallback(); break;
    case 'chart': {
      const labels = sarr(sc.labels, 6, 14), values = (Array.isArray(sc.values) ? sc.values : []).slice(0, 6).map(Number).filter((v) => isFinite(v));
      const n = Math.min(labels.length, values.length); if (n < 2) return fallback();
      o.kind = ['bar', 'line', 'hbar', 'donut', 'funnel'].includes(sc.kind) ? sc.kind : 'bar'; o.title = sstr(sc.title, 44); o.labels = labels.slice(0, n); o.values = values.slice(0, n); o.unit = sstr(sc.unit, 4);
      o.source = sstr(sc.source, 40); o.example = !!sc.example || !o.source; break;
    }
    case 'compare': {
      const rows = (Array.isArray(sc.rows) ? sc.rows : []).slice(0, 4).map((r) => ({ label: sstr(r && r.label, 22), a: sstr(r && r.a, 34), b: sstr(r && r.b, 34), win: ['a', 'b', 'tie'].includes(r && r.win) ? r.win : '' })).filter((r) => r.a && r.b);
      if (rows.length < 1) return fallback(); o.a = sstr(sc.a, 16) || 'A'; o.b = sstr(sc.b, 16) || 'B'; o.rows = rows; break;
    }
    case 'steps': case 'checklist': { o.title = sstr(sc.title, 36); o.items = sarr(sc.items, t === 'steps' ? 4 : 5, 56); if (o.items.length < 2) return fallback(); break; }
    case 'dodont': o.do = sarr(sc.do, 3, 48); o.dont = sarr(sc.dont, 3, 48); if (!o.do.length || !o.dont.length) return fallback(); break;
    case 'myth': o.myth = sstr(sc.myth, 90); o.fact = sstr(sc.fact, 100); if (!o.myth || !o.fact) return fallback(); break;
    case 'term': o.word = sstr(sc.word, 24); o.meaning = sstr(sc.meaning, 100); o.example = sstr(sc.example, 100); if (!o.word || !o.meaning) return fallback(); break;
    case 'post': o.platform = plat; o.title = sstr(sc.title, 28); o.text = sstr(sc.text, 190); o.tags = sarr(sc.tags, 4, 22); o.verdict = ['good', 'bad'].includes(sc.verdict) ? sc.verdict : ''; if (!o.text) return fallback(); break;
    case 'plan': { o.title = sstr(sc.title, 30); o.days = (Array.isArray(sc.days) ? sc.days : []).slice(0, 7).map((d) => ({ d: sstr(d && d.d, 5), t: sstr(d && d.t, 30) })).filter((d) => d.t); if (o.days.length < 3) return fallback(); break; }
    case 'phone': o.platform = plat; o.screen = ['feed', 'reel', 'profile', 'composer', 'insights', 'comments', 'search'].includes(sc.screen) ? sc.screen : 'feed'; o.tap = sstr(sc.tap, 14).toLowerCase(); o.note = sstr(sc.note, 70); o.typed = sstr(sc.typed, 70);
      o.chips = sarr(sc.chips, 5, 16); o.comments = sarr(sc.comments, 4, 60); o.metrics = sarr(sc.metrics, 4, 14); break;
    case 'photo': o.caption = sstr(sc.caption, 60); break;
    case 'hook': o.text = sstr(sc.text, 60); o.vis = sstr(sc.vis, 12) || 'slam'; o.num = sstr(sc.num, 12); break;
    case 'cta': o.kind = ['comment', 'share', 'save', 'follow', 'like'].includes(sc.kind) ? sc.kind : 'comment'; break;
  }
  return o;
}
const MOOD_BY_SCENE = { stat: ['surprised', 'neutral'], myth: ['suspicious', 'smug'], dodont: ['angry', 'neutral'], chart: ['scanning', 'neutral'], compare: ['smug', 'neutral'], cta: ['happy'], hook: ['neutral', 'suspicious', 'surprised'], plan: ['happy', 'neutral'] };
const POSE_BY_SCENE = { steps: ['explain', 'point', 'present'], checklist: ['explain', 'present'], phone: ['explain', 'point', 'present'], chart: ['present', 'point'], stat: ['point', 'present'], compare: ['explain', 'present'], myth: ['point', 'explain'], dodont: ['point', 'explain'],
  hook: ['point', 'wave', 'present'], cta: ['wave', 'point'], term: ['present', 'rest', 'explain'], text: ['present', 'rest'], post: ['present', 'explain'], plan: ['present', 'explain'], photo: ['present', 'rest'] };
const pickFrom = (a, r) => a[Math.floor(r() * a.length) % a.length];

window.setStory = function (s) {
  const rnd = seeded(s.seed || 12345); RND = seeded((((s.seed || 12345) ^ 0x9e3779b9) >>> 0) || 1);
  const plat = THEMES[s.platform] ? s.platform : 'general';
  const label = String(s.label || 'TIP').toUpperCase();
  STORY = { label: LABELS[label] ? label : 'TIP', platform: plat, source: sstr(s.source, 26), format: s.format || '' };
  TH = THEMES[plat]; ACC = ACCS[plat]; HI = HIS[plat];
  const palv = BGV[plat][s.palv] ? s.palv : 'dark1'; BGC = BGV[plat][palv]; LIGHTBG = palv === 'light';
  STYLE = { card: CARDS[s.cardStyle] ? s.cardStyle : 'glass', cap: ['pop', 'box', 'clean', 'neon'].includes(s.capStyle) ? s.capStyle : 'pop', pat: ['grid', 'dots', 'diag', 'rings', 'scan', 'none'].includes(s.pattern) ? s.pattern : 'grid',
    floaters: ['hearts', 'icons', 'plus', 'none'].includes(s.floaters) ? s.floaters : 'none', trans: ['slide', 'pop', 'wipe', 'drop', 'flip', 'fade'].includes(s.trans) ? s.trans : 'slide', imgStyle: s.imgStyle || 'tilt', tilt: !!s.tilt };
  LAYOUT = LAYOUTS[s.layout] || LAYOUTS.stack;
  FLOAT = Array.from({ length: 11 }, () => ({ x: rnd() * CW, y0: rnd() * (CH + 200), sp: 18 + rnd() * 34, s: 10 + rnd() * 16, ph: rnd() * TAU, k: Math.floor(rnd() * 4) }));
  if (BOT) { try { BOT.api.setSkin(s.skin || 'stealth'); if (s.light) BOT.api.setLight(s.light); BOT.api.setEyes(s.eyes || 'match'); const cm = CAMS[LAYOUT.cam]; BOT.camY = cm[0]; BOT.camZ = cm[1]; } catch (e) { console.log('skin error: ' + e); } }
  let prevPose = '', prevPose2 = '', prevAnch = -1;
  BEATS = (s.beats || []).map((b, i) => {
    const say = String(b.say || '').trim(), scene = normScene(b.scene, say);
    const words = say.split(/\s+/).filter(Boolean).map((r) => ({ raw: r, txt: r.replace(/^["\u201C'\u2018]+|["\u201D\u2019']+$/g, '').replace(/[.,;:]+$/, '').toUpperCase(), t0: 0, t1: 0 }));
    let mood = MOODS.includes(b.mood) ? b.mood : pickFrom(MOOD_BY_SCENE[scene.type] || ['neutral'], rnd);
    if (b.mood === undefined && rnd() < 0.5) mood = 'neutral';
    let pose = pickFrom(POSE_BY_SCENE[scene.type] || ['present'], rnd), guard = 0; while ((pose === prevPose || pose === prevPose2) && guard++ < 4) pose = pickFrom(['present', 'explain', 'point', 'rest', 'wave'], rnd);
    prevPose2 = prevPose; prevPose = pose;
    const n = LAYOUT.anch.length; let ai = n > 1 ? Math.floor(rnd() * n) : 0; if (i === 0) ai = 0; else if (n > 1 && ai === prevAnch) ai = (ai + 1) % n; prevAnch = ai;
    return { say, scene, mood, pose, ai, words, chunks: makeChunks(words), cta: b.cta || null, dir: rnd() < 0.5 ? -1 : 1, side: rnd() < 0.5 ? -1 : 1, jx: (rnd() - 0.5) * 18, jr: (rnd() - 0.5) * 0.016 };
  });
  return { lines: BEATS.map((b) => b.say) };
};
function makeChunks(words) { const ch = []; let a = 0, len = 0; for (let j = 0; j < words.length; j++) { len += words[j].txt.length + 1; const end = /[.,!?;:]$/.test(words[j].raw) || (j - a + 1) >= 3 || len > 18; if (end || j === words.length - 1) { ch.push({ a, b: j }); a = j + 1; len = 0; } } return ch; }
window.setImages = async function (urls) {
  IMGS = []; BGBLUR = null;
  const got = await Promise.all((urls || []).map((u) => new Promise((res) => { const im = new Image(); im.onload = () => res(im); im.onerror = () => res(null); im.src = u; })));
  IMGS = got.filter(Boolean);
  if (IMGS.length) { BGBLUR = document.createElement('canvas'); BGBLUR.width = CW; BGBLUR.height = CH; const b = BGBLUR.getContext('2d'); b.filter = 'blur(26px) brightness(0.6) saturate(1.2)'; coverDraw(b, IMGS[0], 0, 0, CW, CH, 1.3, 0, 0); b.filter = 'none'; b.fillStyle = 'rgba(8,6,24,0.5)'; b.fillRect(0, 0, CW, CH); }
  return IMGS.length;
};
window.setVoice = function (durs) {
  DURS = BEATS.map((b, i) => (durs[i] > 0 ? durs[i] : Math.max(1.0, b.words.length * 0.34)));
  const starts = [], E = []; let t = LEAD;
  BEATS.forEach((b, i) => {
    starts.push(t); E.push(i === 0 ? 0 : t - GAP / 2);
    const wt = b.words.map((w) => w.txt.length + 1 + (/[.!?]$/.test(w.raw) ? 3.5 : /[,;:]$/.test(w.raw) ? 2 : 0)), sum = wt.reduce((x, y) => x + y, 0) || 1; let acc = 0;
    b.words.forEach((w, j) => { w.t0 = t + DURS[i] * acc / sum; acc += wt[j]; w.t1 = t + DURS[i] * acc / sum; });
    t += DURS[i] + GAP;
  });
  TL = { E, starts, total: t - GAP + TAIL }; buildEvents(); return { starts, total: TL.total };
};
window.setEnv = function (arr) { ENV = arr && arr.length ? arr : null; };
function mouthAt(T) {
  if (ENV) { const i = Math.round(T * FPS), g = (k) => ENV[Math.min(ENV.length - 1, Math.max(0, k))] || 0; return cl(((g(i - 1) + 2 * g(i) + g(i + 1)) / 4 - 0.1) / 0.8); }
  for (let i = 0; i < BEATS.length; i++) if (TL && T >= TL.starts[i] && T <= TL.starts[i] + DURS[i]) return 0.2 + 0.6 * Math.abs(Math.sin(T * 13)) * Math.abs(Math.sin(T * 5.3));
  return 0;
}

// ---------- motion events + CTA moment ----------
const BTN = { like: { t: 'LIKE', c: '#2D7BFF', w: 270 }, comment: { t: 'COMMENT', c: '#22C55E', w: 380 }, share: { t: 'SHARE', c: '#FF8A1F', w: 300 }, save: { t: 'SAVE', c: '#A855F7', w: 270 }, follow: { t: 'FOLLOW', c: '#FF1F3D', w: 330 } };
function buildEvents() {
  EVENTS = []; CTA = null; const r = RND, total = TL.total, busy = [];
  BEATS.forEach((b, i) => {
    if (!b.cta) return; const t0 = TL.starts[i], d = DURS[i], fire = t0 + Math.max(1.0, d * 0.6), K = BTN[b.cta]; const cr = LAYOUT.cr;
    CTA = { kind: b.cta, t0: t0 + 0.05, fire, hit: fire + 0.22, x: cr[0] + cr[2] / 2, y: cr[1] + cr[3] * 0.42, frags: Array.from({ length: 30 }, (_, j) => ({ a: r() * TAU, v: 160 + r() * 420, s: 8 + r() * 16, rot: (r() - 0.5) * 14, col: j % 3 === 0 ? '#FFFFFF' : j % 3 === 1 ? K.c : '#FFD84D' })) };
    busy.push([CTA.t0 - 0.4, CTA.hit + 1.3]);
  });
  const free = (a, b) => b <= total - 0.3 && !busy.some(([x, y]) => a < y && b > x);
  const add = (type, a, d, extra) => { if (!free(a, a + d)) return false; busy.push([a - 0.25, a + d + 0.25]); EVENTS.push(Object.assign({ type, t0: a, d }, extra)); return true; };
  if (LAYOUT.mode === 'circle') return;
  if (r() < 0.45) add('flyin', 0, 1.0, { dir: r() < 0.5 ? -1 : 1, from: r() < 0.3 ? 'top' : 'side' });
  const starts = []; for (let i = 1; i < BEATS.length; i++) starts.push(TL.starts[i] + 0.05, TL.starts[i] + DURS[i] * 0.45);
  for (let i = starts.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [starts[i], starts[j]] = [starts[j], starts[i]]; }
  const nAppr = r() < 0.25 ? 0 : r() < 0.7 ? 1 : 2, nSwoop = r() < 0.4 ? 1 : 0; let na = 0, ns = 0;
  for (const a of starts) { if (na < nAppr && add('approach', a, 1.5 + r() * 0.5, { amp: 0.55 + 0.4 * r() })) { na++; continue; } if (ns < nSwoop && add('swoop', a, 1.6 + r() * 0.4, { dir: r() < 0.5 ? -1 : 1 })) ns++; }
}
function motionAt(T) {
  const o = { k: 0, fx: 0, fy: 0, rot: 0, boost: 0 };
  for (const e of EVENTS) {
    const p = (T - e.t0) / e.d; if (p < 0 || p > 1) continue;
    if (e.type === 'approach') o.k = Math.max(o.k, e.amp * easeInOut(Math.min(cl(p / 0.28), cl((1 - p) / 0.3))));
    else if (e.type === 'swoop') { const s = Math.sin(PI * p); o.fx += e.dir * 260 * s; o.fy += -60 * s; o.rot += e.dir * 0.3 * Math.sin(TAU * p); o.boost = Math.max(o.boost, s); }
    else if (e.type === 'flyin') { const q = 1 - easeOut(p); if (e.from === 'top') o.fy += -520 * q; else o.fx += e.dir * 720 * q; o.rot += e.dir * 0.4 * q; o.boost = Math.max(o.boost, Math.min(1, q + 0.25)); }
  }
  return o;
}
function ctaState(T) { if (!CTA) return null; const c = CTA; return { c, firing: T >= c.fire && T < c.hit, charge: cl((T - (c.fire - 0.6)) / 0.6), fireAmt: cl((T - (c.fire - 0.5)) / 0.4) * (1 - cl((T - (c.hit + 0.1)) / 0.25)) }; }

// ---------- platform-styled phone screens (design space 360 x 742, colors only, no logos) ----------
const DW = 360, DH = 742;
function art(c, x, y, w, h, seed, imIdx) {
  const im = IMGS.length ? IMGS[(((imIdx == null ? seed : imIdx) % IMGS.length) + IMGS.length) % IMGS.length] : null;
  c.save(); c.beginPath(); c.rect(x, y, w, h); c.clip();
  if (im) coverDraw(c, im, x, y, w, h, 1, 0, 0);
  else {
    const r = seeded(seed * 7919 + 13), a = ACC[Math.floor(r() * 4)], b = ACC[Math.floor(r() * 4)], g = c.createLinearGradient(x, y, x + w, y + h);
    g.addColorStop(0, mixHex(a, '#0b0720', 0.35)); g.addColorStop(1, mixHex(b, '#0b0720', 0.15)); c.fillStyle = g; c.fillRect(x, y, w, h);
    for (let i = 0; i < 4; i++) blob(c, x + r() * w, y + r() * h, w * (0.25 + r() * 0.3), ACC[Math.floor(r() * 4)], 0.35);
    const px = x + w * (0.3 + r() * 0.4); c.fillStyle = 'rgba(255,255,255,0.16)'; c.beginPath(); c.arc(px, y + h * 0.4, w * 0.11, 0, TAU); c.fill(); c.beginPath(); c.ellipse(px, y + h * 0.82, w * 0.2, h * 0.28, 0, 0, TAU); c.fill();
  }
  c.restore();
}
function statusBar(c, dark) { const col = dark ? '#fff' : '#111'; tx(c, '9:41', 22, 26, 15, col, 700); c.strokeStyle = col; c.lineWidth = 1.5; rr(c, 316, 14, 26, 13, 4); c.stroke(); c.fillStyle = col; rr(c, 318, 16, 18, 9, 2); c.fill(); [0, 1, 2, 3].forEach((i) => c.fillRect(284 + i * 6, 25 - i * 3 - 3, 4, 3 + i * 3)); }
function typedText(s, lt, speed) { const n = Math.max(0, Math.floor((lt - 0.3) * (speed || 22))); const t = s.slice(0, n); return t + (n < s.length || Math.floor(lt * 2) % 2 === 0 ? '|' : ''); }
function darkGrad(c, y0, y1, a) { const g = c.createLinearGradient(0, y0, 0, y1); g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, `rgba(0,0,0,${a})`); c.fillStyle = g; c.fillRect(0, y0, DW, y1 - y0); }
function sideActions(c, A, x, y0, fill, counts, th) {
  avatar(c, x, y0 - 78, 20, '#6a6a80'); c.fillStyle = th.id === 'facebook' ? '#1877F2' : '#FE2C55'; c.beginPath(); c.arc(x, y0 - 54, 9, 0, TAU); c.fill(); icoPlus(c, x, y0 - 54, 4, '#fff', 2.2);
  icoHeart(c, x, y0, 15, '#fff', true); tx(c, counts[0], x, y0 + 32, 11, '#fff', 700, 'center'); icoComment(c, x, y0 + 70, 14, '#fff', true); tx(c, counts[1], x, y0 + 102, 11, '#fff', 700, 'center');
  icoSave(c, x, y0 + 140, 13, '#fff', true); tx(c, counts[2], x, y0 + 172, 11, '#fff', 700, 'center'); icoShare(c, x, y0 + 210, 14, '#fff', true); tx(c, counts[3], x, y0 + 242, 11, '#fff', 700, 'center');
  A.follow = [x, y0 - 54]; A.profile = [x, y0 - 78]; A.like = [x, y0]; A.comment = [x, y0 + 70]; A.save = [x, y0 + 140]; A.share = [x, y0 + 210];
}
function scrIgFeed(c, S, lt, A) {
  c.fillStyle = '#000'; c.fillRect(0, 0, DW, DH); statusBar(c, true); tx(c, 'Instagram', 16, 72, 27, '#fff', 800); icoHeart(c, 298, 62, 10, '#fff'); icoShare(c, 334, 62, 10, '#fff');
  for (let i = 0; i < 5; i++) { const x = 40 + i * 70; avatar(c, x, 128, 26, ['#3a3a46', '#4a3a58', '#3a4858', '#584a3a', '#3a5846'][i], TH.grad); tx(c, i ? ['alex', 'mia', 'sam', 'jo'][i - 1] : 'Your story', x, 176, 11, '#bbb', 600, 'center'); }
  avatar(c, 30, 206, 14, '#5a5a70', TH.grad); tx(c, 'yourbrand', 54, 211, 13, '#fff', 700); icoDots(c, 336, 206, 8, '#fff'); art(c, 0, 226, DW, 350, 3, 0);
  icoHeart(c, 26, 602, 12, '#fff'); icoComment(c, 70, 602, 12, '#fff'); icoShare(c, 114, 602, 12, '#fff'); icoSave(c, 334, 602, 12, '#fff');
  tx(c, 'Liked by mia and others', 16, 640, 12, '#fff', 700); tx(c, 'yourbrand  Your caption goes here...', 16, 660, 12, '#ddd', 500);
  c.fillStyle = '#222'; c.fillRect(0, 690, DW, 1); icoHome(c, 36, 714, 11, '#fff', true); icoSearch(c, 108, 714, 11, '#fff'); rr(c, 168, 702, 24, 24, 6); strokeP(c, '#fff', 2); icoPlus(c, 180, 714, 6, '#fff', 2); rr(c, 240, 702, 24, 24, 6); strokeP(c, '#fff', 2); icoPlay(c, 252, 714, 6, '#fff'); avatar(c, 324, 714, 12, '#7a7a90');
  A.like = [26, 602]; A.comment = [70, 602]; A.share = [114, 602]; A.save = [334, 602]; A.post = [180, 400]; A.profile = [30, 206]; A.create = [180, 714]; A.follow = [30, 206];
}
function scrTtFeed(c, S, lt, A) {
  art(c, 0, 0, DW, DH, 5, 1); darkGrad(c, 440, DH, 0.78); statusBar(c, true);
  tx(c, 'Following', 118, 66, 14, 'rgba(255,255,255,0.6)', 700, 'center'); tx(c, 'For You', 214, 66, 17, '#fff', 800, 'center'); c.fillStyle = '#fff'; c.fillRect(196, 73, 36, 3); icoSearch(c, 334, 60, 10, '#fff');
  sideActions(c, A, 322, 462, true, ['128K', '2,041', '8,906', '4,120'], TH);
  tx(c, '@yourhandle', 14, 628, 15, '#fff', 800); const f = fitWrap(c, 'Your caption goes here #fyp #learn', 250, 40, 13, 12, 1.25, 600); drawLines(c, f, 14, 652, '#fff'); icoNote(c, 22, 704, 7, '#fff'); tx(c, 'original sound - yourhandle', 38, 708, 12, '#fff', 600);
  c.fillStyle = '#000'; c.fillRect(0, 692, DW, 50); ['Home', 'Friends', '', 'Inbox', 'Me'].forEach((l, i) => { if (l) tx(c, l, 36 + i * 72, 728, 11, i === 0 ? '#fff' : 'rgba(255,255,255,0.55)', 700, 'center'); });
  c.fillStyle = '#25F4EE'; rr(c, 156, 703, 40, 28, 8); c.fill(); c.fillStyle = '#FE2C55'; rr(c, 164, 703, 40, 28, 8); c.fill(); c.fillStyle = '#fff'; rr(c, 160, 703, 40, 28, 8); c.fill(); icoPlus(c, 180, 717, 7, '#000', 2.4);
  A.create = [180, 717]; A.caption = [120, 652]; A.post = [180, 300];
}
function scrFbFeed(c, S, lt, A) {
  c.fillStyle = '#F0F2F5'; c.fillRect(0, 0, DW, DH); c.fillStyle = '#fff'; c.fillRect(0, 0, DW, 128); statusBar(c, false); tx(c, 'facebook', 16, 72, 30, '#1877F2', 800);
  [300, 336].forEach((x) => { c.fillStyle = '#E4E6EB'; c.beginPath(); c.arc(x, 62, 16, 0, TAU); c.fill(); }); icoSearch(c, 300, 62, 8, '#050505'); icoComment(c, 336, 61, 8, '#050505', true);
  icoHome(c, 36, 108, 10, '#1877F2', true); c.fillStyle = '#1877F2'; c.fillRect(14, 124, 44, 3); [108, 180, 252, 324].forEach((x, i) => { c.fillStyle = '#65676B'; c.beginPath(); c.arc(x, 108, 9, 0, TAU); c.fill(); });
  c.fillStyle = '#fff'; c.fillRect(0, 134, DW, 64); avatar(c, 32, 166, 18, '#9aa0aa'); pill(c, 62, 148, 220, 36, '#F0F2F5', null); tx(c, "What's on your mind?", 76, 171, 14, '#65676B', 500); tx(c, '\u{1F5BC}', 318, 173, 22, '#000', 400, 'center');
  c.font = `22px ${EMOJI}`;
  c.fillStyle = '#fff'; c.fillRect(0, 206, DW, 500); avatar(c, 30, 238, 17, '#9aa0aa'); tx(c, 'Your Page', 56, 234, 14, '#050505', 700); tx(c, '2h \u00B7 Public', 56, 252, 11, '#65676B', 500);
  const f = fitWrap(c, 'Your post text goes here. Short and clear wins.', 320, 44, 14, 12, 1.3, 500); drawLines(c, f, 16, 282, '#050505'); art(c, 0, 316, DW, 260, 7, 2);
  c.fillStyle = '#1877F2'; c.beginPath(); c.arc(24, 598, 9, 0, TAU); c.fill(); tx(c, '1.2K', 40, 603, 12, '#65676B', 600); tx(c, '84 comments \u00B7 36 shares', 344, 603, 12, '#65676B', 500, 'right');
  c.fillStyle = '#CED0D4'; c.fillRect(14, 614, 332, 1);
  [['Like', 70], ['Comment', 180], ['Share', 290]].forEach(([l, x], i) => { if (i === 0) icoHeart(c, x - 30, 642, 8, '#65676B'); else if (i === 1) icoComment(c, x - 40, 641, 8, '#65676B'); else icoShare(c, x - 30, 641, 8, '#65676B'); tx(c, l, x - (i === 1 ? 24 : 14), 647, 13, '#65676B', 700); });
  A.like = [70, 642]; A.comment = [180, 642]; A.share = [290, 642]; A.create = [180, 166]; A.post = [180, 440]; A.profile = [30, 238];
}
function scrReel(c, S, lt, A, th) {
  art(c, 0, 0, DW, DH, 11, 3); darkGrad(c, 430, DH, 0.8); statusBar(c, true); tx(c, 'Reels', 16, 66, 24, '#fff', 800); icoPlus(c, 334, 60, 9, '#fff', 2.5);
 
  sideActions(c, A, 326, 440, true, ['24.1K', '312', '2,408', '1,019'], th);
  avatar(c, 28, 628, 15, '#6a6a80', th.grad); tx(c, 'yourbrand', 52, 633, 14, '#fff', 800); pill(c, 134, 614, 70, 28, th.id === 'facebook' ? '#1877F2' : 'rgba(255,255,255,0.0)', 'Follow', '#fff', 12, 700);
  if (th.id !== 'facebook') { rr(c, 134, 614, 70, 28, 14); strokeP(c, '#fff', 1.6); }
  const f = fitWrap(c, 'Your caption goes here. Keep it short.', 250, 40, 13, 12, 1.25, 600); drawLines(c, f, 16, 664, '#fff'); icoNote(c, 22, 706, 7, '#fff'); tx(c, 'Original audio', 38, 710, 12, '#fff', 600);
  A.follow = [169, 628]; A.profile = [28, 628]; A.caption = [120, 664]; A.create = [334, 60];
}
function scrProfile(c, S, lt, A, th) {
  const id = th.id, dark = id !== 'facebook', bg = dark ? '#000' : '#fff', fg = dark ? '#fff' : '#050505', sub = dark ? '#a8a8a8' : '#65676B';
  c.fillStyle = bg; c.fillRect(0, 0, DW, DH); statusBar(c, dark);
  if (id === 'facebook') {
    art(c, 0, 40, DW, 150, 4, 1); avatar(c, 70, 190, 52, '#9aa0aa'); c.strokeStyle = '#fff'; c.lineWidth = 5; c.beginPath(); c.arc(70, 190, 54, 0, TAU); c.stroke();
    tx(c, 'Your Page', 16, 272, 24, fg, 800); tx(c, '1.2K followers \u00B7 340 following', 16, 296, 13, sub, 500); pill(c, 16, 312, 236, 36, '#1877F2', 'Follow', '#fff', 14, 700); pill(c, 262, 312, 82, 36, '#E4E6EB', 'Message', '#050505', 12, 700);
    ['Posts', 'About', 'Reels', 'Photos'].forEach((l, i) => tx(c, l, 16 + i * 84, 384, 14, i === 0 ? '#1877F2' : sub, 700)); c.fillStyle = '#1877F2'; c.fillRect(16, 392, 44, 3);
    for (let i = 0; i < 3; i++) art(c, 2 + i * 119, 404, 117, 150, 20 + i, i); A.follow = [134, 330]; A.followers = [90, 296]; A.bio = [100, 296]; A.grid = [180, 480]; A.profile = [70, 190];
    return;
  }
  tx(c, id === 'tiktok' ? '@yourhandle' : 'yourhandle', id === 'tiktok' ? 180 : 16, 66, 18, fg, 800, id === 'tiktok' ? 'center' : 'left');
  if (id === 'tiktok') {
    avatar(c, 180, 128, 42, '#6a6a80'); tx(c, '@yourhandle', 180, 200, 16, fg, 800, 'center');
    [['42', 'Following'], ['1,204', 'Followers'], ['9.8K', 'Likes']].forEach(([n, l], i) => { tx(c, n, 70 + i * 110, 236, 18, fg, 800, 'center'); tx(c, l, 70 + i * 110, 254, 12, sub, 600, 'center'); });
    pill(c, 84, 272, 140, 38, '#FE2C55', 'Follow', '#fff', 15, 700); pill(c, 232, 272, 44, 38, '#2a2a2f', null); icoDots(c, 254, 291, 7, '#fff');
    tx(c, 'Short bio goes here.', 180, 340, 13, sub, 500, 'center'); c.fillStyle = '#fff'; c.fillRect(150, 372, 60, 2); [0, 1, 2].forEach((i) => icoPlay(c, 90 + i * 90, 362, 6, i === 0 ? '#fff' : '#666'));
    for (let r = 0; r < 2; r++) for (let i = 0; i < 3; i++) art(c, 1 + i * 120, 384 + r * 160, 118, 158, 30 + r * 3 + i, r * 3 + i);
    A.follow = [154, 291]; A.followers = [180, 236]; A.bio = [180, 340]; A.grid = [180, 540]; A.profile = [180, 128]; return;
  }
  avatar(c, 56, 138, 38, '#6a6a80', TH.grad); [['128', 'Posts'], ['1,204', 'Followers'], ['389', 'Following']].forEach(([n, l], i) => { tx(c, n, 160 + i * 66, 134, 17, fg, 800, 'center'); tx(c, l, 160 + i * 66, 152, 12, sub, 500, 'center'); });
  tx(c, 'Your Name', 16, 204, 14, fg, 800); tx(c, 'What you do in one line.', 16, 224, 13, '#ddd', 500); tx(c, 'Helping beginners grow. Link below.', 16, 242, 13, '#ddd', 500);
  pill(c, 16, 262, 164, 34, '#0095F6', 'Follow', '#fff', 14, 700); pill(c, 188, 262, 156, 34, '#262626', 'Message', '#fff', 14, 700);
  [0, 1, 2, 3].forEach((i) => { avatar(c, 40 + i * 78, 344, 26, ['#3a3a46', '#4a3a58', '#3a4858', '#584a3a'][i], TH.grad); }); c.fillStyle = '#fff'; c.fillRect(0, 392, 120, 2); c.fillStyle = '#262626'; c.fillRect(0, 393, DW, 1);
  for (let r = 0; r < 2; r++) for (let i = 0; i < 3; i++) art(c, 1 + i * 120, 400 + r * 120, 118, 118, 40 + r * 3 + i, r * 3 + i);
  A.follow = [98, 279]; A.followers = [226, 134]; A.bio = [100, 224]; A.grid = [180, 520]; A.profile = [56, 138];
}
function scrComposer(c, S, lt, A, th) {
  const id = th.id;
  if (id === 'facebook') {
    c.fillStyle = '#fff'; c.fillRect(0, 0, DW, DH); statusBar(c, false); tx(c, '\u2190', 18, 70, 24, '#050505', 700); tx(c, 'Create post', 54, 70, 18, '#050505', 800); pill(c, 276, 50, 68, 32, '#1877F2', 'POST', '#fff', 13, 800);
    avatar(c, 32, 120, 20, '#9aa0aa'); tx(c, 'Your Page', 60, 116, 15, '#050505', 700); pill(c, 60, 124, 74, 22, '#E4E6EB', 'Public', '#050505', 11, 700);
    const f = fitWrap(c, S.typed ? typedText(S.typed, lt, 20) : "What's on your mind?", 320, 220, 26, 16, 1.3, 600); drawLines(c, f, 20, 200, S.typed ? '#050505' : '#8a8d91');
    [['Photo/video', '#45BD62'], ['Tag people', '#1877F2'], ['Feeling/activity', '#F7B928'], ['Check in', '#F5533D']].forEach(([l, col], i) => { c.fillStyle = col; c.beginPath(); c.arc(32, 476 + i * 52, 12, 0, TAU); c.fill(); tx(c, l, 58, 481 + i * 52, 15, '#050505', 600); });
    A.caption = [180, 200]; A.post = [310, 66]; A.create = [180, 476]; return;
  }
  const tiktok = id === 'tiktok';
  if (S.typed || S.tap === 'caption' || S.tap === 'hashtag') {
    c.fillStyle = tiktok ? '#000' : '#000'; c.fillRect(0, 0, DW, DH); statusBar(c, true); tx(c, '\u2190', 18, 70, 24, '#fff', 700); tx(c, tiktok ? 'Post' : 'New reel', 180, 70, 17, '#fff', 800, 'center');
    art(c, 20, 100, 96, 140, 9, 4); rr(c, 128, 100, 212, 140, 10); c.fillStyle = '#16161a'; c.fill();
    const f = fitWrap(c, S.typed ? typedText(S.typed, lt, 20) : 'Describe your video...', 190, 90, 15, 12, 1.3, 600); drawLines(c, f, 138, 126, S.typed ? '#fff' : '#777');
    ['#fyp', '#tips', '#learn'].forEach((h, i) => pill(c, 138 + i * 66, 202, 60, 24, '#2a2a30', h, '#fff', 11, 700));
    [['Add audio'], ['Tag people'], ['Share to other apps']].forEach(([l], i) => { c.fillStyle = '#222'; c.fillRect(0, 264 + i * 56, DW, 1); tx(c, l, 20, 298 + i * 56, 15, '#fff', 600); tx(c, '\u203A', 336, 298 + i * 56, 22, '#888', 400, 'center'); });
    pill(c, 20, 640, 320, 46, tiktok ? '#FE2C55' : '#0095F6', tiktok ? 'Post' : 'Share', '#fff', 16, 800);
    A.caption = [230, 150]; A.hashtag = [170, 214]; A.audio = [100, 298]; A.share = [180, 663]; A.post = [180, 663]; A.create = [180, 663]; return;
  }
  art(c, 0, 0, DW, DH, 13, 5); darkGrad(c, 0, 140, 0.5); darkGrad(c, 520, DH, 0.7); statusBar(c, true); tx(c, '\u2715', 22, 70, 22, '#fff', 700); pill(c, 110, 50, 140, 32, 'rgba(0,0,0,0.45)', 'Add audio', '#fff', 13, 700);
  [['Aa'], ['Fx'], ['\u23F1'], ['\u21C5']].forEach(([l], i) => { c.fillStyle = 'rgba(0,0,0,0.35)'; c.beginPath(); c.arc(326, 140 + i * 62, 20, 0, TAU); c.fill(); tx(c, l, 326, 146 + i * 62, 15, '#fff', 800, 'center'); });
  const rec = tiktok ? '#FE2C55' : '#fff'; c.strokeStyle = rec; c.lineWidth = 6; c.beginPath(); c.arc(180, 630, 36, 0, TAU); c.stroke(); c.fillStyle = tiktok ? '#FE2C55' : 'rgba(255,255,255,0.9)'; c.beginPath(); c.arc(180, 630, 28, 0, TAU); c.fill();
  (tiktok ? ['Camera', 'Templates'] : ['POST', 'STORY', 'REEL', 'LIVE']).forEach((l, i, a) => { const on = tiktok ? i === 0 : i === 2; tx(c, l, 180 + (i - (a.length - 1) / 2) * 76, 700, 12, on ? '#fff' : 'rgba(255,255,255,0.55)', 800, 'center'); });
  A.record = [180, 630]; A.audio = [180, 66]; A.tools = [326, 200]; A.create = [180, 630];
}
function scrInsights(c, S, lt, A, th) {
  const dark = th.id !== 'facebook', bg = dark ? '#000' : '#fff', fg = dark ? '#fff' : '#050505', sub = dark ? '#a8a8a8' : '#65676B', card = dark ? '#16161a' : '#F0F2F5';
  c.fillStyle = bg; c.fillRect(0, 0, DW, DH); statusBar(c, dark); tx(c, 'Insights', 18, 74, 24, fg, 800); pill(c, 236, 52, 108, 30, card, 'Last 7 days', fg, 12, 700);
  pill(c, 18, 96, 112, 22, hexA('#FF3DCB', 0.9), 'EXAMPLE DATA', '#fff', 10, 800);
  tx(c, 'Views', 18, 152, 14, sub, 600); tx(c, '12,480', 18, 196, 44, fg, 800); tx(c, '+18% vs last week', 18, 222, 13, '#35c46a', 700);
  const r = seeded(77), n = 7; for (let i = 0; i < n; i++) { const h = 40 + r() * 90 + i * 6, p = easeOut(cl((lt - 0.1 - i * 0.07) / 0.45)), x = 24 + i * 46; c.fillStyle = i === n - 1 ? th.acc : (dark ? '#3a3a44' : '#cfd3da'); rr(c, x, 340 - h * p, 30, h * p, 6); c.fill(); tx(c, 'MTWTFSS'[i], x + 15, 362, 11, sub, 600, 'center'); }
  const labs = (S.metrics && S.metrics.length ? S.metrics : ['Reach', 'Saves', 'Shares', 'Follows']).slice(0, 4), vals = ['9,320', '412', '268', '+86'], d = ['+12%', '+31%', '+24%', '+9%'];
  labs.forEach((l, i) => { const y = 400 + i * 74; rr(c, 18, y, 324, 62, 14); c.fillStyle = card; c.fill(); tx(c, l, 34, y + 38, 16, fg, 700); tx(c, vals[i], 232, y + 38, 18, fg, 800, 'right'); tx(c, d[i], 326, y + 38, 13, '#35c46a', 800, 'right'); A[l.toLowerCase()] = [180, y + 31]; });
  A.views = [100, 196]; A.chart = [180, 280]; A.reach = A.reach || [180, 431]; A.saves = A.saves || [180, 505]; A.shares = A.shares || [180, 579]; A.follows = A.follows || [180, 653];
}
function scrComments(c, S, lt, A, th) {
  const dark = th.id !== 'facebook', sheet = dark ? '#121212' : '#fff', fg = dark ? '#fff' : '#050505', sub = dark ? '#a8a8a8' : '#65676B';
  art(c, 0, 0, DW, DH, 15, 6); c.fillStyle = 'rgba(0,0,0,0.5)'; c.fillRect(0, 0, DW, DH); statusBar(c, true);
  rr(c, 0, 150, DW, DH - 150, 22); c.fillStyle = sheet; c.fill(); c.fillStyle = dark ? '#444' : '#ccc'; rr(c, 150, 160, 60, 5, 3); c.fill(); tx(c, 'Comments', 180, 196, 16, fg, 800, 'center');
  const list = S.comments && S.comments.length ? S.comments : ['How do I get more views?', 'This is so helpful!', 'Can you do part two?', 'Saving this for later'];
  list.slice(0, 4).forEach((t, i) => { const y = 226 + i * 100, p = easeOut(cl((lt - 0.15 - i * 0.18) / 0.35)); c.save(); c.globalAlpha = p; c.translate(0, (1 - p) * 20); avatar(c, 34, y + 20, 16, ['#6a5a80', '#5a7a80', '#80705a', '#5a8070'][i]);
    tx(c, ['newbie_amy', 'sam.creates', 'jo_daily', 'mia.codes'][i], 62, y + 16, 12, sub, 700); const f = fitWrap(c, t, 236, 40, 14, 12, 1.25, 500); drawLines(c, f, 62, y + 36, fg); icoHeart(c, 330, y + 24, 8, sub); A.like = A.like || [330, y + 24]; A.comment = A.comment || [200, y + 30]; c.restore(); });
  c.fillStyle = dark ? '#1c1c1c' : '#F0F2F5'; rr(c, 14, 676, 332, 44, 22); c.fill(); avatar(c, 40, 698, 14, '#6a6a80'); tx(c, S.typed ? typedText(S.typed, lt, 20) : 'Add a comment...', 64, 703, 14, S.typed ? fg : sub, 500); A.input = [180, 698]; A.reply = [200, 250];
}
function scrSearch(c, S, lt, A, th) {
  const dark = th.id !== 'facebook', bg = dark ? '#000' : '#fff', fg = dark ? '#fff' : '#050505', sub = dark ? '#a8a8a8' : '#65676B';
  c.fillStyle = bg; c.fillRect(0, 0, DW, DH); statusBar(c, dark); rr(c, 14, 52, 270, 40, 20); c.fillStyle = dark ? '#262626' : '#F0F2F5'; c.fill(); icoSearch(c, 36, 72, 9, sub);
  tx(c, S.typed ? typedText(S.typed, lt, 18) : 'Search', 54, 78, 15, S.typed ? fg : sub, 500); tx(c, 'Cancel', 318, 78, 14, fg, 600, 'center');
  ['Top', 'Accounts', 'Audio', 'Tags'].forEach((l, i) => tx(c, l, 50 + i * 88, 126, 13, i === 0 ? fg : sub, 700, 'center')); c.fillStyle = fg; c.fillRect(24, 134, 52, 2);
  const chips = S.chips && S.chips.length ? S.chips : ['#fyp', '#tips', '#howto', '#beginner']; chips.slice(0, 5).forEach((h, i) => { const y = 160 + i * 36, p = easeOut(cl((lt - 0.2 - i * 0.1) / 0.3)); c.save(); c.globalAlpha = p; icoSearch(c, 30, y + 14, 7, sub); tx(c, h.startsWith('#') ? h : '#' + h, 52, y + 20, 15, fg, 600); c.restore(); A.chip = A.chip || [100, y + 14]; });
  for (let r = 0; r < 2; r++) for (let i = 0; i < 3; i++) art(c, 1 + i * 120, 400 + r * 160, 118, 158, 50 + r * 3 + i, r * 3 + i); A.bar = [150, 72]; A.result = [180, 480];
}
const SCREENS = {
  feed: (c, S, lt, A, th) => (th.id === 'tiktok' ? scrTtFeed(c, S, lt, A) : th.id === 'facebook' ? scrFbFeed(c, S, lt, A) : scrIgFeed(c, S, lt, A)),
  reel: (c, S, lt, A, th) => (th.id === 'tiktok' ? scrTtFeed(c, S, lt, A) : scrReel(c, S, lt, A, th)),
  profile: scrProfile, composer: scrComposer, insights: scrInsights, comments: scrComments, search: scrSearch,
};
function tapFx(c, pt, lt) {
  const p = cl((lt - 0.35) / 0.3), pulse = (lt * 1.6) % 1, x = pt[0], y = pt[1]; if (p <= 0) return;
  c.save(); c.globalAlpha = p; c.strokeStyle = 'rgba(255,255,255,0.9)'; c.lineWidth = 3; c.beginPath(); c.arc(x, y, 16 + 16 * pulse + (1 - p) * 30, 0, TAU); c.stroke();
  c.fillStyle = 'rgba(255,255,255,0.55)'; c.beginPath(); c.arc(x, y, 13, 0, TAU); c.fill(); c.fillStyle = hexA(ACC[0], 0.95); c.beginPath(); c.arc(x, y, 6, 0, TAU); c.fill(); c.restore();
}
// draws the whole phone into rect {x,y,w,h}; returns a function that maps a named anchor to canvas coords
function drawPhoneUI(c, rect, platId, S, lt) {
  const th = THEMES[platId] || THEMES.instagram, k = (rect.w - 24) / DW, sx = rect.x + 12, sy = rect.y + (rect.h - DH * k) / 2, A = {};
  c.save(); c.shadowColor = 'rgba(0,0,0,0.55)'; c.shadowBlur = 36; c.shadowOffsetY = 14; c.fillStyle = '#0b0b10'; rr(c, rect.x, rect.y, rect.w, rect.h, 52); c.fill(); c.restore();
  c.strokeStyle = '#2b2b35'; c.lineWidth = 4; rr(c, rect.x, rect.y, rect.w, rect.h, 52); c.stroke();
  c.save(); rr(c, sx, sy, DW * k, DH * k, 40); c.clip(); c.translate(sx, sy); c.scale(k, k);
  (SCREENS[S.screen] || SCREENS.feed)(c, S, lt, A, th);
  const pt = A[S.tap]; if (pt) tapFx(c, pt, lt);
  c.fillStyle = '#000'; rr(c, DW / 2 - 40, 8, 80, 22, 11); c.fill(); c.restore();
  return (name) => (A[name] ? { x: sx + A[name][0] * k, y: sy + A[name][1] * k } : null);
}

// ---------- cards + shared scene helpers ----------
const lightCard = () => STYLE.card === 'light' || STYLE.card === 'sticker';
function card(c, x, y, w, h, r) {
  const K = CARDS[STYLE.card]; c.save();
  if (K.shadow) { c.shadowColor = 'rgba(0,0,0,0.45)'; c.shadowBlur = 30; c.shadowOffsetY = 10; }
  if (STYLE.card === 'sticker') { c.fillStyle = '#111'; rr(c, x + 8, y + 9, w, h, r); c.fill(); c.shadowColor = 'transparent'; }
  c.fillStyle = K.fill; rr(c, x, y, w, h, r); c.fill(); c.shadowColor = 'transparent';
  c.lineWidth = K.lw; c.strokeStyle = K.stroke === 'acc' ? hexA(ACC[0], 0.9) : K.stroke === 'hi' ? HI : K.stroke; rr(c, x, y, w, h, r); c.stroke(); c.restore();
  return { fg: K.fg, sub: K.sub, line: K.line, acc: ACC[0], acc2: ACC[1], light: lightCard() };
}
const GOOD = '#22C55E', BAD = '#EF4444';
function srcLine(c, S, cx, y, ink) { tx(c, S.example ? 'Example only, not real data' : 'Source: ' + S.source, cx, y, 16, ink.sub, 600, 'center'); }
function platColor(name, fb) { const n = String(name).toLowerCase(); if (n.includes('insta')) return '#E1306C'; if (n.includes('tik')) return '#FE2C55'; if (n.includes('face') || n.includes('meta')) return '#1877F2'; return fb; }
function revealP(lt, t0, d) { return easeOut(cl((lt - t0) / (d || 0.35))); }

function sceneText(c, S, lt, dur, R) {
  c.save(); c.textAlign = 'center'; const w = R.w * 0.92, f = fitWrap(c, S.big.toUpperCase(), w, R.h * 0.5, 120, 44, 1.08, 900), th = f.lines.length * f.size * f.lh, y0 = R.y + R.h / 2 - th / 2 + f.size * 0.85 - (S.small ? 30 : 0);
  f.lines.forEach((l, i) => { const q = easeOut(cl((lt - 0.05 - i * 0.1) / 0.3)); if (q <= 0) return; c.globalAlpha = q; const y = y0 + i * f.size * f.lh + (1 - q) * 40; c.font = `900 ${f.size}px ${FONT}`; const lw = c.measureText(l).width;
    if (i === f.lines.length - 1) { c.fillStyle = hexA(HI, 0.95); rr(c, R.x + R.w / 2 - lw / 2 - 16, y - f.size * 0.86, lw + 32, f.size * 1.08, 14); c.fill(); c.fillStyle = '#0E0B24'; } else c.fillStyle = '#FFFFFF';
    c.lineJoin = 'round'; if (i !== f.lines.length - 1) { c.lineWidth = f.size * 0.16; c.strokeStyle = 'rgba(0,0,0,0.55)'; c.strokeText(l, R.x + R.w / 2, y); c.fillStyle = '#FFFFFF'; } c.fillText(l, R.x + R.w / 2, y); });
  if (S.small) { const q = easeOut(cl((lt - 0.5) / 0.3)); c.globalAlpha = q; const g = fitWrap(c, S.small, w, 120, 36, 22, 1.2, 700); c.lineWidth = 8; c.strokeStyle = 'rgba(0,0,0,0.5)'; c.font = `700 ${g.size}px ${FONT}`; g.lines.forEach((l, i) => { c.strokeText(l, R.x + R.w / 2, y0 + th + 28 + i * g.size * g.lh); }); drawLines(c, g, R.x + R.w / 2, y0 + th + 28, '#fff', 'center'); }
  c.restore();
}
function sceneStat(c, S, lt, dur, R) {
  const w = R.w * 0.94, h = Math.min(R.h * 0.82, 540), x = R.x + (R.w - w) / 2, y = R.y + (R.h - h) / 2, ink = card(c, x, y, w, h, 40);
  chip(c, S.example ? 'EXAMPLE' : 'DATA', x + w / 2, y + 54, hexA(ink.acc, 0.16), ink.acc, 20);
  const s = fit1(c, S.big, w - 70, 190, 56), by = y + h * 0.5 + s * 0.28; c.font = `900 ${s}px ${FONT}`; c.fillStyle = ink.acc; c.textAlign = 'center'; c.textBaseline = 'alphabetic'; c.fillText(countUp(S.big, lt), x + w / 2, by);
  if (S.label) { const f = fitWrap(c, S.label, w - 90, 130, 42, 24, 1.15, 800); drawLines(c, f, x + w / 2, by + 62, ink.fg, 'center'); }
  srcLine(c, S, x + w / 2, y + h - 26, ink);
}
function sceneChart(c, S, lt, dur, R) {
  const w = R.w * 0.96, h = Math.min(R.h, 640), x = R.x + (R.w - w) / 2, y = R.y + (R.h - h) / 2, ink = card(c, x, y, w, h, 36), V = S.values, L = S.labels, n = V.length, max = Math.max(...V, 1);
  const f = fitWrap(c, S.title || 'Chart', w - 60, 80, 34, 22, 1.1, 900); drawLines(c, f, x + 30, y + 52, ink.fg);
  const ax = x + 34, ay = y + 100, aw = w - 68, ah = h - 160, base = lightCard() ? '#c9cde0' : '#4a4f78', un = S.unit || '';
  const lab = (t, cx, cy, s, col, wt) => tx(c, t, cx, cy, s, col, wt || 700, 'center');
  if (S.kind === 'bar') {
    const gw = aw / n, bw = Math.min(96, gw * 0.62);
    V.forEach((v, i) => { const p = easeOut(cl((lt - 0.2 - i * 0.12) / 0.55)), bh = (ah - 60) * (v / max) * p, bx = ax + gw * i + (gw - bw) / 2, by = ay + ah - 34 - bh; c.fillStyle = v === max ? ink.acc : base; rr(c, bx, by, bw, Math.max(4, bh), 12); c.fill(); lab(v + un, bx + bw / 2, by - 12, 22, ink.fg, 800); const s = fit1(c, L[i], gw - 6, 17, 11, 700); lab(L[i], bx + bw / 2, ay + ah - 6, s, ink.sub, 700); });
  } else if (S.kind === 'hbar') {
    const rh = Math.min(86, (ah - 10) / n);
    V.forEach((v, i) => { const p = easeOut(cl((lt - 0.2 - i * 0.12) / 0.55)), yy = ay + i * rh, bx = ax + 150, bwMax = aw - 150 - 90; const s = fit1(c, L[i], 140, 19, 11, 700); tx(c, L[i], ax, yy + rh * 0.58, s, ink.fg, 700); c.fillStyle = base; rr(c, bx, yy + rh * 0.2, bwMax, rh * 0.5, 10); c.fill(); c.fillStyle = v === max ? ink.acc : mixHex(ink.acc, base, 0.45); rr(c, bx, yy + rh * 0.2, Math.max(10, bwMax * (v / max) * p), rh * 0.5, 10); c.fill(); tx(c, v + un, bx + bwMax + 12, yy + rh * 0.58, 20, ink.fg, 800); });
  } else if (S.kind === 'line') {
    const mn = Math.min(...V, 0), rg = Math.max(1, max - mn), pts = V.map((v, i) => [ax + 20 + (aw - 40) * i / (n - 1), ay + ah - 60 - (ah - 110) * ((v - mn) / rg)]), p = cl((lt - 0.2) / 1.1);
    c.strokeStyle = ink.line; c.lineWidth = 2; for (let i = 0; i < 4; i++) { c.beginPath(); c.moveTo(ax, ay + 10 + i * (ah - 70) / 3); c.lineTo(ax + aw, ay + 10 + i * (ah - 70) / 3); c.stroke(); }
    const seg = p * (n - 1); c.beginPath(); pts.forEach((pt, i) => { if (i === 0) c.moveTo(pt[0], pt[1]); else if (i <= seg) c.lineTo(pt[0], pt[1]); else if (i - 1 < seg) { const k = seg - (i - 1); c.lineTo(lerp(pts[i - 1][0], pt[0], k), lerp(pts[i - 1][1], pt[1], k)); } }); strokeP(c, ink.acc, 8);
    pts.forEach((pt, i) => { if (i <= seg + 0.05) { c.fillStyle = '#fff'; c.beginPath(); c.arc(pt[0], pt[1], 11, 0, TAU); c.fill(); c.fillStyle = ink.acc; c.beginPath(); c.arc(pt[0], pt[1], 6, 0, TAU); c.fill(); lab(V[i] + un, pt[0], pt[1] - 22, 19, ink.fg, 800); } const s = fit1(c, L[i], aw / n, 17, 11, 700); lab(L[i], pt[0], ay + ah - 14, s, ink.sub, 700); });
  } else if (S.kind === 'donut') {
    const tot = V.reduce((a, b) => a + Math.max(0, b), 0) || 1, cx = x + w * 0.32, cy = y + 110 + (h - 150) / 2, r = Math.min(w * 0.24, (h - 170) / 2); let a0 = -PI / 2; const cols = [ACC[0], ACC[1], ACC[2], ACC[3], '#8BB8FF', '#9aa0b8'];
    V.forEach((v, i) => { const sw = (Math.max(0, v) / tot) * TAU * easeOut(cl((lt - 0.2) / 0.9)); c.beginPath(); c.arc(cx, cy, r, a0, a0 + sw); strokeP(c, cols[i % 6], r * 0.42); a0 += (Math.max(0, v) / tot) * TAU; });
    tx(c, Math.round(V[0] / tot * 100) + '%', cx, cy + 14, 44, ink.fg, 900, 'center'); L.forEach((l, i) => { const yy = cy - (n * 40) / 2 + i * 40 + 22; c.fillStyle = cols[i % 6]; rr(c, x + w * 0.58, yy - 14, 20, 20, 6); c.fill(); const s = fit1(c, l + ' ' + V[i] + un, w * 0.36, 22, 12, 700); tx(c, l + ' ' + V[i] + un, x + w * 0.58 + 30, yy + 2, s, ink.fg, 700); });
  } else {
    const rh = Math.min(96, (ah - 10) / n);
    V.forEach((v, i) => { const p = easeOut(cl((lt - 0.2 - i * 0.14) / 0.45)), fw = Math.max(0.28, v / max) * aw * p, yy = ay + i * rh; c.fillStyle = mixHex(ACC[0], ACC[1], i / Math.max(1, n - 1)); rr(c, ax + (aw - fw) / 2, yy, fw, rh - 12, 16); c.fill(); if (p > 0.6) { const s = fit1(c, L[i] + '  ' + v + un, fw - 24, 22, 12, 800); tx(c, L[i] + '  ' + v + un, ax + aw / 2, yy + (rh - 12) / 2 + s * 0.35, s, '#fff', 800, 'center'); } });
  }
  srcLine(c, S, x + w / 2, y + h - 22, ink);
}
function sceneCompare(c, S, lt, dur, R) {
  const n = S.rows.length, w = R.w * 0.96, rowH = Math.min(158, (R.h - 190) / n), h = 150 + n * rowH, x = R.x + (R.w - w) / 2, y = R.y + (R.h - h) / 2, ink = card(c, x, y, w, h, 36), cw = w * 0.43;
  const ca = platColor(S.a, ACC[0]), cb = platColor(S.b, ACC[1]); [[S.a, x + w * 0.26, ca], [S.b, x + w * 0.74, cb]].forEach(([nm, cx, col], i) => { const p = easeBack(cl((lt - 0.05 - i * 0.1) / 0.35)); c.save(); c.translate(cx, y + 58); c.scale(p, p); const s = fit1(c, nm, cw - 20, 28, 14, 900); c.font = `900 ${s}px ${FONT}`; const tw = c.measureText(nm).width + 40; pill(c, -tw / 2, -26, tw, 52, col, nm, '#fff', s, 900); c.restore(); });
  c.fillStyle = ink.fg; c.beginPath(); c.arc(x + w / 2, y + 58, 22, 0, TAU); c.fill(); tx(c, 'VS', x + w / 2, y + 66, 19, lightCard() ? '#fff' : '#14122b', 900, 'center');
  S.rows.forEach((r, i) => { const p = revealP(lt, 0.45 + i * 0.4), yy = y + 112 + i * rowH; if (p <= 0) return; c.save(); c.globalAlpha = p; c.translate(0, (1 - p) * 24); if (r.label) tx(c, r.label.toUpperCase(), x + w / 2, yy + 20, 15, ink.sub, 800, 'center');
    [['a', x + w * 0.26], ['b', x + w * 0.74]].forEach(([k, cx]) => { const win = r.win === k, cy0 = yy + 30, ch = rowH - 44; rr(c, cx - cw / 2, cy0, cw, ch, 18); c.fillStyle = win ? hexA(GOOD, 0.16) : (lightCard() ? 'rgba(0,0,0,0.05)' : 'rgba(255,255,255,0.07)'); c.fill(); if (win) { rr(c, cx - cw / 2, cy0, cw, ch, 18); strokeP(c, GOOD, 4); icoCheck(c, cx + cw / 2 - 22, cy0 + 22, 9, GOOD, 4); }
      const f = fitWrap(c, r[k], cw - 36, ch - 16, 26, 14, 1.15, 800); drawLines(c, f, cx, cy0 + ch / 2 - ((f.lines.length - 1) * f.size * f.lh) / 2 + f.size * 0.34, ink.fg, 'center'); }); c.restore(); });
}
function sceneSteps(c, S, lt, dur, R, B, check) {
  const n = S.items.length, w = R.w * 0.94, rowH = Math.min(check ? 100 : 124, (R.h - 120) / n), h = 100 + n * rowH + 16, x = R.x + (R.w - w) / 2, y = R.y + (R.h - h) / 2, ink = card(c, x, y, w, h, 36);
  if (S.title) { const f = fitWrap(c, S.title, w - 60, 56, 30, 20, 1.1, 900); drawLines(c, f, x + 30, y + 54, ink.fg); }
  const gapT = Math.min(1.5, (dur * 0.72) / n); let active = -1;
  S.items.forEach((it, i) => { const t0 = 0.3 + i * gapT, p = revealP(lt, t0, 0.4); if (p <= 0) return; active = i; const yy = y + 96 + i * rowH, cx = x + 54, cy = yy + rowH / 2 - 6;
    c.save(); c.globalAlpha = p; c.translate((1 - p) * 40, 0);
    if (i < n - 1) { c.strokeStyle = ink.line; c.lineWidth = 4; c.beginPath(); c.moveTo(cx, cy + 30); c.lineTo(cx, cy + rowH - 30); c.stroke(); }
    if (check) { const tick = easeOut(cl((lt - t0 - 0.25) / 0.3)); rr(c, cx - 24, cy - 24, 48, 48, 12); c.fillStyle = hexA(ink.acc, 0.14); c.fill(); rr(c, cx - 24, cy - 24, 48, 48, 12); strokeP(c, ink.acc, 4); if (tick > 0) { c.save(); c.globalAlpha = tick; icoCheck(c, cx, cy, 15 * (0.6 + 0.4 * tick), GOOD, 6); c.restore(); } }
    else { const act = i === active && lt < 0.3 + (i + 1) * gapT + 0.4; c.fillStyle = ink.acc; c.beginPath(); c.arc(cx, cy, 28, 0, TAU); c.fill(); if (act) { c.strokeStyle = hexA(ink.acc, 0.5); c.lineWidth = 4; c.beginPath(); c.arc(cx, cy, 28 + 6 + 4 * Math.sin(lt * 8), 0, TAU); c.stroke(); } tx(c, String(i + 1), cx, cy + 11, 30, '#fff', 900, 'center'); }
    const f = fitWrap(c, it, w - 150, rowH - 14, 34, 18, 1.15, 800); drawLines(c, f, x + 100, cy - ((f.lines.length - 1) * f.size * f.lh) / 2 + f.size * 0.34, ink.fg); c.restore(); });
}
function sceneDoDont(c, S, lt, dur, R) {
  const w = R.w * 0.94, gap = 22, ph = Math.min(330, (R.h - gap) / 2), x = R.x + (R.w - w) / 2, y0 = R.y + (R.h - (ph * 2 + gap)) / 2;
  [['dont', y0, BAD, "DON'T", 0.1], ['do', y0 + ph + gap, GOOD, 'DO', Math.max(0.9, dur * 0.45)]].forEach(([k, y, col, lab, t0]) => { const p = revealP(lt, t0, 0.4); if (p <= 0) return; c.save(); c.globalAlpha = p; c.translate(0, (1 - p) * 40); const ink = card(c, x, y, w, ph, 32);
    pill(c, x + 24, y + 22, 150, 46, col, null); k === 'do' ? icoCheck(c, x + 52, y + 45, 9, '#fff', 5) : icoCross(c, x + 52, y + 45, 9, '#fff', 5); tx(c, lab, x + 74, y + 54, 22, '#fff', 900);
    const items = S[k], rh = (ph - 96) / items.length; items.forEach((it, i) => { const f = fitWrap(c, it, w - 100, rh - 6, 30, 16, 1.12, 800); c.fillStyle = col; c.beginPath(); c.arc(x + 40, y + 96 + i * rh + rh / 2, 7, 0, TAU); c.fill(); drawLines(c, f, x + 62, y + 96 + i * rh + rh / 2 - ((f.lines.length - 1) * f.size * f.lh) / 2 + f.size * 0.34, ink.fg); }); c.restore(); });
}
function sceneMyth(c, S, lt, dur, R) {
  const w = R.w * 0.94, ph = Math.min(300, (R.h - 24) / 2), x = R.x + (R.w - w) / 2, y0 = R.y + (R.h - (ph * 2 + 24)) / 2, strike = easeOut(cl((lt - 0.9) / 0.4)), t2 = Math.max(1.1, dur * 0.42);
  let ink = card(c, x, y0, w, ph, 32); chip(c, 'MYTH', x + 80, y0 + 44, BAD, '#fff', 22); icoCross(c, x + w - 48, y0 + 44, 12, BAD, 6);
  let f = fitWrap(c, '"' + S.myth + '"', w - 70, ph - 110, 38, 20, 1.15, 800); const th = f.lines.length * f.size * f.lh, ty = y0 + 84 + (ph - 100 - th) / 2 + f.size * 0.85; c.globalAlpha = 1 - 0.4 * strike; drawLines(c, f, x + 36, ty, ink.fg); c.globalAlpha = 1;
  if (strike > 0) { c.font = `800 ${f.size}px ${FONT}`; f.lines.forEach((l, i) => { const lw = c.measureText(l).width * strike; c.strokeStyle = BAD; c.lineWidth = 6; c.beginPath(); c.moveTo(x + 36, ty + i * f.size * f.lh - f.size * 0.3); c.lineTo(x + 36 + lw, ty + i * f.size * f.lh - f.size * 0.3); c.stroke(); }); }
  const p = revealP(lt, t2, 0.45); if (p > 0) { c.save(); c.globalAlpha = p; c.translate(0, (1 - p) * 40); const y1 = y0 + ph + 24; ink = card(c, x, y1, w, ph, 32); chip(c, 'FACT', x + 80, y1 + 44, GOOD, '#fff', 22); icoCheck(c, x + w - 48, y1 + 44, 12, GOOD, 6);
    f = fitWrap(c, S.fact, w - 70, ph - 110, 38, 20, 1.15, 800); const th2 = f.lines.length * f.size * f.lh; drawLines(c, f, x + 36, y1 + 84 + (ph - 100 - th2) / 2 + f.size * 0.85, ink.fg); c.restore(); }
}
function sceneTerm(c, S, lt, dur, R) {
  const w = R.w * 0.94, h = Math.min(R.h * 0.86, 600), x = R.x + (R.w - w) / 2, y = R.y + (R.h - h) / 2, ink = card(c, x, y, w, h, 38);
  chip(c, 'WORD', x + 70, y + 48, hexA(ink.acc, 0.16), ink.acc, 19); const s = fit1(c, S.word.toUpperCase(), w - 70, 96, 38), q = easeBack(cl((lt - 0.1) / 0.4)); c.save(); c.translate(x + 36, y + 150); c.scale(q, q); tx(c, S.word.toUpperCase(), 0, 0, s, ink.acc, 900); c.restore();
  c.fillStyle = hexA(HI, 0.9); c.fillRect(x + 36, y + 168, 110 * easeOut(cl((lt - 0.3) / 0.5)), 8);
  const f = fitWrap(c, S.meaning, w - 70, 150, 34, 20, 1.2, 700), p = revealP(lt, 0.55); c.globalAlpha = p; drawLines(c, f, x + 36, y + 232, ink.fg); c.globalAlpha = 1;
  if (S.example) { const p2 = revealP(lt, Math.max(1.2, dur * 0.45)); c.save(); c.globalAlpha = p2; const ey = y + 232 + f.lines.length * f.size * f.lh + 30, eh = y + h - 30 - ey; rr(c, x + 30, ey, w - 60, Math.max(90, eh), 22); c.fillStyle = hexA(ink.acc, 0.1); c.fill(); tx(c, 'EXAMPLE', x + 52, ey + 36, 16, ink.acc, 900); const g = fitWrap(c, '"' + S.example + '"', w - 110, Math.max(60, eh - 56), 30, 16, 1.2, 700); drawLines(c, g, x + 52, ey + 72, ink.fg); c.restore(); }
}
function scenePost(c, S, lt, dur, R) {
  const th = THEMES[S.platform] || TH, w = R.w * 0.94, h = Math.min(R.h, 700), x = R.x + (R.w - w) / 2, y = R.y + (R.h - h) / 2, ink = card(c, x, y, w, h, 34);
  avatar(c, x + 46, y + 48, 24, '#8a8fa8', th.grad); tx(c, 'yourbrand', x + 86, y + 56, 22, ink.fg, 800); if (S.verdict) { const col = S.verdict === 'good' ? GOOD : BAD, p = easeBack(cl((lt - 0.4) / 0.35)); c.save(); c.translate(x + w - 30, y + 48); c.scale(p, p); const lab = (S.title || (S.verdict === 'good' ? 'GOOD' : 'WEAK')).toUpperCase(); c.font = `900 20px ${FONT}`; const tw = c.measureText(lab).width + 44; pill(c, -tw, -20, tw, 40, col, lab, '#fff', 20, 900); c.restore(); } else if (S.title) chip(c, S.title.toUpperCase(), x + w - 120, y + 48, hexA(ink.acc, 0.16), ink.acc, 18);
  const ih = Math.min(240, h * 0.34); c.save(); rr(c, x + 24, y + 92, w - 48, ih, 22); c.clip(); art(c, x + 24, y + 92, w - 48, ih, 21, 0); c.restore();
  const f = fitWrap(c, S.text, w - 64, h - ih - 230, 34, 18, 1.22, 700), shown = Math.floor(Math.max(0, lt - 0.3) * 34), full = S.text; let rem = shown;
  c.font = `700 ${f.size}px ${FONT}`; c.fillStyle = ink.fg; c.textAlign = 'left'; f.lines.forEach((l, i) => { const part = l.slice(0, Math.max(0, rem)); rem -= l.length + 1; c.fillText(part, x + 32, y + 92 + ih + 46 + i * f.size * f.lh); });
  const ty = y + 92 + ih + 46 + f.lines.length * f.size * f.lh + 10; S.tags.forEach((t, i) => { const p = revealP(lt, 1.0 + i * 0.2, 0.3); if (p <= 0) return; c.save(); c.globalAlpha = p; const tt = t.startsWith('#') ? t : '#' + t; c.font = `800 20px ${FONT}`; const tw = c.measureText(tt).width + 26; let tx0 = x + 32; for (let k = 0; k < i; k++) { const t2 = S.tags[k].startsWith('#') ? S.tags[k] : '#' + S.tags[k]; tx0 += c.measureText(t2).width + 36; } if (tx0 + tw < x + w - 24) pill(c, tx0, ty, tw, 38, hexA(ink.acc, 0.14), tt, ink.acc, 20, 800); c.restore(); });
  icoHeart(c, x + 44, y + h - 40, 14, ink.sub); icoComment(c, x + 94, y + h - 40, 14, ink.sub); icoShare(c, x + 144, y + h - 40, 14, ink.sub); icoSave(c, x + w - 44, y + h - 40, 14, ink.sub);
}
function scenePlan(c, S, lt, dur, R) {
  const n = S.days.length, cols = 2, rows = Math.ceil(n / cols), w = R.w * 0.96, cw = (w - 30 * 2 - 18) / cols, rh = Math.min(120, (R.h - 140) / rows), h = 110 + rows * rh + 16, x = R.x + (R.w - w) / 2, y = R.y + (R.h - h) / 2, ink = card(c, x, y, w, h, 36);
  const f = fitWrap(c, S.title || 'Your plan', w - 60, 56, 32, 20, 1.1, 900); drawLines(c, f, x + 30, y + 56, ink.fg);
  S.days.forEach((d, i) => { const p = revealP(lt, 0.3 + i * Math.min(0.5, (dur * 0.6) / n), 0.35); if (p <= 0) return; const cx = x + 30 + (i % cols) * (cw + 18), cy = y + 96 + Math.floor(i / cols) * rh; c.save(); c.globalAlpha = p; c.translate(0, (1 - p) * 26); rr(c, cx, cy, cw, rh - 12, 18); c.fillStyle = lightCard() ? 'rgba(0,0,0,0.05)' : 'rgba(255,255,255,0.08)'; c.fill();
    pill(c, cx + 12, cy + 12, 76, 32, ACC[i % 4], d.d || 'Day ' + (i + 1), '#fff', 16, 900); const g = fitWrap(c, d.t, cw - 28, rh - 70, 24, 13, 1.12, 800); drawLines(c, g, cx + 16, cy + 66, ink.fg); c.restore(); });
}
function sceneHookVis(c, S, lt, dur, R, bi) {
  const text = S.text.toUpperCase(), vis = S.vis, cx = R.x + R.w / 2, cy = R.y + R.h / 2, th = TH;
  if (vis === 'typewriter') {
    const w = R.w * 0.94, h = Math.min(R.h * 0.6, 460), x = R.x + (R.w - w) / 2, y = cy - h / 2; c.fillStyle = '#0d0f1a'; rr(c, x, y, w, h, 28); c.fill(); rr(c, x, y, w, h, 28); strokeP(c, ACC[0], 4); ['#FF5F57', '#FEBC2E', '#28C840'].forEach((k, i) => { c.fillStyle = k; c.beginPath(); c.arc(x + 34 + i * 30, y + 36, 9, 0, TAU); c.fill(); });
    const shown = text.slice(0, Math.floor(Math.max(0, lt - 0.15) * 24)), f = fitWrap(c, shown + (Math.floor(lt * 3) % 2 ? '_' : ' '), w - 70, h - 110, 64, 30, 1.18, 700); c.font = `700 ${f.size}px "Courier New", monospace`; c.fillStyle = HI; c.textAlign = 'left'; f.lines.forEach((l, i) => c.fillText(l, x + 34, y + 110 + i * f.size * f.lh)); return;
  }
  if (vis === 'glitch') {
    const f = fitWrap(c, text, R.w * 0.9, R.h * 0.6, 118, 44, 1.06, 900), j = lt < 0.8 ? (1 - lt / 0.8) : 0, r = RND; const th2 = f.lines.length * f.size * f.lh, y0 = cy - th2 / 2 + f.size * 0.85;
    [['#25F4EE', -1], ['#FE2C55', 1], ['#FFFFFF', 0]].forEach(([col, k]) => { c.save(); c.globalAlpha = k ? 0.85 : 1; c.translate(k * (6 + j * 26 * (Math.sin(lt * 60) + 0.3)), k * 3); drawLines(c, f, cx, y0, col, 'center'); c.restore(); });
    for (let i = 0; i < 4 * j * 4; i++) { const yy = R.y + ((Math.sin(i * 91.7 + Math.floor(lt * 18)) * 0.5 + 0.5) * R.h); c.fillStyle = hexA(ACC[i % 4], 0.5); c.fillRect(R.x, yy, R.w, 4 + (i % 3) * 3); } return;
  }
  if (vis === 'bubble') {
    const w = R.w * 0.86, f = fitWrap(c, S.text, w - 70, 260, 50, 26, 1.2, 800), h = f.lines.length * f.size * f.lh + 60, x = R.x + 30, y = cy - h / 2 - 20, p = easeBack(cl((lt - 0.7) / 0.35));
    avatar(c, x + 24, y + h - 20, 24, '#8a8fa8'); if (lt < 0.8) { rr(c, x + 66, y + h - 70, 120, 56, 28); c.fillStyle = '#2d2f3d'; c.fill(); [0, 1, 2].forEach((i) => { c.fillStyle = 'rgba(255,255,255,' + (0.4 + 0.6 * ((Math.sin(lt * 10 - i * 1.2) + 1) / 2)) + ')'; c.beginPath(); c.arc(x + 100 + i * 28, y + h - 42, 9, 0, TAU); c.fill(); }); }
    else { c.save(); c.translate(x + 66, y + h); c.scale(p, p); c.translate(-(x + 66), -(y + h)); rr(c, x + 66, y, w - 20, h, 34); c.fillStyle = lightCard() || LIGHTBG ? '#fff' : '#2d2f3d'; c.fill(); drawLines(c, f, x + 100, y + 34 + f.size * 0.85, lightCard() || LIGHTBG ? '#14122b' : '#fff'); c.restore(); tx(c, 'Seen just now', x + 70, y + h + 36, 17, 'rgba(255,255,255,0.6)', 600); } return;
  }
  if (vis === 'notif') {
    const w = R.w * 0.94, f = fitWrap(c, S.text, w - 150, 170, 40, 22, 1.2, 800), h = 100 + f.lines.length * f.size * f.lh, x = R.x + (R.w - w) / 2, q = easeBack(cl(lt / 0.45)), y = R.y + 40 + R.h * 0.12;
    [1, 2].forEach((k) => { c.save(); c.globalAlpha = 0.35 / k; rr(c, x + 14 * k, y + 90 + k * 26 + (1 - q) * -60, w - 28 * k, 70, 24); c.fillStyle = '#e8e8f0'; c.fill(); c.restore(); });
    c.save(); c.translate(0, (1 - q) * -260); c.shadowColor = 'rgba(0,0,0,0.5)'; c.shadowBlur = 30; c.shadowOffsetY = 12; rr(c, x, y, w, h + 30, 34); c.fillStyle = 'rgba(245,245,250,0.96)'; c.fill(); c.shadowColor = 'transparent';
    rr(c, x + 24, y + 28, 74, 74, 20); c.fillStyle = ACC[0]; c.fill(); icoHeart(c, x + 61, y + 62, 18, '#fff', true); c.fillStyle = '#FF3B30'; c.beginPath(); c.arc(x + 98, y + 28, 15, 0, TAU); c.fill(); tx(c, '1', x + 98, y + 35, 20, '#fff', 900, 'center');
    tx(c, th.name, x + 120, y + 48, 24, '#111', 800); tx(c, 'now', x + w - 30, y + 48, 18, '#777', 600, 'right'); drawLines(c, f, x + 120, y + 84 + f.size * 0.3, '#222'); c.restore(); return;
  }
  if (vis === 'comment') {
    const w = R.w * 0.94, f = fitWrap(c, S.text, w - 150, 220, 46, 24, 1.22, 700), h = 130 + f.lines.length * f.size * f.lh + 40, x = R.x + (R.w - w) / 2, y = cy - h / 2, q = easeBack(cl(lt / 0.4));
    c.save(); c.translate(cx, cy); c.scale(q, q); c.translate(-cx, -cy); const ink = card(c, x, y, w, h, 34); avatar(c, x + 54, y + 62, 30, '#8a8fa8', th.grad); tx(c, 'newbie_creator', x + 104, y + 56, 22, ink.sub, 800); drawLines(c, f, x + 104, y + 96 + f.size * 0.4, ink.fg);
    const hb = 1 + 0.15 * Math.sin(lt * 7); icoHeart(c, x + w - 54, y + 62, 17 * hb, ACC[0], true); tx(c, 'Reply', x + 104, y + h - 28, 20, ink.sub, 700); c.restore();
    c.save(); c.globalAlpha = revealP(lt, 0.7); tx(c, '?', R.x + R.w - 70, y - 20 + Math.sin(lt * 4) * 6, 120, hexA(HI, 0.9), 900, 'center'); c.restore(); return;
  }
  if (vis === 'swipe') {
    const words = text.split(/\s+/), sz = Math.min(104, Math.floor((R.w * 0.9) / Math.max(5, Math.max(...words.map((w) => w.length)) * 0.62))), gap = sz * 1.14, y0 = cy - (words.length * gap) / 2 + sz * 0.9;
    words.forEach((w, i) => { const q = easeOut(cl((lt - 0.05 - i * 0.13) / 0.32)); if (q <= 0) return; const dir = i % 2 ? 1 : -1, y = y0 + i * gap; c.font = `900 ${sz}px ${FONT}`; const tw = c.measureText(w).width, xx = cx + dir * (1 - q) * 520; c.save(); c.globalAlpha = q; c.fillStyle = i % 2 ? hexA(HI, 0.96) : ACC[0]; rr(c, xx - tw / 2 - 18, y - sz * 0.84, tw + 36, sz * 1.04, 14); c.fill(); tx(c, w, xx, y, sz, i % 2 ? '#0E0B24' : '#fff', 900, 'center'); c.restore(); }); return;
  }
  if (vis === 'stamp') {
    const q = easeOut(cl(lt / 0.28)), s = 2.4 - 1.4 * q, w = R.w * 0.86, f = fitWrap(c, text, w - 80, 300, 100, 40, 1.06, 900), h = f.lines.length * f.size * f.lh + 80, col = ACC[0];
    c.save(); c.translate(cx, cy); c.rotate(-0.12); c.scale(s, s); c.globalAlpha = cl(q * 1.6); c.strokeStyle = col; c.lineWidth = 12; rr(c, -w / 2, -h / 2, w, h, 20); c.stroke(); c.lineWidth = 4; rr(c, -w / 2 + 18, -h / 2 + 18, w - 36, h - 36, 12); c.stroke(); drawLines(c, f, 0, -((f.lines.length - 1) * f.size * f.lh) / 2 + f.size * 0.34, col, 'center'); c.restore();
    if (lt > 0.25 && lt < 0.7) { const p = (lt - 0.25) / 0.45; c.strokeStyle = hexA(col, 0.5 * (1 - p)); c.lineWidth = 6; c.beginPath(); c.arc(cx, cy, 120 + p * 380, 0, TAU); c.stroke(); } return;
  }
  if (vis === 'counter' && S.num) {
    const s = fit1(c, S.num, R.w * 0.9, 230, 80); c.font = `900 ${s}px ${FONT}`; c.textAlign = 'center'; c.fillStyle = ACC[0]; c.lineWidth = s * 0.08; c.strokeStyle = 'rgba(0,0,0,0.5)'; const by = cy + s * 0.1, t = countUp(S.num, lt); c.strokeText(t, cx, by); c.fillText(t, cx, by);
    const f = fitWrap(c, text.replace(S.num.toUpperCase(), '').trim() || text, R.w * 0.86, 160, 56, 28, 1.12, 900); c.save(); c.globalAlpha = revealP(lt, 0.7); drawLines(c, f, cx, by + 76, '#fff', 'center'); c.restore(); return;
  }
  // slam (default)
  const f = fitWrap(c, text, R.w * 0.92, R.h * 0.62, 112, 46, 1.14, 900), th2 = f.lines.length * f.size * f.lh, y0 = cy - th2 / 2 + f.size * 0.85;
  f.lines.forEach((l, i) => { const q = easeBack(cl((lt - 0.05 - i * 0.14) / 0.3)); if (q <= 0) return; c.font = `900 ${f.size}px ${FONT}`; const tw = c.measureText(l).width, y = y0 + i * f.size * f.lh, sh = lt > 0.3 && lt < 0.5 ? Math.sin(lt * 90) * 4 : 0; c.save(); c.translate(cx + sh, y - f.size * 0.3); c.scale(0.6 + 0.4 * q, 0.6 + 0.4 * q); c.rotate((i % 2 ? 1 : -1) * 0.03 * (1 - q)); c.translate(-cx, -(y - f.size * 0.3)); c.globalAlpha = cl(q * 1.4);
    c.fillStyle = i % 2 ? hexA(HI, 0.97) : ACC[0]; rr(c, cx - tw / 2 - 18, y - f.size * 0.86, tw + 36, f.size * 1.08, 16); c.fill(); tx(c, l, cx, y, f.size, i % 2 ? '#0E0B24' : '#FFFFFF', 900, 'center'); c.restore(); });
}
function scenePhone(c, S, lt, dur, R, B, bi) {
  const plat = ['instagram', 'tiktok', 'facebook'].includes(S.platform) ? S.platform : (['instagram', 'tiktok', 'facebook'].includes(STORY.platform) ? STORY.platform : 'instagram');
  const ph = Math.min(R.h, 830), pw = ph * 0.495, note = !!S.note, side = note ? B.side : 0, px = side === 0 ? R.x + (R.w - pw) / 2 : (side < 0 ? R.x + 8 : R.x + R.w - pw - 8), py = R.y + (R.h - ph) / 2;
  const rot = STYLE.tilt ? (side || B.dir) * 0.05 : 0, pcx = px + pw / 2, pcy = py + ph / 2;
  c.save(); c.translate(pcx, pcy); c.rotate(rot); c.translate(-pcx, -pcy); const A = drawPhoneUI(c, { x: px, y: py, w: pw, h: ph }, plat, S, lt); c.restore();
  if (note) { const nx = side < 0 ? px + pw + 22 : R.x + 6, nw = R.w - pw - 40, f = fitWrap(c, S.note, nw - 40, 300, 34, 18, 1.18, 800), nh = f.lines.length * f.size * f.lh + 44, ny = R.y + R.h / 2 - nh / 2 - 40, p = easeBack(cl((lt - 0.45) / 0.4));
    c.save(); c.translate(nx + nw / 2, ny + nh / 2); c.scale(p, p); c.translate(-(nx + nw / 2), -(ny + nh / 2)); c.shadowColor = 'rgba(0,0,0,0.4)'; c.shadowBlur = 24; c.shadowOffsetY = 8; rr(c, nx, ny, nw, nh, 26); c.fillStyle = ACC[0]; c.fill(); c.shadowColor = 'transparent'; drawLines(c, f, nx + 20, ny + 22 + f.size * 0.85, isLightHex(ACC[0]) ? '#111' : '#fff'); c.restore(); }
}
function scenePhoto(c, S, lt, dur, R, B, bi) {
  const im = IMGS.length ? IMGS[bi % IMGS.length] : null, st = STYLE.imgStyle, k = cl(lt / dur), dir = B.dir, draw = (x, y, w, h, z) => { if (im) coverDraw(c, im, x, y, w, h, z || 1.06 + 0.08 * k, dir * (-14 + 28 * k), -6 + 12 * k); else art(c, x, y, w, h, 31 + bi, bi); };
  const cx = R.x + R.w / 2, cy = R.y + R.h / 2, q = easeBack(cl(lt / 0.45));
  if (st === 'polaroid') { const w = R.w * 0.78, h = w * 1.05; c.save(); c.translate(cx, cy); c.rotate(dir * 0.06 * (1 - 0.4 * q)); c.scale(q, q); c.shadowColor = 'rgba(0,0,0,0.5)'; c.shadowBlur = 36; c.shadowOffsetY = 14; c.fillStyle = '#fff'; c.fillRect(-w / 2, -h / 2, w, h); c.shadowColor = 'transparent'; c.save(); c.beginPath(); c.rect(-w / 2 + 22, -h / 2 + 22, w - 44, h - 120); c.clip(); draw(-w / 2 + 22, -h / 2 + 22, w - 44, h - 120); c.restore(); if (S.caption) tx(c, S.caption, 0, h / 2 - 38, 28, '#222', 800, 'center'); c.restore(); }
  else if (st === 'circle') { const r = Math.min(R.w, R.h) * 0.4; c.save(); c.translate(cx, cy); c.scale(q, q); c.beginPath(); c.arc(0, 0, r, 0, TAU); c.save(); c.clip(); draw(-r, -r, r * 2, r * 2); c.restore(); c.lineWidth = 14; c.strokeStyle = ACC[0]; c.beginPath(); c.arc(0, 0, r + 8, 0, TAU); c.stroke(); c.lineWidth = 5; c.strokeStyle = HI; c.beginPath(); c.arc(0, 0, r + 24, -1, 1.4); c.stroke(); if (S.caption) chip(c, S.caption, 0, r + 60, ACC[0], '#fff', 24); c.restore(); }
  else if (st === 'stack') { const w = R.w * 0.72, h = w * 1.15; [2, 1, 0].forEach((i) => { const p = easeBack(cl((lt - i * 0.12) / 0.4)); c.save(); c.translate(cx + dir * i * 22, cy - i * 14); c.rotate(dir * (0.05 * i + 0.02) * p); c.scale(p, p); c.shadowColor = 'rgba(0,0,0,0.45)'; c.shadowBlur = 24; c.fillStyle = '#fff'; rr(c, -w / 2, -h / 2, w, h, 26); c.fill(); c.shadowColor = 'transparent'; c.save(); rr(c, -w / 2 + 12, -h / 2 + 12, w - 24, h - 24, 18); c.clip(); draw(-w / 2 + 12, -h / 2 + 12, w - 24, h - 24); c.restore(); c.restore(); }); if (S.caption) chip(c, S.caption, cx, cy + h / 2 + 44, ACC[0], '#fff', 24); }
  else if (st === 'window') { const w = R.w * 0.94, h = Math.min(R.h * 0.8, w * 0.95), x = R.x + (R.w - w) / 2, y = cy - h / 2; c.save(); c.translate(cx, cy); c.scale(q, q); c.translate(-cx, -cy); c.shadowColor = 'rgba(0,0,0,0.5)'; c.shadowBlur = 30; c.shadowOffsetY = 12; rr(c, x, y, w, h, 26); c.fillStyle = '#f3f4f8'; c.fill(); c.shadowColor = 'transparent'; ['#FF5F57', '#FEBC2E', '#28C840'].forEach((k2, i) => { c.fillStyle = k2; c.beginPath(); c.arc(x + 30 + i * 26, y + 32, 8, 0, TAU); c.fill(); }); pill(c, x + 130, y + 14, w - 170, 36, '#fff', (STORY.source || 'source') + '.com', '#555', 17, 600);
    c.save(); rr(c, x + 14, y + 66, w - 28, h - 80, 16); c.clip(); draw(x + 14, y + 66, w - 28, h - 80); c.restore(); if (S.caption) chip(c, S.caption, cx, y + h - 6, ACC[0], '#fff', 22); c.restore(); }
  else if (st === 'full') { c.save(); const w = R.w, h = R.h * 0.92, x = R.x, y = R.y + (R.h - h) / 2; rr(c, x, y, w, h, 34); c.clip(); draw(x, y, w, h); const g = c.createLinearGradient(0, y + h * 0.55, 0, y + h); g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, 'rgba(0,0,0,0.75)'); c.fillStyle = g; c.fillRect(x, y, w, h); c.restore(); if (S.caption) { const f = fitWrap(c, S.caption, R.w - 80, 110, 40, 22, 1.15, 900); drawLines(c, f, x + 40, y + h - 40 - (f.lines.length - 1) * f.size * f.lh, '#fff'); } }
  else { const w = R.w * 0.86, h = w * 0.9; c.save(); c.translate(cx, cy); c.rotate(dir * 0.045 * (1 - 0.5 * q)); c.scale(q, q); c.fillStyle = HI; rr(c, -w / 2 + dir * 20, -h / 2 + 18, w, h, 30); c.fill(); c.shadowColor = 'rgba(0,0,0,0.5)'; c.shadowBlur = 30; c.shadowOffsetY = 12; c.fillStyle = '#000'; rr(c, -w / 2, -h / 2, w, h, 30); c.fill(); c.shadowColor = 'transparent'; c.save(); rr(c, -w / 2, -h / 2, w, h, 30); c.clip(); draw(-w / 2, -h / 2, w, h); c.restore(); c.lineWidth = 6; c.strokeStyle = '#fff'; rr(c, -w / 2, -h / 2, w, h, 30); c.stroke(); if (S.caption) chip(c, S.caption, 0, h / 2 + 10, ACC[0], '#fff', 24); c.restore(); }
}
function iconFor(kind, c, x, y, s, col) { if (kind === 'like') icoHeart(c, x, y, s, col, true); else if (kind === 'comment') icoComment(c, x, y, s, col, true); else if (kind === 'share') icoShare(c, x, y, s, col, true); else if (kind === 'save') icoSave(c, x, y, s, col, true); else icoPlus(c, x, y, s * 0.9, col, s * 0.4); }
const CTA_SUB = { like: 'Tap if this helped', comment: 'Tell me below', share: 'Send it to a friend', save: 'Keep it for later', follow: 'Get the next one' };
function sceneCta(c, S, lt, dur, R) {
  if (!CTA) return; const K = BTN[S.kind] || BTN.comment, cx = CTA.x, cy = CTA.y, p = easeBack(cl((lt - 0.05) / 0.4)), warn = cl((lt - (CTA.fire - TL.E[BEATS.findIndex((b) => b.cta)] - 0.6)) / 0.6), done = TL && lt + TL.E[BEATS.findIndex((b) => b.cta)] >= CTA.hit;
  c.save(); c.translate(cx + Math.sin(lt * 60) * 5 * warn * (done ? 0 : 1), cy + Math.sin(lt * 5) * 8); c.scale(p, p);
  if (!done) { c.shadowColor = 'rgba(0,0,0,0.5)'; c.shadowBlur = 28; c.shadowOffsetY = 10; const w = K.w * 1.45, h = 130; rr(c, -w / 2, -h / 2, w, h, h / 2); c.fillStyle = K.c; c.fill(); c.shadowColor = 'transparent'; c.lineWidth = 7; c.strokeStyle = '#fff'; rr(c, -w / 2, -h / 2, w, h, h / 2); c.stroke(); iconFor(S.kind, c, -w / 2 + 72, 2, 28, '#fff'); tx(c, K.t, 34, 18, 56, '#fff', 900, 'center'); }
  else { const q2 = easeBack(cl((lt - (CTA.hit - TL.E[BEATS.findIndex((b) => b.cta)])) / 0.35)); c.scale(q2, q2); c.fillStyle = GOOD; c.beginPath(); c.arc(0, -10, 74, 0, TAU); c.fill(); icoCheck(c, 0, -8, 34, '#fff', 14); tx(c, CTA_SUB[S.kind] || '', 0, 120, 34, '#fff', 900, 'center'); }
  c.restore();
}
function drawScene(c, B, lt, dur, R, bi) {
  const S = B.scene;
  switch (S.type) {
    case 'hook': return sceneHookVis(c, S, lt, dur, R, bi);
    case 'text': return sceneText(c, S, lt, dur, R);
    case 'stat': return sceneStat(c, S, lt, dur, R);
    case 'chart': return sceneChart(c, S, lt, dur, R);
    case 'compare': return sceneCompare(c, S, lt, dur, R);
    case 'steps': return sceneSteps(c, S, lt, dur, R, B, false);
    case 'checklist': return sceneSteps(c, S, lt, dur, R, B, true);
    case 'dodont': return sceneDoDont(c, S, lt, dur, R);
    case 'myth': return sceneMyth(c, S, lt, dur, R);
    case 'term': return sceneTerm(c, S, lt, dur, R);
    case 'post': return scenePost(c, S, lt, dur, R);
    case 'plan': return scenePlan(c, S, lt, dur, R);
    case 'phone': return scenePhone(c, S, lt, dur, R, B, bi);
    case 'photo': return scenePhoto(c, S, lt, dur, R, B, bi);
    case 'cta': return sceneCta(c, S, lt, dur, R);
  }
}

// ---------- background, top bar ----------
function drawPattern(c, T, k, a) {
  const col = LIGHTBG ? '0,0,0' : '255,255,255'; c.save(); c.strokeStyle = `rgba(${col},${0.05 * a})`; c.fillStyle = `rgba(${col},${0.07 * a})`; c.lineWidth = 2;
  if (k === 'grid') { const off = (T * 12) % 60; for (let x = 0; x <= CW; x += 60) { c.beginPath(); c.moveTo(x, 0); c.lineTo(x, CH); c.stroke(); } for (let y = -60; y <= CH; y += 60) { c.beginPath(); c.moveTo(0, y + off); c.lineTo(CW, y + off); c.stroke(); } }
  else if (k === 'dots') { const off = (T * 10) % 48; for (let x = 0; x <= CW + 48; x += 48) for (let y = -48; y <= CH; y += 48) { c.beginPath(); c.arc(x - off, y + off, 3, 0, TAU); c.fill(); } }
  else if (k === 'diag') { c.lineWidth = 16; const off = (T * 24) % 80; for (let i = -CH; i < CW + 80; i += 80) { c.beginPath(); c.moveTo(i + off, 0); c.lineTo(i + off + CH * 0.6, CH); c.stroke(); } }
  else if (k === 'rings') { for (let i = 0; i < 9; i++) { c.beginPath(); c.arc(360, 640, ((T * 40) % 100) + i * 100, 0, TAU); c.stroke(); } }
  else if (k === 'scan') { c.fillStyle = `rgba(${col},${0.035 * a})`; for (let y = 0; y < CH; y += 8) c.fillRect(0, y, CW, 2); }
  c.restore();
}
function drawFloaters(c, T) {
  if (STYLE.floaters === 'none') return; c.save(); c.globalAlpha = LIGHTBG ? 0.16 : 0.14;
  FLOAT.forEach((f) => { const y = ((f.y0 - T * f.sp) % (CH + 160) + (CH + 160)) % (CH + 160) - 80, x = f.x + Math.sin(T * 0.8 + f.ph) * 20, col = LIGHTBG ? ACC[0] : '#FFFFFF'; const k = STYLE.floaters === 'hearts' ? 0 : STYLE.floaters === 'plus' ? 4 : f.k;
    if (k === 0) icoHeart(c, x, y, f.s, ACC[0], true); else if (k === 1) icoComment(c, x, y, f.s, col, false); else if (k === 2) icoShare(c, x, y, f.s, col, false); else if (k === 3) icoSave(c, x, y, f.s, col, false); else icoPlus(c, x, y, f.s * 0.7, col, 4); });
  c.restore();
}
function drawBG(c, T, bi) {
  if (BGBLUR && STORY.format !== 'evergreen') { c.drawImage(BGBLUR, 0, 0); c.fillStyle = hexA(BGC[0], 0.35); c.fillRect(0, 0, CW, CH); }
  else { const g = c.createLinearGradient(0, 0, 0, CH); g.addColorStop(0, BGC[0]); g.addColorStop(1, BGC[1]); c.fillStyle = g; c.fillRect(0, 0, CW, CH); }
  const k = easeOut(cl((T - TL.E[bi]) / 0.5)), x1 = 140 + Math.sin(T * 0.5) * 90, y1 = 300 + Math.cos(T * 0.4) * 70, a = LIGHTBG ? 0.2 : 0.26;
  blob(c, x1, y1, 430, ACC[bi % 4], a * k); blob(c, x1, y1, 430, ACC[(bi + 3) % 4], a * (1 - k)); blob(c, 600 + Math.cos(T * 0.45) * 80, 820 + Math.sin(T * 0.35) * 90, 470, ACC[(bi + 1) % 4], a * 0.65); blob(c, 360, 1200, 400, ACC[2], a * 0.5);
  drawPattern(c, T, STYLE.pat, 1); drawFloaters(c, T);
}
function drawTop(c, T) {
  c.save(); c.textBaseline = 'alphabetic'; c.font = `800 26px ${FONT}`; const lw = c.measureText(STORY.label).width + 44;
  c.fillStyle = LABELS[STORY.label]; rr(c, 36, 58, lw, 50, 25); c.fill(); c.fillStyle = '#120E2B'; c.textAlign = 'left'; c.fillText(STORY.label, 58, 92);
  const nm = TH.name; c.font = `800 24px ${FONT}`; const pw = c.measureText(nm).width + 62; c.fillStyle = LIGHTBG ? 'rgba(0,0,0,0.08)' : 'rgba(255,255,255,0.14)'; rr(c, CW - 36 - pw, 58, pw, 50, 25); c.fill(); c.fillStyle = ACC[0]; c.beginPath(); c.arc(CW - 36 - pw + 28, 83, 9, 0, TAU); c.fill();
  c.fillStyle = LIGHTBG ? '#15122b' : '#fff'; c.textAlign = 'left'; c.fillText(nm, CW - 36 - pw + 46, 91);
  c.fillStyle = HI; c.fillRect(0, 0, CW * cl(T / TL.total), 8); c.restore();
}

// ---------- content with per-video transition style ----------
function drawContent(c, T, bi, lt, dur) {
  const B = BEATS[bi], cr = LAYOUT.cr, R = { x: cr[0] + B.jx, y: cr[1], w: cr[2], h: cr[3] }, q = easeOut(cl(lt / 0.4));
  if (bi > 0 && lt < 0.3) { const o = lt / 0.3, P = BEATS[bi - 1]; c.save(); c.globalAlpha = 1 - o; c.translate(-B.dir * o * 110, 0); drawScene(c, P, 99, 99, { x: cr[0] + P.jx, y: cr[1], w: cr[2], h: cr[3] }, bi - 1); c.restore(); }
  c.save(); const cx = R.x + R.w / 2, cy = R.y + R.h / 2, st = STYLE.trans;
  if (st === 'slide') { c.translate((1 - q) * B.dir * CW * 0.7, 0); c.globalAlpha = cl(q * 1.5); }
  else if (st === 'pop') { const s = 0.82 + 0.18 * easeBack(cl(lt / 0.4)); c.translate(cx, cy); c.scale(s, s); c.translate(-cx, -cy); c.globalAlpha = cl(lt / 0.15); }
  else if (st === 'wipe') { c.beginPath(); c.rect(R.x - 30, R.y - 30, (R.w + 60) * q, R.h + 60); c.clip(); }
  else if (st === 'drop') { c.translate(0, -(1 - q) * 420); c.globalAlpha = cl(q * 1.6); }
  else if (st === 'flip') { c.translate(cx, cy); c.scale(Math.max(0.02, q), 1); c.translate(-cx, -cy); c.globalAlpha = cl(q * 1.5); }
  else c.globalAlpha = q;
  c.translate(cx, cy); c.rotate(B.jr * Math.sin(T * 0.8)); const z = 1 + 0.012 * cl(lt / dur); c.scale(z, z); c.translate(-cx, -cy);
  drawScene(c, B, lt, dur, R, bi); c.restore();
}

// ---------- the Sentinel (3D when available, simple 2D fallback otherwise) ----------
const SKIN2D = { fb_blue: ['#1877F2', '#ffffff', '#FFFFFF'], fb_white: ['#F2F6FF', '#1877F2', '#1877F2'], ig_sunset: ['#D62976', '#962FBF', '#FEDA75'], ig_black: ['#0f0b12', '#E1306C', '#FA7E1E'], tt_neon: ['#08090d', '#25F4EE', '#25F4EE'], tt_duo: ['#0b0c10', '#FE2C55', '#FE2C55'], stealth: ['#1a1e29', '#303848', '#35E0FF'], white_black: ['#EEF0F5', '#12141a', '#2D7BFF'], violet: ['#150f26', '#8a5bff', '#B16CFF'] };
function drawAvatar2D(c, x, y, s, m, T, skin, light) {
  const K = SKIN2D[skin] || SKIN2D.stealth, u = s * 1.0; c.save(); c.translate(x, y + Math.sin(T * 2) * 4); c.scale(u, u);
  c.fillStyle = K[0]; rr(c, -70, -30, 140, 190, 34); c.fill(); c.fillStyle = K[1]; rr(c, -70, 100, 140, 26, 8); c.fill(); rr(c, -112, -10, 36, 150, 18); c.fill(); rr(c, 76, -10, 36, 150, 18); c.fill(); rr(c, -52, 160, 40, 90, 14); c.fill(); rr(c, 12, 160, 40, 90, 14); c.fill();
  c.fillStyle = light || K[2]; c.beginPath(); c.arc(0, 30, 13, 0, TAU); c.fill(); c.fillStyle = K[0]; rr(c, -46, -150, 92, 112, 34); c.fill(); c.fillStyle = '#05060a'; rr(c, -40, -112, 80, 34, 14); c.fill(); c.fillStyle = light || K[2]; rr(c, -34, -100, 26, 7, 3); c.fill(); rr(c, 8, -100, 26, 7, 3); c.fill();
  for (let i = 0; i < 7; i++) { const h = 4 + m * 18 * Math.abs(Math.sin(T * 22 + i * 1.7)); rr(c, -30 + i * 9, -62 - h / 2, 5, h, 2); c.fill(); }
  c.restore(); return { eyeL: { x: x - 20 * u, y: y - 105 * u }, eyeR: { x: x + 20 * u, y: y - 105 * u } };
}
function drawBot(c, T, bi) {
  const B = BEATS[bi], lt = T - TL.E[bi], m = mouthAt(T), mo = motionAt(T), S = ctaState(T), pi = bi > 0 ? BEATS[bi - 1].ai : B.ai;
  const a0 = LAYOUT.anch[pi] || LAYOUT.anch[0], a1 = LAYOUT.anch[B.ai] || LAYOUT.anch[0], mv = easeInOut(cl(lt / 0.7)), cr = LAYOUT.cr;
  let x = lerp(a0[0], a1[0], mv) + mo.fx + Math.sin(T * 1.3) * 7, y = lerp(a0[1], a1[1], mv) + mo.fy + Math.sin(T * 1.8) * 8, sc = lerp(a0[2], a1[2], mv) * (1 + 0.05 * Math.sin(T * 0.6)) * (1 + 0.3 * mo.k);
  const circle = LAYOUT.mode === 'circle', ph = (T + 0.4) % 3.1, blink = ph < 0.13 ? Math.sin(ph / 0.13 * PI) : 0, look = cl((cr[0] + cr[2] / 2 - x) / 520, -0.6, 0.6);
  if (circle) { const ci = LAYOUT.circle; c.save(); c.beginPath(); c.arc(ci.x, ci.y, ci.r, 0, TAU); c.clip(); const g = c.createLinearGradient(ci.x, ci.y - ci.r, ci.x, ci.y + ci.r); g.addColorStop(0, mixHex(ACC[0], '#0b0720', 0.55)); g.addColorStop(1, mixHex(ACC[1], '#0b0720', 0.8)); c.fillStyle = g; c.fillRect(ci.x - ci.r, ci.y - ci.r, ci.r * 2, ci.r * 2); blob(c, ci.x + Math.sin(T) * 30, ci.y, ci.r * 1.2, ACC[2], 0.35); x = ci.x; y = ci.y; sc = 1.15; }
  let pts = null;
  if (BOT) {
    BOT.api.update(T, m, blink, { expr: B.mood, pose: B.pose, look, fire: S ? S.fireAmt : 0, camY: BOT.camY, camZ: BOT.camZ - mo.k * (circle ? 0 : 1.3), t: T });
    const size = 640 * sc, X0 = x - size / 2, Y0 = y - size / 2 + (circle ? size * 0.09 : 0); c.save(); c.translate(x, y); c.rotate(mo.rot); c.translate(-x, -y); c.drawImage(BOT.canvas, X0, Y0, size, size); c.restore();
    const q = BOT.api.eyePoints(), k = size / 640, mp = (p) => ({ x: X0 + p.x * k, y: Y0 + p.y * k }); pts = { eyeL: mp(q.eyeL), eyeR: mp(q.eyeR) };
  } else { pts = drawAvatar2D(c, x, y, sc * 0.62, m, T, STORY.skin, STORY.light); }
  if (circle) { c.restore(); const ci = LAYOUT.circle; c.lineWidth = 9; c.strokeStyle = ACC[0]; c.beginPath(); c.arc(ci.x, ci.y, ci.r, 0, TAU); c.stroke(); c.lineWidth = 5; c.strokeStyle = HI; c.beginPath(); c.arc(ci.x, ci.y, ci.r + 10, T * 1.2, T * 1.2 + 1.6); c.stroke(); }
  PTS = pts;
}
function beam(c, x0, y0, x1, y1, w, col, a) { c.save(); c.globalCompositeOperation = 'lighter'; c.lineCap = 'round'; [[w * 3.4, 0.2, col], [w * 1.9, 0.4, col], [w * 0.8, 1, '#FFFFFF']].forEach(([lw, al, cc]) => { c.strokeStyle = hexA(cc, al * a); c.lineWidth = lw; c.beginPath(); c.moveTo(x0, y0); c.lineTo(x1, y1); c.stroke(); }); c.restore(); }
function drawCtaFx(c, T) {
  const S = ctaState(T); if (!S || !PTS) return; const k = S.c, B = BTN[k.kind], srcs = [PTS.eyeL, PTS.eyeR], col = '#FF3D5E';
  if (T >= k.fire - 0.6 && T < k.fire) srcs.forEach((s) => blob(c, s.x, s.y, 26 + 44 * S.charge, col, 0.55 * S.charge));
  if (S.firing) { const grow = easeOut(cl((T - k.fire) / 0.07)), w = 9 * (0.85 + 0.15 * Math.sin(T * 90)); srcs.forEach((s) => { beam(c, s.x, s.y, lerp(s.x, k.x, grow), lerp(s.y, k.y, grow), w, col, 1); blob(c, s.x, s.y, 60, col, 0.8); }); blob(c, k.x, k.y, 120 * grow, '#FFFFFF', 0.5 * grow); }
  const tt = T - k.hit; if (tt >= 0 && tt < 1.0) { const p = tt; blob(c, k.x, k.y, 90 + 260 * easeOut(p), '#FFFFFF', 0.9 * (1 - p)); blob(c, k.x, k.y, 60 + 200 * easeOut(p), B.c, 0.8 * (1 - p));
    c.save(); c.globalCompositeOperation = 'lighter'; c.lineWidth = 14 * (1 - p) + 2; c.strokeStyle = hexA('#FFE14D', 0.9 * (1 - p)); c.beginPath(); c.arc(k.x, k.y, 20 + 260 * easeOut(p), 0, TAU); c.stroke(); c.restore();
    k.frags.forEach((f) => { const x = k.x + Math.cos(f.a) * f.v * tt, y = k.y + Math.sin(f.a) * f.v * tt + 520 * tt * tt; c.save(); c.globalAlpha = 1 - p; c.translate(x, y); c.rotate(f.rot * tt); c.fillStyle = f.col; c.fillRect(-f.s / 2, -f.s / 2, f.s, f.s); c.restore(); }); }
}

// ---------- captions (4 looks) ----------
function drawCaptions(c, T, bi) {
  const B = BEATS[bi]; if (!B.words.length) return; const L = LAYOUT.cap, st = STYLE.cap; let wj = 0; for (let j = 0; j < B.words.length; j++) if (B.words[j].t0 <= T) wj = j;
  const ch = B.chunks.find((x) => wj >= x.a && wj <= x.b) || B.chunks[0]; c.save(); let size = st === 'clean' ? 62 : 72; c.font = `900 ${size}px ${FONT}`; c.textBaseline = 'alphabetic'; c.textAlign = 'left';
  let mw = 0; for (let i = ch.a; i <= ch.b; i++) mw = Math.max(mw, c.measureText(B.words[i].txt).width); const maxW = L.w - 10; if (mw > maxW) { size = Math.floor(size * maxW / mw); c.font = `900 ${size}px ${FONT}`; }
  const sp = c.measureText(' ').width, items = []; for (let i = ch.a; i <= ch.b; i++) items.push({ i, w: B.words[i].txt, wd: c.measureText(B.words[i].txt).width });
  const lines = []; let cur = [], cw = 0; for (const it of items) { const add = (cur.length ? sp : 0) + it.wd; if (cw + add > maxW && cur.length) { lines.push({ it: cur, w: cw }); cur = [it]; cw = it.wd; } else { cur.push(it); cw += add; } } if (cur.length) lines.push({ it: cur, w: cw });
  const lh = size * 1.1, y0 = L.y - ((lines.length - 1) * lh) / 2 + size * 0.34, csc = 0.88 + 0.12 * easeBack(cl((T - B.words[ch.a].t0) / 0.16)); c.translate(L.x, L.y); c.scale(csc, csc); c.translate(-L.x, -L.y);
  if (st === 'clean') { const bw = Math.max(...lines.map((l) => l.w)) + 56, bh = lines.length * lh + 26; c.fillStyle = 'rgba(8,6,24,0.68)'; rr(c, L.x - bw / 2, L.y - bh / 2 - 4, bw, bh, 26); c.fill(); }
  lines.forEach((ln, li) => {
    let x = L.x - ln.w / 2; const y = y0 + li * lh;
    if (st === 'box') { c.fillStyle = 'rgba(8,6,24,0.66)'; rr(c, x - 18, y - size * 0.86, ln.w + 36, size * 1.12, 18); c.fill(); }
    ln.it.forEach((it) => {
      const active = it.i === wj, pop = active ? 1 + 0.14 * easeOut(cl((T - B.words[it.i].t0) / 0.1)) : 1; c.save(); const cx = x + it.wd / 2, cy = y - size * 0.33; c.translate(cx, cy); c.scale(pop, pop); c.translate(-cx, -cy);
      if (st === 'pop') { c.lineJoin = 'round'; c.lineWidth = size * 0.2; c.strokeStyle = '#000'; c.shadowColor = 'rgba(0,0,0,0.6)'; c.shadowBlur = 14; c.shadowOffsetY = 6; c.strokeText(it.w, x, y); c.shadowColor = 'transparent'; c.fillStyle = active ? HI : '#FFFFFF'; }
      else if (st === 'box') { if (active) { c.fillStyle = ACC[0]; rr(c, x - 10, y - size * 0.8, it.wd + 20, size * 1.0, 14); c.fill(); } c.fillStyle = '#FFFFFF'; }
      else if (st === 'neon') { c.shadowColor = active ? HI : ACC[0]; c.shadowBlur = active ? 34 : 20; c.lineJoin = 'round'; c.lineWidth = size * 0.07; c.strokeStyle = active ? HI : ACC[0]; c.strokeText(it.w, x, y); c.fillStyle = '#FFFFFF'; }
      else c.fillStyle = active ? HI : '#FFFFFF';
      c.fillText(it.w, x, y); c.restore(); x += it.wd + sp;
    });
  });
  c.restore();
}

// ---------- main render ----------
function beatAt(T) { let b = 0; for (let i = 0; i < TL.E.length; i++) if (TL.E[i] <= T) b = i; return b; }
function render(T) {
  if (!STORY || !TL || !BEATS.length) { ctx.fillStyle = '#0C0A1E'; ctx.fillRect(0, 0, CW, CH); return; }
  T = cl(T, 0, TL.total); const bi = beatAt(T), lt = T - TL.E[bi], end = bi + 1 < BEATS.length ? TL.E[bi + 1] : TL.total, dur = Math.max(0.5, end - TL.E[bi]);
  drawBG(ctx, T, bi); drawTop(ctx, T); drawContent(ctx, T, bi, lt, dur); drawBot(ctx, T, bi); drawCtaFx(ctx, T); drawCaptions(ctx, T, bi);
}
window.frameJPEG = (T) => { render(T); return cv.toDataURL('image/jpeg', 0.92).split(',')[1]; };
Object.defineProperty(window, 'DURATION', { get: () => (TL ? TL.total : 0) });

// ---------- boot ----------
function initBot() { try { if (window.BOT3D) { const api = window.BOT3D.create(640); BOT = { api, canvas: api.canvas, camY: 0.1, camZ: 7.8 }; window._webgl = true; } else window._webgl = false; } catch (e) { console.log('3D bot unavailable: ' + e); BOT = null; window._webgl = false; } }
const DEMO = { seed: 5, label: 'HOW-TO', platform: 'instagram', layout: 'stack', capStyle: 'pop', cardStyle: 'glass', palv: 'dark1', pattern: 'grid', floaters: 'icons', trans: 'slide', imgStyle: 'tilt', tilt: 1, skin: 'ig_sunset',
  beats: [
    { say: 'Your reels get ten views. Here is why.', scene: { type: 'hook', text: 'Why your reels get 10 views', vis: 'slam' } },
    { say: 'The first three seconds decide everything.', mood: 'surprised', scene: { type: 'stat', big: '3 sec', label: 'to hook a viewer', example: true } },
    { say: 'Tap the plus button to start a new reel.', scene: { type: 'phone', screen: 'feed', tap: 'create', note: 'Tap plus to create' } },
    { say: 'Compare hooks that work and hooks that flop.', scene: { type: 'compare', a: 'Instagram', b: 'TikTok', rows: [{ label: 'Best length', a: 'Under 30 sec', b: 'Under 20 sec', win: 'b' }, { label: 'Hook style', a: 'Bold text', b: 'Quick question', win: 'a' }] } },
    { say: 'Three steps to fix it today.', scene: { type: 'steps', title: 'Fix your hook', items: ['Open with the result', 'Add big text', 'Cut the intro'] } },
    { say: 'Comment which platform you want next.', cta: 'comment', scene: { type: 'cta', kind: 'comment' } },
    { say: 'Which one will you try first?', mood: 'happy', scene: { type: 'chart', kind: 'bar', title: 'Where beginners post', labels: ['IG', 'TikTok', 'FB'], values: [80, 57, 66], unit: '%', example: true } } ] };
(async function () {
  try {
    const l = document.createElement('link'); l.rel = 'stylesheet'; l.href = 'https://fonts.googleapis.com/css2?family=Montserrat:wght@500;600;700;800;900&display=block';
    await new Promise((res) => { l.onload = res; l.onerror = res; setTimeout(res, 6000); document.head.appendChild(l); });
    await Promise.race([Promise.all(['900 60px "Montserrat"', '800 60px "Montserrat"', '700 60px "Montserrat"', '600 60px "Montserrat"', '500 60px "Montserrat"'].map((f) => document.fonts.load(f, 'AaZz09$%'))), new Promise((r) => setTimeout(r, 6000))]);
  } catch (e) {}
  await new Promise((r) => setTimeout(r, 30));
  try {
    initBot();
    const playBtn = document.getElementById('play'), seek = document.getElementById('seek'), timeEl = document.getElementById('time');
    if (new URLSearchParams(location.search).has('demo')) { window.setStory(DEMO); window.setVoice(BEATS.map((b) => b.words.length * 0.36)); }
    let cur = 0, playing = false, tPrev = 0;
    function draw() { if (TL) { seek.max = TL.total; seek.value = cur; timeEl.textContent = cur.toFixed(1) + ' / ' + TL.total.toFixed(1); } render(cur); }
    function tick(now) { if (!playing) return; cur += (now - tPrev) / 1000; tPrev = now; if (TL && cur >= TL.total) cur = 0; draw(); requestAnimationFrame(tick); }
    playBtn.onclick = () => { playing = !playing; playBtn.textContent = playing ? 'Pause' : 'Play'; if (playing) { tPrev = performance.now(); requestAnimationFrame(tick); } };
    seek.oninput = () => { cur = parseFloat(seek.value); draw(); }; draw();
  } catch (e) { console.log('boot error: ' + e); } finally { window._ready = true; }
})();

</script>
</body>
</html>
'''

# ============================ VOICE ============================
PRON = [(r"\bGPUs?\b", "G P U"), (r"\bIG\b", "Instagram"), (r"\bFB\b", "Facebook"), (r"\bFYP\b", "F Y P"), (r"\bCTA\b", "C T A"), (r"\bSEO\b", "S E O"), (r"\bDMs?\b", "D M"), (r"\bUGC\b", "U G C"),
        (r"\bKPIs?\b", "K P I"), (r"\bROI\b", "R O I"), (r"\bAI\b", "A I"), (r"\bUI\b", "U I"), (r"\bvs\.?(?=\s)", "versus"), (r"\bB-roll\b", "B roll"), (r"\bQ&A\b", "Q and A")]
def clean_tts(t):
    t = t.replace("\u2014", ", ").replace("\u2013", ", ").replace("%", " percent").replace("&", " and ")
    t = re.sub(r"\$\s?(\d[\d,\.]*)", r"\1 dollars", t); t = re.sub(r"[*#_()\[\]/\\]", " ", t); t = re.sub(r"(?<=[A-Za-z])-(?=[A-Za-z])", " ", t)
    for pat, rep_ in PRON: t = re.sub(pat, rep_, t)
    t = re.sub(r"\s+", " ", t).strip()
    if t and t[-1] not in ".!?": t += "."
    return t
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
        samples, sr = _kokoro.create(text, voice=CUR["kokoro"], speed=1.04, lang="en-us"); sf.write(out, samples, sr)
        return Path(out).exists() and Path(out).stat().st_size > 100
    except Exception as e: print(f"  Kokoro error: {e}"); _kokoro = False; return False
async def _edge(text, mp3):
    import edge_tts
    await edge_tts.Communicate(text, CUR["edge"], rate=EDGE_RATE).save(mp3)
def edge_speak(text, out):
    mp3 = out + ".mp3"
    try:
        asyncio.run(_edge(text, mp3)); r = run(["ffmpeg", "-y", "-i", mp3, "-ar", "24000", "-ac", "1", out]); return r.returncode == 0 and Path(out).stat().st_size > 100
    except Exception as e: print(f"  Edge error: {e}"); return False
def piper_speak(text, out):
    if not (Path(PIPER_BIN).exists() and Path(PIPER_VOICE).exists()): return False
    try:
        env = os.environ.copy(); env["LD_LIBRARY_PATH"] = str(Path.home() / ".cache/piper") + ":" + env.get("LD_LIBRARY_PATH", "")
        r = subprocess.run([PIPER_BIN, "--model", PIPER_VOICE, "--output_file", out], input=text.encode(), capture_output=True, timeout=60, env=env); return r.returncode == 0 and Path(out).stat().st_size > 100
    except Exception as e: print(f"  Piper error: {e}"); return False
ENGINE_FUNCS = {"kokoro": kokoro_speak, "edge": edge_speak, "piper": piper_speak}
def norm_wav(src, dst):
    af = "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.02,areverse,silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.02,areverse"
    r = run(["ffmpeg", "-y", "-i", src, "-af", af, "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", dst]); return r.returncode == 0 and Path(dst).exists() and Path(dst).stat().st_size > 400
def duration_of(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True)
    try: return float(r.stdout.strip())
    except Exception: return 0.0
def synth_all(lines, tmp):
    for name in TTS_ORDER:
        fn = ENGINE_FUNCS.get(name.strip())
        if not fn: continue
        print(f"Voice engine: {name}"); segs = []
        for i, line in enumerate(lines):
            raw, wav = os.path.join(tmp, f"{name}_raw{i}.wav"), os.path.join(tmp, f"{name}_seg{i}.wav")
            if fn(clean_tts(line), raw) and norm_wav(raw, wav) and duration_of(wav) > 0.3: segs.append(wav)
            else: print(f"  line {i} failed on {name}"); break
        if len(segs) == len(lines): return segs
    return None
def speed_up(segs, factor, tmp):
    out = []
    for i, s in enumerate(segs):
        d = os.path.join(tmp, f"fast{i}.wav")
        if run(["ffmpeg", "-y", "-i", s, "-filter:a", f"atempo={factor:.3f}", "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", d]).returncode == 0: out.append(d)
        else: return segs
    return out
def concat_wavs(parts, out):
    lst = out + ".txt"
    with open(lst, "w") as f:
        for p in parts: f.write(f"file '{p}'\n")
    return run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c:a", "pcm_s16le", out]).returncode == 0
def silence(d, out): run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", f"{d:.3f}", "-c:a", "pcm_s16le", out])
def compute_env(wav, total):
    nf = int(math.ceil(total * FPS))
    if not wav: return [0.0] * nf
    with wave.open(wav, "rb") as w: sr = w.getframerate(); raw = w.readframes(w.getnframes())
    a = array.array("h"); a.frombytes(raw); win = int(sr / FPS); vals = []
    for i in range(nf):
        c = int(i / FPS * sr); seg = a[max(0, c - win // 2): min(len(a), c + win // 2)]
        vals.append(math.sqrt(sum(x * x for x in seg) / len(seg)) if seg else 0.0)
    ref = sorted(vals)[int(len(vals) * 0.92)] or 1.0
    return [round(min(1.0, v / ref) ** 0.8, 3) for v in vals]
def pick_music():
    found = []
    for e in os.scandir("."):
        if e.is_dir() and e.name.lower().startswith("bgmusic"):
            for x in MUSIC_EXT: found += glob.glob(os.path.join(e.path, f"*.{x}")) + glob.glob(os.path.join(e.path, f"*.{x.upper()}"))
    return random.choice(found) if found else None

# ============================ RENDER ============================
def ensure_three():
    if Path("three.min.js").exists() and Path("three.min.js").stat().st_size > 100_000: return
    for url in ["https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js", "https://unpkg.com/three@0.128.0/build/three.min.js", "https://cdn.jsdelivr.net/npm/three@0.128.0/build/three.min.js"]:
        for _ in range(2):
            try:
                r = requests.get(url, timeout=25)
                if r.status_code == 200 and len(r.content) > 100_000: Path("three.min.js").write_bytes(r.content); print("three.js downloaded"); return
            except Exception as e: print(f"  three.js download failed ({url}): {e}")
    print("WARNING: could not download three.js, the presenter will use the simple 2D fallback")
def render_video(page_story, img_urls):
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    opts = Options()
    for a in ["--headless=new", "--no-sandbox", "--disable-dev-shm-usage", "--window-size=1280,900", "--force-device-scale-factor=1", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
              "--ignore-gpu-blocklist", "--enable-webgl", "--autoplay-policy=no-user-gesture-required", "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows", "--no-first-run", "--allow-file-access-from-files"]: opts.add_argument(a)
    opts.set_capability("goog:loggingPrefs", {"browser": "ALL"})
    driver = webdriver.Chrome(options=opts); driver.set_script_timeout(600); driver.get("file://" + os.path.abspath(HTML_FILE))
    for _ in range(120):
        if driver.execute_script("return window._ready === true;"): break
        time.sleep(1)
    else:
        try: print("Browser log:", driver.get_log("browser")[-12:])
        except Exception: pass
        driver.quit(); raise RuntimeError("Page never became ready")
    mp4 = str(OUT_DIR / "reel.mp4"); used_images = 0
    try:
        print("3D presenter (WebGL):", driver.execute_script("return window._webgl === true;"))
        lines = driver.execute_script("return window.setStory(arguments[0]).lines;", page_story)
        with tempfile.TemporaryDirectory() as tmp:
            if USE_IMAGES and img_urls:
                imgs = prepare_images(img_urls, tmp)
                if imgs: used_images = driver.execute_async_script("var cb=arguments[arguments.length-1]; window.setImages(arguments[0]).then(cb).catch(function(){cb(0);});", imgs)
            print(f"Source images in video: {used_images}")
            segs = synth_all(lines, tmp)
            if not segs: raise RuntimeError("All voice engines failed")
            durs = [duration_of(s) for s in segs]; est = sum(durs) + 0.12 * len(durs) + 0.85
            if est > MAX_SECONDS:
                f = min(1.3, est / MAX_SECONDS); print(f"Too long ({est:.1f}s), speeding voice by {f:.2f}x"); segs = speed_up(segs, f, tmp); durs = [duration_of(s) for s in segs]
            print("Voice durations:", [round(d, 2) for d in durs])
            tl = driver.execute_script("return window.setVoice(arguments[0]);", durs); starts, total = tl["starts"], float(tl["total"]); print(f"Video length: {total:.1f}s")
            parts, cursor, n = [], 0.0, 0
            for i, w in enumerate(segs):
                gap = max(0.0, starts[i] - cursor)
                if gap > 0.005: s = os.path.join(tmp, f"gap{n}.wav"); silence(gap, s); parts.append(s); n += 1
                parts.append(w); cursor = starts[i] + durs[i]
            voice_wav = os.path.join(tmp, "voice.wav")
            if not concat_wavs(parts, voice_wav): raise RuntimeError("Voice concat failed")
            driver.execute_script("window.setEnv(arguments[0]);", compute_env(voice_wav, total))
            music = pick_music(); print("Music:", music)
            cmd = ["ffmpeg", "-y", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-", "-i", voice_wav]
            af = [f"[1:a]aresample=48000,aformat=channel_layouts=stereo,apad=whole_dur={total:.3f}[voice]"]; mix = ["[voice]"]
            if music:
                d = duration_of(music); ss = random.uniform(0, max(0, d - total - 2)) if d > total + 4 else 0
                cmd += ["-stream_loop", "-1", "-ss", f"{ss:.2f}", "-t", f"{total:.3f}", "-i", music]
                af.append(f"[2:a]aresample=48000,aformat=channel_layouts=stereo,volume={MUSIC_VOLUME},afade=t=in:st=0:d=1,afade=t=out:st={max(0, total - 1.2):.2f}:d=1.2,apad=whole_dur={total:.3f}[music]"); mix.append("[music]")
            af.append("".join(mix) + f"amix=inputs={len(mix)}:duration=longest:dropout_transition=0,volume={len(mix)},alimiter=limit=0.95[a]")
            cmd += ["-filter_complex", "[0:v]scale=1080:1920:flags=lanczos,format=yuv420p[v];" + ";".join(af), "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}", "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", mp4]
            log = open(OUT_DIR / "ffmpeg.log", "wb"); proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=log); nframes = int(math.ceil(total * FPS)); print(f"Capturing {nframes} frames...")
            try:
                for i in range(nframes):
                    proc.stdin.write(base64.b64decode(driver.execute_script("return window.frameJPEG(arguments[0]);", i / FPS)))
                    if i % 100 == 0: print(f"  frame {i}/{nframes}")
                proc.stdin.close()
            except BrokenPipeError: print("ffmpeg closed the pipe early")
            proc.wait(); log.close()
    finally: driver.quit()
    if proc.returncode != 0 or not os.path.exists(mp4) or os.path.getsize(mp4) < 10000:
        print(open(OUT_DIR / "ffmpeg.log", errors="ignore").read()[-1500:]); raise RuntimeError("Encoding failed")
    print(f"Video: {os.path.getsize(mp4)/1024/1024:.1f} MB, {total:.1f}s"); return mp4, bool(used_images), total

# ============================ PUBLISH ============================
def post_facebook(mp4, desc):
    base = f"https://graph.facebook.com/{FB_VER}/{FB_PAGE_ID}/video_reels"
    r = requests.post(base, data={"upload_phase": "start", "access_token": FB_TOKEN}, timeout=60); print("Reel start:", r.status_code, r.text[:200])
    if r.status_code >= 400: raise RuntimeError(f"FB start failed: {r.text[:300]}")
    j = r.json(); vid, up = j["video_id"], j["upload_url"]; size = os.path.getsize(mp4)
    with open(mp4, "rb") as f: u = requests.post(up, headers={"Authorization": f"OAuth {FB_TOKEN}", "offset": "0", "file_size": str(size)}, data=f, timeout=900)
    print("Reel upload:", u.status_code, u.text[:200])
    if u.status_code >= 400: raise RuntimeError(f"FB upload failed: {u.text[:300]}")
    fin = requests.post(base, data={"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED", "description": desc[:2000], "access_token": FB_TOKEN}, timeout=120); print("Reel finish:", fin.status_code, fin.text[:200])
    if fin.status_code >= 400: raise RuntimeError(f"FB finish failed: {fin.text[:300]}")
    return vid

# ============================ MAIN ============================
HASHTAGS = {"instagram": ["#instagramtips", "#instagramgrowth"], "tiktok": ["#tiktoktips", "#tiktokgrowth"], "facebook": ["#facebooktips", "#facebookgrowth"], "general": ["#socialmediatips", "#socialmediagrowth"]}
def pick_cta(hist):
    last_had = bool(hist and hist[-1].get("cta")); chance = CTA_CHANCE * (0.35 if last_had else 1.0)
    return wchoice(CTA_WEIGHTS) if random.random() < chance else None
def ever_pick(hist, platform):
    pool = [t for t, p in EVERGREEN if p in ("any", platform)]; recent = {h.get("seed") for h in hist[-40:]}
    fresh = [t for t in pool if t not in recent]
    if random.random() < 0.15 or not fresh:
        t = brainstorm(platform, hist)
        if t: return t
    return random.choice(fresh or pool)
def main():
    Path(HTML_FILE).write_text(HTML_SRC, encoding="utf-8"); ensure_three()
    if not GEMINI_KEY: raise RuntimeError("GEMINI_API_KEY missing")
    if not DRY and not RENDER_ONLY and not (FB_TOKEN and FB_PAGE_ID): raise RuntimeError("FB_PAGE_TOKEN or FB_PAGE_ID missing")
    hist = load_hist(); persona = PERSONA_PICK if PERSONA_PICK in PERSONAS else pick_avoiding(list(PERSONAS), hist, "persona")
    mode = MODE if MODE in ("trend", "evergreen") else ("trend" if random.random() < TREND_CHANCE else "evergreen")
    story = ctx = img_urls = fmt = hook_key = None; has_data = False
    def hook_for(data): return pick_avoiding([k for k in HOOKS if data or k != "stat"], hist, "hook", 3)
    if mode == "trend":
        for cand in gather_trends(hist, TOPIC_RE)[:6]:
            print(f"\nTrying trend: {cand['title']}"); facts, urls = build_trend_facts(cand)
            if len(facts) < 400: print("  not enough facts, skipping"); continue
            plat = PLATFORM_PICK if PLATFORM_PICK in PLAT_PATTERNS else detect_platform(cand["title"] + " " + facts[:1500]); has_data = len(re.findall(r"\d", facts)) >= 3
            fmt = choose_format(hist, "trend", has_data, FORMAT_PICK); hook_key = hook_for(has_data)
            ctx = {"mode": "trend", "platform": plat, "other": random.choice([p for p in PLAT_PATTERNS if p != plat]), "source": cand["src"], "uid": cand["uid"], "title": cand["title"], "url": cand["url"], "seed": cand["title"][:80]}
            print(f"Platform: {plat} | Format: {fmt} | Hook: {hook_key} | Persona: {persona}"); story = make_script(ctx, facts, persona, fmt, hook_key, bool(urls))
            if story: img_urls = urls; break
        if not story: print("No usable trend, falling back to evergreen."); mode = "evergreen"
    if mode == "evergreen":
        for _ in range(4):
            plat = PLATFORM_PICK if PLATFORM_PICK in PLAT_PATTERNS else random.choice([p for p in PLAT_WEIGHTS for _ in range(PLAT_WEIGHTS[p])]) if random.random() < 0.9 else "general"
            if plat != "general" and hist and hist[-1].get("platform") == plat and PLATFORM_PICK == "all" and random.random() < 0.7: plat = random.choice([p for p in PLAT_PATTERNS if p != plat])
            topic = ever_pick(hist, plat if plat != "general" else "any"); has_data = bool(relevant_stats(plat)); fmt = choose_format(hist, "evergreen", has_data, FORMAT_PICK); hook_key = hook_for(has_data)
            other = random.choice([p for p in PLAT_PATTERNS if p != plat]) if plat in PLAT_PATTERNS else "tiktok"; uid = "ev:" + hashlib.md5(f"{topic}|{plat}|{fmt}".encode()).hexdigest()[:16]
            if any(h.get("uid") == uid for h in hist): continue
            facts, urls, src = build_ever_facts(topic, plat, fmt, other)
            ctx = {"mode": "evergreen", "platform": plat, "other": other, "source": src, "uid": uid, "title": topic, "url": "", "seed": topic}
            print(f"\nEvergreen: {topic}\nPlatform: {plat} | Format: {fmt} | Hook: {hook_key} | Persona: {persona}"); story = make_script(ctx, facts, persona, fmt, hook_key, bool(urls))
            if story: img_urls = urls; break
    if not story: raise RuntimeError("No usable story found")
    plat = ctx["platform"]; styles = pick_styles(hist, plat, hook_key)
    ht = str(story["hook_text"]).strip(); m = re.search(r"\d[\d,.]*\s?(?:%|percent|sec|seconds|x)?", ht); num = m.group().strip() if m else ""
    vis = styles["hookVis"] if not (styles["hookVis"] == "counter" and not num) else "slam"; styles["hookVis"] = vis
    story["beats"][0]["scene"] = {"type": "hook", "text": ht, "vis": vis, "num": num}
    cta = pick_cta(hist)
    if cta:
        story["beats"].insert(len(story["beats"]) - 1, {"say": random.choice(CTA_LINES[cta]), "mood": "happy", "scene": {"type": "cta", "kind": cta}, "cta": cta})
    print("CTA this video:", cta, "| Styles:", json.dumps(styles))
    story["platform"] = plat if plat in PLAT_PATTERNS else "general"
    page = {"seed": random.randint(1, 10**9), "label": FORMATS[fmt]["label"], "platform": story["platform"], "headline": story["headline"], "source": ctx.get("source", ""), "format": ctx["mode"], "beats": story["beats"], "layout": styles["layout"],
            "capStyle": styles["capStyle"], "cardStyle": styles["cardStyle"], "palv": styles["palv"], "pattern": styles["pattern"], "floaters": styles["floaters"], "trans": styles["trans"], "imgStyle": styles["imgStyle"], "tilt": styles["tilt"],
            "skin": styles["skin"], "light": styles["light"], "eyes": styles["eyes"]}
    print("\nScript:\n" + json.dumps(story, indent=2, ensure_ascii=False))
    mp4, used_img, total = render_video(page, img_urls)
    tags = " ".join(dict.fromkeys([t if t.startswith("#") else "#" + t for t in (story.get("hashtags", [])[:6] + HASHTAGS[story["platform"]])]))[:300]
    credit = (f"Source: {ctx['source']}" if ctx.get("source") else "") + (f"\nImage: {ctx['source']}" if used_img and ctx.get("source") else "")
    desc = f"{story['headline']}\n\n{story.get('caption', '')}\n\n{credit}\n\n{tags}".replace("\n\n\n\n", "\n\n").strip()
    (OUT_DIR / "caption.txt").write_text(desc, encoding="utf-8")
    meta = {"uid": ctx["uid"], "title": ctx["title"], "url": ctx["url"], "source": ctx.get("source", ""), "persona": persona, "format": fmt, "hook": hook_key, "platform": story["platform"], "mode": ctx["mode"], "seed": ctx["seed"],
            "style": styles, "headline": story["headline"], "hashtags": story.get("hashtags", []), "cta": cta, "seconds": round(total, 1), "date": dt.datetime.utcnow().strftime("%Y-%m-%d")}
    (OUT_DIR / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    if DRY or RENDER_ONLY: print("Render only: not posting from the script."); return
    meta["fb_id"] = post_facebook(mp4, desc); hist.append(meta); save_hist(hist); print("Saved history. Done.")

if __name__ == "__main__":
    main()
