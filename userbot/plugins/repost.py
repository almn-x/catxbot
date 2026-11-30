# ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~# CATXBot Repost Plugin #~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~#
# Copyright (C) 2020-2023 by TgCatUB@Github.
# This file is part of: https://github.com/TgCatUB/catuserbot
# and is released under the "GNU v3.0 License Agreement".
# Please see: https://github.com/TgCatUB/catuserbot/blob/master/LICENSE
# ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~#
# FINAL REPOST PLUGIN v8 — production-ready
# • Pollinations AI → Local Dictionary → Original fallback chain
# • Hidden link: offset-based positional replacement (no shift)
# • Link text: word-by-word only (Option B), case-preserved
# • Media/document support (fixes MediaEmptyError)
# • Forward tag setting (default OFF)
# • Silent skip for missing permissions
# • Schedule with time windows + expiry + UUID tracking

import asyncio
import datetime
import html as html_module
import json
import random
import re
import urllib.parse
import uuid
from zoneinfo import ZoneInfo

import aiohttp
from telethon import Button, functions, types
from telethon.errors import FloodWaitError
from telethon.tl.types import Channel, Chat, MessageEntityTextUrl

from userbot import catub
from ..core.managers import edit_or_reply
from ..core.logger import logging
from ..sql_helper.globals import addgvar, delgvar, gvarstatus

LOGS = logging.getLogger("CatUserbot.Repost")
plugin_category = "tools"
TZ = ZoneInfo("Asia/Kolkata")
PREFIX = "CAT_REPOST_"
SCHEDULER_TASK = None

# ═══════════════════ STORAGE ═══════════════════

def _get(k, d=None):
    v = gvarstatus(PREFIX + k)
    return d if v is None else v

def _save(k, v):
    addgvar(PREFIX + k, json.dumps(v, ensure_ascii=False))

def _load(k, d):
    v = _get(k)
    if v is None:
        return d
    try:
        return json.loads(v)
    except (TypeError, ValueError):
        return d

def _flag(k):
    v = gvarstatus(PREFIX + k)
    if v is None:
        return False
    return str(v).strip().lower() in ("true", "1", "yes", "on")

def _button_enabled():
    return _flag("BUTTON")

def _emoji_enabled():
    return _flag("EMOJI")

def _typo_enabled():
    return _flag("TYPO")

def _forward_enabled():
    return _flag("FORWARD")

def _targets():
    v = _load("TARGETS", [])
    return [t for t in v if isinstance(t, dict)] if isinstance(v, list) else []

def _save_targets(items):
    seen, out = set(), []
    for it in items:
        k = str(it.get("id"))
        if k not in seen:
            seen.add(k); out.append(it)
    _save("TARGETS", out)

def _excluded():
    v = _load("EXCLUDED", [])
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []

def _save_excluded(items):
    _save("EXCLUDED", items)

def _folder_id():
    v = _load("FOLDER_ID", None)
    return v if v is None or isinstance(v, (int, list)) else None

def _delay():
    v = _load("DELAY", [0, 0])
    if not isinstance(v, list) or len(v) != 2:
        return 0, 0
    try:
        lo, hi = max(0, int(v[0])), max(0, int(v[1]))
        return min(lo, hi), max(lo, hi)
    except (TypeError, ValueError):
        return 0, 0

def _schedules():
    v = _load("SCHEDULES", [])
    if not isinstance(v, list):
        return []
    out = []
    for s in v:
        if not isinstance(s, dict):
            continue
        if not isinstance(s.get("last_fired"), dict):
            s["last_fired"] = {}
        out.append(s)
    return out

def _save_schedules(items):
    _save("SCHEDULES", items)

def _queue():
    v = _load("QUEUE", [])
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []

def _save_queue(items):
    _save("QUEUE", items)

# ═══════════════════ DICTIONARIES ═══════════════════

_HINGLISH_WORDS = {
    "new": ["naya", "nayi"], "old": ["purana", "puranee"],
    "fast": ["jaldi", "fatafat"], "slow": ["dheere", "dheere se"],
    "now": ["abhi", "turant"], "later": ["baad me"],
    "soon": ["jald", "jaldi"], "today": ["aaj"], "tomorrow": ["kal"],
    "watch": ["dekho", "dekh lo"], "see": ["dekho", "dekh lo"],
    "look": ["dekho", "dekh lo"], "read": ["padho", "padh lo"],
    "join": ["jud jao", "join karo"], "click": ["click karo", "dabao"],
    "tap": ["tap karo", "dabao"], "download": ["download karo", "utaro"],
    "get": ["lo", "le lo"], "grab": ["le lo", "pakad lo"],
    "check": ["check karo", "dekho"], "share": ["share karo", "baant do"],
    "visit": ["jao", "dekho"], "subscribe": ["subscribe karo", "jud jao"],
    "follow": ["follow karo", "pichhe chalo"],
    "buy": ["kharido", "le lo"], "sell": ["becho"],
    "start": ["shuru karo"], "stop": ["band karo"],
    "here": ["yahan", "idhar"], "there": ["wahan", "udhar"],
    "where": ["kahan"], "what": ["kya"], "why": ["kyu", "kyun"],
    "how": ["kayse", "kaise"], "when": ["kab"], "who": ["kaun"],
    "you": ["tum", "aap"], "we": ["hum"], "they": ["vo"],
    "he": ["vo"], "she": ["vo"], "it": ["ye", "vo"],
    "my": ["mera", "meri"], "your": ["tumhara", "aapka"],
    "our": ["humara"],
    "is": ["hai"], "are": ["ho", "hain"], "was": ["tha", "thee"],
    "were": ["the"], "have": ["hai", "pas hai"], "has": ["hai"],
    "do": ["karo"], "make": ["banao"], "create": ["banao"],
    "add": ["jodo", "add karo"], "remove": ["hatao", "remove karo"],
    "delete": ["delete karo", "hatao"], "open": ["kholo", "open karo"],
    "close": ["band karo"],
    "good": ["accha", "badhiya"], "bad": ["bura", "kharab"],
    "great": ["mahaan", "badhiya"], "best": ["sabse accha", "best"],
    "nice": ["accha", "badhiya"], "amazing": ["shandar", "kamaal"],
    "awesome": ["shandar", "zabardast"],
    "wonderful": ["shandar", "behtareen"],
    "fantastic": ["shandar", "behtareen"],
    "excellent": ["shandar", "behtareen"],
    "big": ["bada"], "small": ["chhota"],
    "long": ["lamba"], "short": ["chhota"],
    "hot": ["garam"], "cold": ["thanda"],
    "free": ["muft", "free"], "premium": ["premium", "khaas"],
    "limited": ["seemited", "kuch"],
    "available": ["milega", "available"],
    "important": ["zaroori", "mahattvapurna"],
    "file": ["file"], "movie": ["movie", "film"],
    "song": ["gaana", "song"], "video": ["video"],
    "channel": ["channel"], "group": ["group"],
    "link": ["link"], "post": ["post"],
    "content": ["content"], "update": ["update"],
    "news": ["khabar", "news"],
    "deal": ["deal", "offer"], "offer": ["offer", "deal"],
    "very": ["bahut"], "really": ["sach me", "waqai"],
    "also": ["bhi"], "only": ["sirf", "bas"],
    "always": ["hamesha"], "never": ["kabhi nahi"],
    "sometimes": ["kabhi kabhi"], "again": ["phir se", "dobara"],
    "already": ["pehle hi", "pehle se"],
    "and": ["aur"], "or": ["ya"], "but": ["lekin", "par"],
    "so": ["to", "toh"], "because": ["kyunki", "kyu ki"],
    "if": ["agar"], "then": ["tab", "phir"],
    "with": ["ke saath"], "without": ["ke bina"],
}

_HINGLISH_PHRASES = {
    "how are you": ["kayse ho", "kaise ho"],
    "download fast": ["jaldi download karo", "fatafat download karo"],
    "download now": ["abhi download karo", "turant download karo"],
    "click here": ["yahan click karo", "idhar click karo"],
    "check this out": ["isko check karo", "yeh dekho"],
    "don't miss": ["miss mat karo", "galti mat karo"],
    "join now": ["abhi join karo", "turant join karo"],
    "watch now": ["abhi dekho", "turant dekho"],
    "limited time": ["seemited time", "kuch time ke liye"],
    "available now": ["abhi available hai"],
    "new file is here": ["naya file aya hai", "nayi file aa gayi hai"],
    "new movie is here": ["nayi movie aa gayi hai"],
    "latest update": ["naya update"],
    "good news": ["acchi khabar", "achi news"],
    "hey guys": ["hello doston", "hey guys"],
    "free download": ["free download", "muft download"],
}

_TYPO_DICT = {
    "recieve": "receive", "dwnload": "download", "thier": "their",
    "teh": "the", "adress": "address", "occured": "occurred",
    "seperate": "separate", "definately": "definitely",
    "goverment": "government", "enviroment": "environment",
    "acheive": "achieve", "beleive": "believe", "calender": "calendar",
    "comming": "coming", "dont": "don't", "doesnt": "doesn't",
    "cant": "can't", "wont": "won't", "isnt": "isn't",
    "accomodate": "accommodate", "embarass": "embarrass",
    "publically": "publicly", "occassion": "occasion",
    "neccessary": "necessary", "posession": "possession",
    "prefered": "preferred", "refered": "referred",
    "succesful": "successful", "tommorow": "tomorrow",
    "untill": "until", "wierd": "weird", "writting": "writing",
    "begining": "beginning", "buisness": "business",
    "catagory": "category", "completly": "completely",
    "concious": "conscious", "dissapear": "disappear",
    "existance": "existence", "familar": "familiar",
    "finaly": "finally", "foriegn": "foreign", "fourty": "forty",
    "freind": "friend", "garantee": "guarantee", "grammer": "grammar",
    "happend": "happened", "immediatly": "immediately",
    "independant": "independent", "maintainance": "maintenance",
    "managment": "management", "millenium": "millennium",
    "noticable": "noticeable", "occurence": "occurrence",
    "persistant": "persistent", "personel": "personnel",
    "pronounciation": "pronunciation", "questionaire": "questionnaire",
    "realy": "really", "reccomend": "recommend", "relevent": "relevant",
    "religous": "religious", "remeber": "remember",
    "resistence": "resistance", "resourse": "resource",
    "supercede": "supersede", "suprise": "surprise",
    "tendancy": "tendency", "therefor": "therefore",
    "tounge": "tongue", "truely": "truly",
    "unfortunatly": "unfortunately", "vehical": "vehicle",
    "visable": "visible", "wether": "whether", "yeild": "yield",
}

# ═══════════════════ HELPERS ═══════════════════

def _fix_typos(text):
    if not text:
        return text
    return re.sub(r"\b[A-Za-z]+\b",
                  lambda m: _TYPO_DICT.get(m.group(0).lower(), m.group(0)), text)

def _match_case(original, replacement):
    if not original or not replacement:
        return replacement
    if len(original) == 1:
        return replacement.lower()
    if original.isupper():
        return replacement.upper()
    if original.islower():
        return replacement.lower()
    if original[0].isupper() and original[1:].islower():
        return replacement[0].upper() + replacement[1:].lower()
    return replacement.lower()

def _escape_html(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def _escape_attr(s):
    return (s or "").replace("&", "&amp;").replace('"', "&quot;")

def _local_rewrite_text(text):
    if not text or not text.strip():
        return text
    for phrase, choices in _HINGLISH_PHRASES.items():
        pat = re.compile(re.escape(phrase), re.I)
        text = pat.sub(lambda m: _match_case(m.group(0), random.choice(choices)), text)
    def _repl(m):
        w = m.group(0); lw = w.lower()
        if lw in _HINGLISH_WORDS:
            return _match_case(w, random.choice(_HINGLISH_WORDS[lw]))
        return w
    return re.sub(r"\b[A-Za-z]+\b", _repl, text)

def _rewrite_link_text(link_text):
    """Option B: word-by-word only, case-preserved."""
    if not link_text:
        return link_text
    def _repl(m):
        w = m.group(0); lw = w.lower()
        if lw in _HINGLISH_WORDS:
            return _match_case(w, random.choice(_HINGLISH_WORDS[lw]))
        return w
    result = re.sub(r"\b[A-Za-z]+\b", _repl, link_text)
    return result if result.strip() else link_text

# ═══════════════════ POLLINATIONS API ═══════════════════

async def _pollinations_rewrite(text):
    prompt = (
        "Rewrite the following Telegram post in different words.\n"
        "CRITICAL RULES:\n"
        "1. Keep the SAME language (English -> English).\n"
        "2. Preserve ALL placeholders like __HIDabc123defg__, __URLabc123defg__, "
        "__NUMabc123defg__ EXACTLY as they are — do NOT modify, remove, or reorder them.\n"
        "3. Preserve ALL facts, numbers, names, dates, URLs exactly.\n"
        "4. Change wording, sentence order, and structure.\n"
        "5. Do NOT add hashtags, opinions, or claims.\n"
        "6. Do NOT use HTML entities (no &amp;, &lt;, etc.).\n"
        "7. Return ONLY the rewritten text — no explanation, no quotes, no prefix.\n\n"
        f"Post:\n{text}"
    )
    url = f"https://text.pollinations.ai/{urllib.parse.quote(prompt, safe='')}"
    timeout = aiohttp.ClientTimeout(total=25)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url) as resp:
                if resp.status != 200:
                    return None
                result = (await resp.text()).strip()
                return html_module.unescape(result) if result else None
    except Exception as e:
        LOGS.warning(f"Pollinations failed: {type(e).__name__}: {e}")
        return None

def _verify_pollinations(original, rewritten):
    if not rewritten:
        return False
    orig_phs = re.findall(r"__[A-Z]+[0-9a-f]{10}__", original)
    rew_phs = re.findall(r"__[A-Z]+[0-9a-f]{10}__", rewritten)
    if orig_phs != rew_phs:  # order + content must match
        return False
    if len(rewritten) < len(original) * 0.4:
        return False
    if len(rewritten) > len(original) * 3:
        return False
    return True

async def _rewrite_chain(text_with_ph):
    try:
        result = await _pollinations_rewrite(text_with_ph)
        if result and _verify_pollinations(text_with_ph, result):
            return result, "pollinations"
    except Exception as e:
        LOGS.warning(f"Pollinations chain error: {e}")
    parts = re.split(r"(__[A-Z]+[0-9a-f]{10}__)", text_with_ph)
    out = []
    for part in parts:
        if re.match(r"__[A-Z]+[0-9a-f]{10}__", part):
            out.append(part)
        else:
            seg = part
            if _typo_enabled():
                seg = _fix_typos(seg)
            seg = _local_rewrite_text(seg)
            out.append(seg)
    return "".join(out), "local"

# ═══════════════════ PLACEHOLDERS ═══════════════════

def _extract_hidden_links(source):
    text = source.message or ""
    result = []
    for e in source.entities or []:
        if isinstance(e, MessageEntityTextUrl):
            result.append({
                "offset": e.offset, "length": e.length,
                "url": e.url, "text": text[e.offset:e.offset+e.length],
            })
    return result

def _replace_hidden_links_positional(text, hidden_links):
    sorted_links = sorted(hidden_links, key=lambda x: x["offset"], reverse=True)
    placeholders = {}
    for link in sorted_links:
        ph = f"__HID{uuid.uuid4().hex[:10]}__"
        start = link["offset"]
        end = start + link["length"]
        text = text[:start] + ph + text[end:]
        placeholders[ph] = link
    return text, placeholders

def _replace_plain_urls(text):
    url_map = {}
    result = []
    last_pos = 0
    for match in re.finditer(r"https?://[^\s<>()]+", text):
        url = match.group(0)
        stripped = url.rstrip(".,;:!?)]}")
        if not stripped.startswith(("http://", "https://")):
            continue
        trailing = url[len(stripped):]
        ph = f"__URL{uuid.uuid4().hex[:10]}__"
        url_map[ph] = stripped
        result.append(text[last_pos:match.start()])
        result.append(ph)
        if trailing:
            result.append(trailing)
        last_pos = match.end()
    result.append(text[last_pos:])
    return "".join(result), url_map

def _replace_numbers(text):
    num_map = {}
    result = []
    last_pos = 0
    for match in re.finditer(r"\b\d+\b", text):
        num = match.group(0)
        ph = f"__NUM{uuid.uuid4().hex[:10]}__"
        num_map[ph] = num
        result.append(text[last_pos:match.start()])
        result.append(ph)
        last_pos = match.end()
    result.append(text[last_pos:])
    return "".join(result), num_map

def _restore_placeholders(text, hidden_map, url_map, num_map):
    all_phs = list(hidden_map.keys()) + list(url_map.keys()) + list(num_map.keys())
    if not all_phs:
        return _escape_html(text)
    pattern = "(" + "|".join(re.escape(ph) for ph in all_phs) + ")"
    parts = re.split(pattern, text)
    result = []
    for part in parts:
        if part in hidden_map:
            link = hidden_map[part]
            result.append(
                f'<a href="{_escape_attr(link["url"])}">'
                f'{_escape_html(link.get("rewritten") or link["text"])}</a>'
            )
        elif part in url_map:
            result.append(_escape_html(url_map[part]))
        elif part in num_map:
            result.append(num_map[part])
        else:
            result.append(_escape_html(html_module.unescape(part)))
    return "".join(result)

# ═══════════════════ BUTTONS ═══════════════════

_EMOJI_MAP = [
    (r"download|file|grab|get", "📥"),
    (r"watch|video|trailer|preview|see|look", "🎬"),
    (r"join|channel|group|community|subscribe", "📢"),
    (r"buy|shop|order|purchase", "🛒"),
    (r"read|blog|article", "📖"),
    (r"music|song|audio", "🎵"),
    (r"contact|support|help", "📞"),
]

def _emoji_for(text):
    low = (text or "").lower()
    for pat, emo in _EMOJI_MAP:
        if re.search(pat, low):
            return emo
    return "🔗"

def _build_buttons(hidden_map, url_map):
    if not _button_enabled():
        return None
    rows = []
    for link in hidden_map.values():
        url = link["url"]
        if not url.startswith(("http://", "https://")):
            continue
        label = link.get("rewritten") or link["text"]
        label = (label or "").strip()[:64] or "link"
        if _emoji_enabled():
            label = f"{_emoji_for(link['text'])} {label}"
        rows.append([Button.url(label, url)])
    for url in url_map.values():
        if not url.startswith(("http://", "https://")):
            continue
        try:
            label = urllib.parse.urlparse(url).netloc or "link"
        except Exception:
            label = "link"
        label = label.strip()[:64] or "link"
        if _emoji_enabled():
            label = f"{_emoji_for(url)} {label}"
        rows.append([Button.url(label, url)])
    return rows or None

# ═══════════════════ CONTENT PREP ═══════════════════

async def _prepare_content(source):
    original_text = source.message or ""
    hidden_links = _extract_hidden_links(source)
    for link in hidden_links:
        link["rewritten"] = _rewrite_link_text(link["text"])
    text_with_ph, hidden_map = _replace_hidden_links_positional(original_text, hidden_links)
    text_with_ph, url_map = _replace_plain_urls(text_with_ph)
    text_with_ph, num_map = _replace_numbers(text_with_ph)
    rewritten_text, _ = await _rewrite_chain(text_with_ph)
    final_text = _restore_placeholders(rewritten_text, hidden_map, url_map, num_map)
    buttons = _build_buttons(hidden_map, url_map)
    return final_text, buttons

# ═══════════════════ FOLDERS / TARGETS ═══════════════════

async def _get_folder_filters():
    res = await catub(functions.messages.GetDialogFiltersRequest())
    if isinstance(res, (list, tuple)):
        return list(res)
    return list(getattr(res, "filters", None) or [])

async def _folder_channels(fid):
    filters = await _get_folder_filters()
    chosen = next((f for f in filters if getattr(f, "id", None) == int(fid)), None)
    if not chosen:
        raise ValueError("Folder not found.")
    included = list(getattr(chosen, "include_peers", []) or [])
    excluded = list(getattr(chosen, "exclude_peers", []) or [])
    ex_ids = set()
    for p in excluded:
        try:
            e = await catub.get_entity(p)
            ex_ids.add(int(e.id))
        except Exception:
            pass
    out = []
    for p in included:
        try:
            e = await catub.get_entity(p)
            if isinstance(e, Channel) and int(e.id) not in ex_ids:
                out.append({
                    "id": int(e.id), "access_hash": int(e.access_hash),
                    "title": getattr(e, "title", str(e.id)),
                    "username": getattr(e, "username", None),
                })
        except Exception:
            continue
    return out

async def _active_targets():
    fid = _folder_id()
    if fid is None:
        return _targets()
    fids = fid if isinstance(fid, list) else [fid]
    combined, seen = [], set()
    for f in fids:
        try:
            for t in await _folder_channels(f):
                k = str(t["id"])
                if k not in seen:
                    seen.add(k); combined.append(t)
        except Exception:
            continue
    return combined

async def _resolve_target(item):
    try:
        peer = types.InputPeerChannel(
            channel_id=int(item["id"]),
            access_hash=int(item["access_hash"]),
        )
        return await catub.get_entity(peer)
    except Exception:
        return None

async def _can_post(entity):
    try:
        me = await catub.get_me()
        if getattr(entity, "creator", False):
            return True
        if getattr(entity, "admin_rights", None) and getattr(entity.admin_rights, "post_messages", False):
            return True
        try:
            perms = await catub.get_permissions(entity, me)
            if getattr(perms, "is_admin", False):
                r = getattr(perms, "admin_rights", None)
                if r and getattr(r, "post_messages", False):
                    return True
            if getattr(perms, "send_messages", False):
                return True
        except Exception:
            pass
    except Exception:
        pass
    return False

def _excluded_ids():
    return {str(x.get("id")) for x in _excluded() if x.get("id") is not None}

# ═══════════════════ DELIVERY ═══════════════════

async def _send_fresh(entity, source, text, buttons):
    has_file = bool(getattr(source, "document", None) or getattr(source, "photo", None))
    if has_file:
        try:
            await catub.send_file(
                entity, source.media,
                caption=text or "",
                parse_mode="html",
                buttons=buttons,
            )
            return
        except Exception as e:
            LOGS.warning(f"send_file failed: {type(e).__name__}: {e}")
    if text:
        await catub.send_message(
            entity, text, parse_mode="html",
            link_preview=False, buttons=buttons
        )

async def _deliver_to_targets(source, targets, excluded, forward_mode, lo, hi):
    success = 0
    failed = 0
    for item in targets:
        cid = str(item.get("id"))
        if cid in excluded:
            continue
        entity = await _resolve_target(item)
        if not entity:
            continue
        if not await _can_post(entity):
            continue  # Silent skip (no failed log)

        if forward_mode:
            try:
                await catub.forward_messages(entity, source)
                success += 1
            except FloodWaitError as e:
                await asyncio.sleep(e.seconds + 1)
                try:
                    await catub.forward_messages(entity, source)
                    success += 1
                except Exception as ex:
                    LOGS.warning(f"FW retry failed: {ex}")
                    failed += 1
            except Exception as e:
                LOGS.warning(f"FW failed: {e}")
                failed += 1
            if hi:
                await asyncio.sleep(random.randint(lo, hi))
            continue

        try:
            final_text, buttons = await _prepare_content(source)
        except Exception as e:
            LOGS.warning(f"Prepare failed: {e}")
            failed += 1
            continue

        try:
            await _send_fresh(entity, source, final_text, buttons)
            success += 1
        except FloodWaitError as e:
            await asyncio.sleep(e.seconds + 1)
            try:
                await _send_fresh(entity, source, final_text, buttons)
                success += 1
            except Exception as ex:
                LOGS.warning(f"Retry failed: {ex}")
                failed += 1
        except Exception as e:
            LOGS.warning(f"Send failed: {e}")
            failed += 1

        if hi:
            await asyncio.sleep(random.randint(lo, hi))

    return success, failed

async def _fetch_from_link(url):
    try:
        m = re.search(r"/c/(\d+)/(\d+)", url)
        if m:
            peer = types.InputPeerChannel(int(m.group(1)), 0)
            return await catub.get_messages(peer, ids=int(m.group(2)))
        parts = url.rstrip("/").split("/")
        chat = parts[-2]
        mid = int(parts[-1])
        return await catub.get_messages(chat, ids=mid)
    except Exception as e:
        LOGS.warning(f"Fetch link failed: {e}")
        return None

def _maybe_queue(src):
    active = [s for s in _schedules() if not s.get("stopped")]
    if not active:
        return
    queue = _queue()
    cid = int(src.chat_id)
    mid = int(src.id)
    if any(x.get("chat_id") == cid and x.get("message_id") == mid for x in queue):
        return
    queue.append({"chat_id": cid, "message_id": mid})
    _save_queue(queue)

# ═══════════════════ SCHEDULER ═══════════════════

def _parse_hhmm(s):
    m = re.match(r"^(\d{1,2}):(\d{2})$", s.strip())
    if not m:
        raise ValueError(f"Invalid time: {s}")
    h, mi = int(m.group(1)), int(m.group(2))
    if h > 23 or mi > 59:
        raise ValueError(f"Invalid time: {s}")
    return h * 60 + mi

def _parse_time_windows(s):
    out = []
    for part in s.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            start, end = _parse_hhmm(a), _parse_hhmm(b)
            if start >= end:
                raise ValueError(f"Invalid window: {part}")
            out.append((start, end))
        else:
            out.append((_parse_hhmm(part), None))
    if not out:
        raise ValueError("No times provided.")
    return out

def _min_to_str(m):
    return f"{m//60:02d}:{m%60:02d}"

def _parse_expire(v):
    if not v:
        return None
    v = v.strip().lower()
    if v.endswith("h"):
        return datetime.timedelta(hours=int(v[:-1]))
    return datetime.timedelta(days=int(v))

def _ensure_scheduler():
    global SCHEDULER_TASK
    if SCHEDULER_TASK is None or SCHEDULER_TASK.done():
        try:
            SCHEDULER_TASK = catub.loop.create_task(_scheduler_loop())
        except Exception:
            try:
                SCHEDULER_TASK = asyncio.create_task(_scheduler_loop())
            except Exception as e:
                LOGS.warning(f"Scheduler create failed: {e}")
                SCHEDULER_TASK = None

async def _scheduler_loop():
    while True:
        try:
            await _scheduler_tick()
        except Exception as e:
            LOGS.exception(f"Scheduler error: {e}")
        await asyncio.sleep(30)

async def _scheduler_tick():
    now = datetime.datetime.now(TZ)
    now_min = now.hour * 60 + now.minute
    today = now.date().isoformat()
    schedules = _schedules()
    changed = False

    for sch in schedules:
        if not isinstance(sch, dict) or sch.get("stopped"):
            continue
        created_iso = sch.get("created")
        expire_sec = sch.get("expire")
        if expire_sec and created_iso:
            try:
                created_dt = datetime.datetime.fromisoformat(created_iso)
                if now >= created_dt + datetime.timedelta(seconds=expire_sec):
                    sch["stopped"] = True
                    changed = True
                    continue
            except (ValueError, TypeError):
                sch["stopped"] = True
                changed = True
                continue

        last_fired = sch.get("last_fired")
        if not isinstance(last_fired, dict):
            last_fired = {}
        today_fired = set(last_fired.get(today, []))
        windows = sch.get("windows", [])
        if not isinstance(windows, list):
            continue

        for idx, window in enumerate(windows):
            if not isinstance(window, (list, tuple)) or len(window) != 2:
                continue
            start, end = window
            if not isinstance(start, int):
                continue
            if idx in today_fired:
                continue

            fire = False
            if end is None:
                if now_min == start:
                    fire = True
            else:
                if start <= now_min <= end:
                    remaining = end - now_min + 1
                    if random.random() < 1.0 / remaining:
                        fire = True

            if fire:
                try:
                    await _run_schedule_once(sch)
                except Exception as e:
                    LOGS.exception(f"Schedule run error: {e}")
                today_fired.add(idx)
                changed = True

        if today_fired:
            last_fired[today] = sorted(today_fired)
            cutoff = (now - datetime.timedelta(days=7)).date().isoformat()
            last_fired = {d: v for d, v in last_fired.items() if d >= cutoff}
            sch["last_fired"] = last_fired

    if changed:
        _save_schedules(schedules)

async def _run_schedule_once(sch):
    queue = _queue()
    if not queue:
        return
    targets = await _active_targets()
    if not targets:
        return
    excluded = _excluded_ids()
    forward_mode = _forward_enabled()
    lo, hi = _delay()
    for item in queue:
        try:
            src = await catub.get_messages(
                int(item["chat_id"]), ids=int(item["message_id"])
            )
            if not src:
                continue
            await _deliver_to_targets(src, targets, excluded, forward_mode, lo, hi)
        except Exception as e:
            LOGS.warning(f"Scheduled send failed: {e}")

# ═══════════════════ COMMANDS ═══════════════════

@catub.cat_cmd(
    pattern="rp$",
    command=("rp", plugin_category),
    info={"header": "Repost", "usage": "{tr}rp | {tr}rp <link>"},
)
async def repost_cmd(event):
    parts = (event.raw_text or "").split(maxsplit=1)
    arg = parts[1].strip() if len(parts) > 1 else ""

    if arg and re.match(r"^https?://t\.me/", arg, re.I):
        source = await _fetch_from_link(arg)
        if not source:
            return await edit_or_reply(event, "Could not fetch the linked message.")
    else:
        if event.is_reply:
            source = await event.get_reply_message()
        else:
            return await edit_or_reply(event, "Reply to a post with .rp, or use .rp <link>.")
        if not source:
            return await edit_or_reply(event, "Could not read the replied message.")

    _maybe_queue(source)

    targets = await _active_targets()
    if not targets:
        return await edit_or_reply(
            event,
            "No targets configured.\n"
            "Use .repostadd (reply to a channel post) or .repostfolders + .reposttarget.",
        )

    excluded = _excluded_ids()
    forward_mode = _forward_enabled()
    lo, hi = _delay()
    success, failed = await _deliver_to_targets(source, targets, excluded, forward_mode, lo, hi)

    lines = ["**REPOST RESULT**", f"Success: {success}"]
    if failed:
        lines.append(f"Failed: {failed}")
    await edit_or_reply(event, "\n".join(lines))


HELP_TEXT = (
    "📖 **REPOST HELP**\n"
    "━━━━━━━━━━━━━━━━━━━━\n\n"
    "🔹 **BASIC**\n"
    "• `.rp` — reply to a post to repost\n"
    "• `.rp <link>` — repost from a channel link (public/private)\n\n"
    "🔹 **TARGETS**\n"
    "• `.repostfolders` — list folders\n"
    "• `.reposttarget <id>` — select folder(s)\n"
    "• `.reposttarget off` — disable folder targeting\n"
    "• `.repostadd` — add channel (reply to its post)\n"
    "• `.repostremove <id> [...]` — remove target(s)\n"
    "• `.repostlist` — list targets\n\n"
    "🔹 **EXCLUDE**\n"
    "• `.repostexclude add <id|@user> [...]` — exclude\n"
    "• `.repostexclude remove <id|@user> [...]` — un-exclude\n"
    "• `.repostexclude list` — show excluded\n"
    "• `.repostexclude clear` — remove all\n"
    "• `.repostexclude status` — stats\n\n"
    "🔹 **SCHEDULE**\n"
    "• `.repostschedule add 09:00,12:00-12:05 [1|265|1h]`\n"
    "   Times: fixed (09:00) or window (09:00-09:05)\n"
    "   Expire: 1 (days), 265 (days), 1h (hours), or omit\n"
    "• `.repostschedule list` — show schedules\n"
    "• `.repostschedule off [id]` — stop schedule(s)\n"
    "• `.repostschedule clear` — remove all\n"
    "• `.repostqueue` — show queued posts\n"
    "• `.repostqueue clear` — clear queue\n\n"
    "🔹 **SETTINGS**\n"
    "• `.repostdelay <min> <max>` — random delay (seconds)\n"
    "• `.repostdelay off` — disable delay\n"
    "• `.repostbutton on|off` — dynamic buttons\n"
    "• `.repostemoji on|off` — button emojis\n"
    "• `.reposttypo on|off` — typo fix\n"
    "• `.repostforward on|off` — forward tag (default OFF)\n"
    "• `.repoststatus` — show all settings"
)

@catub.cat_cmd(
    pattern="reposthelp$",
    command=("reposthelp", plugin_category),
    info={"header": "Help", "usage": "{tr}reposthelp"},
)
async def repost_help(event):
    await edit_or_reply(event, HELP_TEXT)

@catub.cat_cmd(
    pattern="repostfolders$",
    command=("repostfolders", plugin_category),
    info={"header": "List folders", "usage": "{tr}repostfolders"},
)
async def repost_folders(event):
    try:
        filters = await _get_folder_filters()
    except Exception as e:
        return await edit_or_reply(event, f"Folder read failed: {e}")
    lines, n = ["**TELEGRAM FOLDERS**"], 0
    for f in filters:
        fid = getattr(f, "id", None)
        if fid is None:
            continue
        title = getattr(f, "title", None) or "Untitled"
        title_text = getattr(title, "text", None) or str(title)
        lines.append(f"\n• {title_text} — ID: `{fid}`")
        n += 1
    if not n:
        lines.append("\nNo folders found.")
    else:
        lines.append("\n`.reposttarget 2` or `.reposttarget 2,3`")
    await edit_or_reply(event, "\n".join(lines))

@catub.cat_cmd(
    pattern=r"reposttarget(?:\s+(\S+))?$",
    command=("reposttarget", plugin_category),
    info={"header": "Select folder", "usage": "{tr}reposttarget <id|off>"},
)
async def repost_target(event):
    v = event.pattern_match.group(1)
    if not v:
        cur = _folder_id()
        return await edit_or_reply(event, "Selected folder: " + (str(cur) if cur is not None else "OFF"))
    if v.lower() == "off":
        _save("FOLDER_ID", None)
        return await edit_or_reply(event, "Folder targeting disabled.")
    try:
        fids = []
        for p in v.split(","):
            p = p.strip()
            if not p.isdigit():
                raise ValueError("Use .reposttarget 2 or .reposttarget 2,3")
            if int(p) not in fids:
                fids.append(int(p))
        counts = [(f, len(await _folder_channels(f))) for f in fids]
        _save("FOLDER_ID", fids[0] if len(fids) == 1 else fids)
        summary = "\n".join(f"Folder {f}: {c} channels" for f, c in counts)
        await edit_or_reply(event, f"Selected: {', '.join(map(str, fids))}\n{summary}")
    except Exception as e:
        await edit_or_reply(event, f"Error: {e}")

@catub.cat_cmd(
    pattern="repostadd$",
    command=("repostadd", plugin_category),
    info={"header": "Add target", "usage": "{tr}repostadd (reply)"},
)
async def repost_add(event):
    if not event.is_reply:
        return await edit_or_reply(event, "Reply to a channel post.")
    src = await event.get_reply_message()
    try:
        ent = await catub.get_entity(src.peer_id)
        if not isinstance(ent, Channel):
            return await edit_or_reply(event, "Not a channel post.")
        item = {
            "id": int(ent.id), "access_hash": int(ent.access_hash),
            "title": ent.title, "username": getattr(ent, "username", None),
        }
        items = _targets(); items.append(item); _save_targets(items)
        await edit_or_reply(event, f"Saved: {ent.title}")
    except Exception as e:
        await edit_or_reply(event, f"Failed: {type(e).__name__}")

@catub.cat_cmd(
    pattern=r"repostremove\s+(.+)$",
    command=("repostremove", plugin_category),
    info={"header": "Remove target", "usage": "{tr}repostremove <id>..."},
)
async def repost_remove(event):
    items = event.pattern_match.group(1).replace(",", " ").split()
    if not items:
        return await edit_or_reply(event, "Provide IDs.")
    targets = _targets()
    removed, missing = [], []
    for item in items:
        val = item.strip().lstrip("@").lower()
        keep, found = [], False
        for t in targets:
            if str(t.get("id")) == val or str(t.get("username") or "").lower() == val:
                removed.append(t.get("title", val)); found = True
            else:
                keep.append(t)
        targets = keep
        if not found:
            missing.append(val)
    _save_targets(targets)
    msg = f"✅ Removed: {len(removed)}"
    if missing:
        msg += f"\n⚠️ Not found: {', '.join(missing[:10])}"
    await edit_or_reply(event, msg)

@catub.cat_cmd(
    pattern="repostlist$",
    command=("repostlist", plugin_category),
    info={"header": "List targets", "usage": "{tr}repostlist"},
)
async def repost_list(event):
    items = await _active_targets()
    if not items:
        return await edit_or_reply(event, "No targets.")
    lines = ["**REPOST TARGETS**"]
    for t in items:
        name = t.get("title", str(t.get("id")))
        un = f" @{t['username']}" if t.get("username") else ""
        lines.append(f"• {name}{un} — `{t['id']}`")
    await edit_or_reply(event, "\n".join(lines))

async def _resolve_item(value):
    val = value.strip()
    if re.match(r"^-?\d+$", val):
        cid = int(val)
        try:
            ent = await catub.get_entity(cid)
            return {"id": int(ent.id), "title": getattr(ent, "title", str(cid)),
                    "username": getattr(ent, "username", None)}
        except Exception:
            return {"id": cid, "title": "Unknown", "username": None}
    try:
        ent = await catub.get_entity(val.lstrip("@"))
        if not isinstance(ent, (Channel, Chat)):
            return None
        return {"id": int(ent.id), "title": getattr(ent, "title", str(ent.id)),
                "username": getattr(ent, "username", None)}
    except Exception:
        return None

@catub.cat_cmd(
    pattern=r"repostexclude add\s+(.+)$",
    command=("repostexclude", plugin_category),
    info={"header": "Exclude", "usage": "{tr}repostexclude add <id|@u>..."},
)
async def repost_exclude_add(event):
    items = event.pattern_match.group(1).replace(",", " ").split()
    current = _excluded()
    cur_ids = {str(x.get("id")) for x in current}
    added, failed, dup = [], [], []
    for it in items:
        info = await _resolve_item(it)
        if not info:
            failed.append(it); continue
        if str(info["id"]) in cur_ids:
            dup.append(info.get("title", it)); continue
        current.append(info); cur_ids.add(str(info["id"])); added.append(info)
    _save_excluded(current)
    lines = [f"✅ Added: {len(added)}"]
    for a in added:
        un = f" (@{a['username']})" if a.get("username") else ""
        lines.append(f"  • {a['id']} → \"{a['title']}\"{un}")
    if dup: lines.append(f"Already: {len(dup)}")
    if failed: lines.append(f"⚠️ Failed: {', '.join(failed[:5])}")
    lines.append(f"Total: {len(current)}")
    await edit_or_reply(event, "\n".join(lines))

@catub.cat_cmd(
    pattern=r"repostexclude remove\s+(.+)$",
    command=("repostexclude", plugin_category),
    info={"header": "Un-exclude", "usage": "{tr}repostexclude remove <id|@u>..."},
)
async def repost_exclude_remove(event):
    items = event.pattern_match.group(1).replace(",", " ").split()
    current = _excluded()
    removed, missing = [], []
    for it in items:
        val = it.strip().lstrip("@").lower()
        keep, found = [], False
        for x in current:
            if str(x.get("id")) == val or str(x.get("username") or "").lower() == val:
                removed.append(x.get("title", val)); found = True
            else:
                keep.append(x)
        current = keep
        if not found:
            missing.append(val)
    _save_excluded(current)
    lines = [f"✅ Removed: {len(removed)}"]
    if missing: lines.append(f"⚠️ Not found: {', '.join(missing[:10])}")
    lines.append(f"Remaining: {len(current)}")
    await edit_or_reply(event, "\n".join(lines))

@catub.cat_cmd(
    pattern="repostexclude list$",
    command=("repostexclude", plugin_category),
    info={"header": "List excluded", "usage": "{tr}repostexclude list"},
)
async def repost_exclude_list(event):
    items = _excluded()
    if not items:
        return await edit_or_reply(event, "No excluded.")
    lines = ["📋 **EXCLUDED CHANNELS**"]
    for i, x in enumerate(items, 1):
        cid, title = x.get("id"), x.get("title", "Unknown")
        un = x.get("username")
        lines.append(f"{i}. `{cid}` — \"{title}\"" + (f" (@{un})" if un else ""))
    lines.append(f"\nTotal: {len(items)}")
    await edit_or_reply(event, "\n".join(lines))

@catub.cat_cmd(
    pattern="repostexclude clear$",
    command=("repostexclude", plugin_category),
    info={"header": "Clear excluded", "usage": "{tr}repostexclude clear"},
)
async def repost_exclude_clear(event):
    n = len(_excluded())
    _save_excluded([])
    await edit_or_reply(event, f"🗑️ Cleared {n}.")

@catub.cat_cmd(
    pattern="repostexclude status$",
    command=("repostexclude", plugin_category),
    info={"header": "Excluded stats", "usage": "{tr}repostexclude status"},
)
async def repost_exclude_status(event):
    items = _excluded()
    pub = sum(1 for x in items if x.get("username"))
    await edit_or_reply(
        event,
        f"📊 **EXCLUDE STATUS**\nTotal: {len(items)}\n"
        f"Public: {pub}\nPrivate: {len(items)-pub}",
    )

@catub.cat_cmd(
    pattern=r"repostschedule add\s+(.+)$",
    command=("repostschedule", plugin_category),
    info={"header": "Add schedule", "usage": "{tr}repostschedule add <times> [expire]"},
)
async def repost_schedule_add(event):
    raw = event.pattern_match.group(1).strip()
    parts = raw.rsplit(None, 1)
    if len(parts) == 2 and (parts[1].endswith("h") or parts[1].isdigit()):
        time_part, expire_part = parts[0], parts[1]
    else:
        time_part, expire_part = raw, None
    try:
        windows = _parse_time_windows(time_part)
        expire = _parse_expire(expire_part)
    except ValueError as e:
        return await edit_or_reply(event, str(e))
    schedules = _schedules()
    schedules.append({
        "uuid": uuid.uuid4().hex,
        "windows": [[s, e] for s, e in windows],
        "expire": expire.total_seconds() if expire else None,
        "created": datetime.datetime.now(TZ).isoformat(),
        "stopped": False,
        "last_fired": {},
    })
    _save_schedules(schedules)
    _ensure_scheduler()
    if event.is_reply:
        try:
            src = await event.get_reply_message()
            if src:
                _maybe_queue(src)
        except Exception:
            pass
    desc = ", ".join(
        _min_to_str(s) + (f"-{_min_to_str(e)}" if e is not None else "")
        for s, e in windows
    )
    exp = f" (expires in {expire_part})" if expire_part else ""
    await edit_or_reply(event, f"✅ Schedule added.\nTimes: {desc}{exp}")

@catub.cat_cmd(
    pattern="repostschedule list$",
    command=("repostschedule", plugin_category),
    info={"header": "List schedules", "usage": "{tr}repostschedule list"},
)
async def repost_schedule_list(event):
    schedules = _schedules()
    if not schedules:
        return await edit_or_reply(event, "No schedules.")
    lines = ["📅 **SCHEDULE LIST**"]
    now = datetime.datetime.now(TZ)
    for i, sch in enumerate(schedules, 1):
        windows = sch.get("windows", [])
        times = ", ".join(
            _min_to_str(s) + (f"-{_min_to_str(e)}" if e is not None else "")
            for s, e in windows if isinstance(s, int)
        )
        created_iso = sch.get("created")
        expire = sch.get("expire")
        status = "✅ Active"
        if sch.get("stopped"):
            status = "⏹ Stopped"
        elif expire and created_iso:
            try:
                created_dt = datetime.datetime.fromisoformat(created_iso)
                rem = (created_dt + datetime.timedelta(seconds=expire)) - now
                status = f"✅ {rem}" if rem.total_seconds() > 0 else "❌ Expired"
            except (ValueError, TypeError):
                status = "⚠️ Invalid"
        else:
            status = "✅ Unlimited"
        lines.append(f"\n{i}. {times}\n   {status}")
    await edit_or_reply(event, "\n".join(lines))

@catub.cat_cmd(
    pattern=r"repostschedule off(?:\s+(\d+))?$",
    command=("repostschedule", plugin_category),
    info={"header": "Stop schedule", "usage": "{tr}repostschedule off [id]"},
)
async def repost_schedule_off(event):
    idx = event.pattern_match.group(1)
    schedules = _schedules()
    if not schedules:
        return await edit_or_reply(event, "No schedules.")
    if idx:
        try:
            i = int(idx) - 1
            if 0 <= i < len(schedules):
                schedules[i]["stopped"] = True
                _save_schedules(schedules)
                return await edit_or_reply(event, f"⏹ #{idx} stopped.")
        except ValueError:
            pass
    for sch in schedules:
        sch["stopped"] = True
    _save_schedules(schedules)
    await edit_or_reply(event, "⏹ All stopped.")

@catub.cat_cmd(
    pattern="repostschedule clear$",
    command=("repostschedule", plugin_category),
    info={"header": "Clear schedules", "usage": "{tr}repostschedule clear"},
)
async def repost_schedule_clear(event):
    _save_schedules([])
    await edit_or_reply(event, "🗑️ Cleared.")

@catub.cat_cmd(
    pattern="repostqueue$",
    command=("repostqueue", plugin_category),
    info={"header": "Show queue", "usage": "{tr}repostqueue"},
)
async def repost_queue(event):
    items = _queue()
    if not items:
        return await edit_or_reply(event, "Queue empty.")
    lines = ["**QUEUE**"]
    for i, x in enumerate(items, 1):
        lines.append(f"{i}. Chat `{x['chat_id']}` / Msg `{x['message_id']}`")
    await edit_or_reply(event, "\n".join(lines))

@catub.cat_cmd(
    pattern="repostqueue clear$",
    command=("repostqueue", plugin_category),
    info={"header": "Clear queue", "usage": "{tr}repostqueue clear"},
)
async def repost_queue_clear(event):
    _save_queue([])
    await edit_or_reply(event, "Queue cleared.")

@catub.cat_cmd(
    pattern=r"repostdelay(?:\s+(.+))?$",
    command=("repostdelay", plugin_category),
    info={"header": "Delay", "usage": "{tr}repostdelay <min> <max>|off"},
)
async def repost_delay(event):
    raw = event.pattern_match.group(1)
    if not raw:
        lo, hi = _delay()
        return await edit_or_reply(event, f"Current: {lo}-{hi}s")
    if raw.strip().lower() == "off":
        _save("DELAY", [0, 0])
        return await edit_or_reply(event, "Disabled.")
    m = re.match(r"^(\d+)\s+(\d+)$", raw.strip())
    if not m:
        return await edit_or_reply(event, "Usage: .repostdelay 2 8 | off")
    lo, hi = int(m.group(1)), int(m.group(2))
    if hi < lo or hi > 3600:
        return await edit_or_reply(event, "Invalid range.")
    _save("DELAY", [lo, hi])
    await edit_or_reply(event, f"Delay set: {lo}-{hi}s.")

@catub.cat_cmd(
    pattern=r"repostbutton(?:\s+(\S+))?$",
    command=("repostbutton", plugin_category),
    info={"header": "Buttons", "usage": "{tr}repostbutton on|off|status"},
)
async def repost_button(event):
    arg = (event.pattern_match.group(1) or "").lower()
    if arg == "on":
        addgvar(PREFIX + "BUTTON", "true")
        return await edit_or_reply(event, "✅ Buttons ON.")
    if arg == "off":
        delgvar(PREFIX + "BUTTON")
        return await edit_or_reply(event, "🚫 Buttons OFF.")
    st = "ON" if _button_enabled() else "OFF"
    em = "ON" if _emoji_enabled() else "OFF"
    await edit_or_reply(event, f"Button: `{st}` | Emoji: `{em}`")

@catub.cat_cmd(
    pattern=r"repostemoji(?:\s+(\S+))?$",
    command=("repostemoji", plugin_category),
    info={"header": "Emoji", "usage": "{tr}repostemoji on|off"},
)
async def repost_emoji(event):
    arg = (event.pattern_match.group(1) or "").lower()
    if arg == "on":
        addgvar(PREFIX + "EMOJI", "true")
        return await edit_or_reply(event, "✅ Emoji ON.")
    if arg == "off":
        delgvar(PREFIX + "EMOJI")
        return await edit_or_reply(event, "🚫 Emoji OFF.")
    await edit_or_reply(event, "Usage: on|off")

@catub.cat_cmd(
    pattern=r"reposttypo(?:\s+(\S+))?$",
    command=("reposttypo", plugin_category),
    info={"header": "Typo fix", "usage": "{tr}reposttypo on|off"},
)
async def repost_typo(event):
    arg = (event.pattern_match.group(1) or "").lower()
    if arg == "on":
        addgvar(PREFIX + "TYPO", "true")
        return await edit_or_reply(event, "✅ Typo fix ON.")
    if arg == "off":
        delgvar(PREFIX + "TYPO")
        return await edit_or_reply(event, "🚫 Typo fix OFF.")
    await edit_or_reply(event, "Usage: on|off")

@catub.cat_cmd(
    pattern=r"repostforward(?:\s+(\S+))?$",
    command=("repostforward", plugin_category),
    info={"header": "Forward tag", "usage": "{tr}repostforward on|off|status"},
)
async def repost_forward(event):
    arg = (event.pattern_match.group(1) or "").lower()
    if arg == "on":
        addgvar(PREFIX + "FORWARD", "true")
        return await edit_or_reply(event, "✅ Forward tag ON (repost as forward).")
    if arg == "off":
        delgvar(PREFIX + "FORWARD")
        return await edit_or_reply(event, "🚫 Forward tag OFF (rewrite as fresh content).")
    st = "ON" if _forward_enabled() else "OFF"
    await edit_or_reply(event, f"Forward tag: `{st}`")

@catub.cat_cmd(
    pattern="repoststatus$",
    command=("repoststatus", plugin_category),
    info={"header": "Status", "usage": "{tr}repoststatus"},
)
async def repost_status(event):
    lo, hi = _delay()
    folder = _folder_id()
    try:
        tcount = len(await _active_targets())
    except Exception:
        tcount = 0
    _ensure_scheduler()
    lines = [
        "📊 **REPOST STATUS**",
        "━━━━━━━━━━━━━━━━━━",
        f"Mode: {'Folder(s) '+str(folder) if folder is not None else 'Saved targets'}",
        f"Targets: {tcount}",
        f"Excluded: {len(_excluded())}",
        f"Delay: {lo}-{hi}s",
        f"Schedules: {len(_schedules())}",
        f"Queue: {len(_queue())}",
        "",
        "⚙️ **FEATURES**",
        f"Buttons: {'ON' if _button_enabled() else 'OFF'}",
        f"Emoji: {'ON' if _emoji_enabled() else 'OFF'}",
        f"Typo fix: {'ON' if _typo_enabled() else 'OFF'}",
        f"Forward tag: {'ON' if _forward_enabled() else 'OFF'}",
        "",
        "🔌 **APIs**",
        "• Pollinations: ✅ (Key-less, primary)",
        "• Local Dictionary: ✅ (offline fallback)",
    ]
    await edit_or_reply(event, "\n".join(lines))

# ═══════════════════ AUTO-START ═══════════════════
try:
    _ensure_scheduler()
except Exception as e:
    LOGS.warning(f"Scheduler auto-start failed: {e}")
