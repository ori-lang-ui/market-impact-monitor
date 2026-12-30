import os
import re
import json
import hashlib
import time
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlparse, urlsplit, urlunsplit, parse_qsl, urlencode
from difflib import SequenceMatcher

import requests
import feedparser
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((Path(__file__).with_name("config.json")).read_text())
SETTINGS = json.loads((Path(__file__).with_name("settings.json")).read_text())
DATA_PATH = ROOT / "web" / "data.json"
USER_AGENT = os.getenv("SEC_USER_AGENT", "MarketImpactMonitor contact admin@example.com")
TIMEOUT = 25
NOW = datetime.now(timezone.utc)

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "MarketImpactMonitor/2.0 (+research dashboard)"})
retry = Retry(total=3, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504], allowed_methods=["GET"])
SESSION.mount("https://", HTTPAdapter(max_retries=retry))

# These are transparent screening rules, not a statistical price-impact model.
SIGNALS = {
    "geopolitical_or_export_control": {
        "weight": 42,
        "terms": ["export control", "export restriction", "export ban", "entity list", "sanctions", "sanctioned", "license revoked", "licence revoked", "taiwan strait", "military exercise", "trade restriction", "chip controls"]
    },
    "operational_disruption": {
        "weight": 42,
        "terms": ["earthquake", "fire at", "factory fire", "fab shutdown", "production halted", "production halt", "power outage", "water shortage", "production disruption", "supply disruption", "force majeure", "evacuation"]
    },
    "earnings_or_guidance": {
        "weight": 34,
        "terms": ["earnings", "quarterly results", "annual results", "revenue guidance", "raises guidance", "cuts guidance", "lowers guidance", "profit warning", "outlook", "forecast"]
    },
    "capital_and_capacity": {
        "weight": 25,
        "terms": ["capital expenditure", "capex", "new fab", "new factory", "capacity expansion", "capacity increase", "construction starts", "mass production", "production ramp"]
    },
    "orders_and_demand": {
        "weight": 24,
        "terms": ["order intake", "orders", "backlog", "cancels order", "order cancellation", "weak demand", "strong demand", "book-to-bill"]
    },
    "regulatory_or_legal": {
        "weight": 30,
        "terms": ["antitrust", "competition authority", "regulator", "investigation", "lawsuit", "litigation", "recall", "fine", "penalty", "regulatory approval", "license approval"]
    },
    "technology_or_product": {
        "weight": 20,
        "terms": ["high-na euv", "high na euv", "2nm", "1.4nm", "advanced packaging", "cowos", "new process node", "breakthrough", "technology milestone"]
    },
    "ai_infrastructure_and_demand": {
        "weight": 24,
        "terms": ["ai infrastructure", "ai data center", "ai data centre", "ai accelerator", "gpu demand", "hyperscaler capex", "ai server demand", "large language model", "cloud ai spending", "artificial intelligence chip"]
    },
    "robotics_and_automation": {
        "weight": 24,
        "terms": ["industrial robotics", "warehouse robotics", "warehouse automation", "humanoid robot", "humanoid robotics", "robotic surgery", "collaborative robot", "autonomous mobile robot", "robot deployment", "robotics market"]
    },
    "autonomous_mobility": {
        "weight": 22,
        "terms": ["robotaxi", "autonomous driving", "self-driving technology", "autonomous vehicle", "level 4 autonomy", "full self-driving"]
    },
    "corporate_transaction": {
        "weight": 28,
        "terms": ["acquisition", "acquires", "merger", "takeover", "divestment", "joint venture", "strategic partnership"]
    },
    "fund_or_index": {
        "weight": 24,
        "terms": ["expense ratio", "management fee", "index rebalancing", "index composition", "tracking difference", "fund closure", "fund merger", "etf flows", "ftse all-world"]
    }
}

# Sentiment rules are intentionally phrase-based and conservative. They assess the
# apparent direction of the reported development, not the probability of a share move.
POSITIVE = [
    "beats estimates", "beat estimates", "beats earnings estimates", "beat earnings estimates",
    "beats expectations", "beat expectations",
    "exceeds expectations", "exceeded expectations", "tops estimates", "topped estimates",
    "raises guidance", "raised guidance", "lifts guidance", "lifted guidance",
    "raises forecast", "raised forecast", "raises outlook", "raised outlook",
    "upgrades outlook", "upgraded outlook", "upward revision",
    "record revenue", "record earnings", "record profit", "record sales",
    "revenue surges", "revenue jumped", "revenue rises", "revenue growth accelerates",
    "earnings rise", "earnings surge", "profit rises", "profit grows",
    "margin expansion", "margins improve", "operating margin expands",
    "free cash flow grows", "cash flow improves",
    "strong demand", "strong data centre demand", "strong data center demand",
    "demand surges", "demand accelerates", "demand exceeds supply",
    "orders surge", "orders rise", "order growth", "order intake increases",
    "backlog grows", "backlog rises", "bookings increase", "bookings surge",
    "wins contract", "wins a major semiconductor equipment contract",
    "wins a major warehouse automation contract", "wins major contract",
    "secures contract", "awarded contract", "wins design", "design win",
    "design wins", "secures new design wins", "selected to supply", "new customer win",
    "customer adoption accelerates", "customer adoption increases",
    "begins mass production", "starts mass production", "production ramp",
    "production starts", "successfully launches", "successful launch",
    "receives approval", "approval granted", "regulatory approval granted",
    "fda clearance", "cleared by the fda", "receives regulatory clearance",
    "expands capacity to meet demand", "capacity expansion to meet demand",
    "shares rally", "shares surge", "shares climb", "stock gains",
    "price target raised", "analyst upgrade", "analysts upgrade",
    "raises dividend", "dividend increase", "share buyback", "buyback expanded",
    "procedure growth accelerates", "procedure volume increases", "hospital adoption increases",
    "customer demand strengthens", "aws growth accelerates", "cloud revenue accelerates",
    "orders recover", "order recovery",
    "inflows hit a record", "etf inflows rise", "expense ratio cut"
]

NEGATIVE = [
    "misses estimates", "missed estimates", "misses expectations", "missed expectations",
    "fails to meet expectations", "failed to meet expectations",
    "fails to beat estimates", "failed to beat estimates", "did not beat estimates",
    "falls short of estimates", "fell short of expectations", "below expectations",
    "cuts guidance", "cut guidance", "lowers guidance", "lowered guidance",
    "cuts forecast", "cut forecast", "lowers outlook", "lowered outlook",
    "profit warning", "revenue warning", "earnings warning",
    "revenue declines", "revenue declined", "revenue falls", "revenue fell",
    "earnings decline", "earnings fall", "profit drops", "profit falls",
    "margin compression", "margins narrow", "margins deteriorate",
    "free cash flow falls", "cash flow weakens",
    "weak demand", "weakening equipment demand", "demand weakens",
    "demand slows", "demand slumps",
    "orders decline", "orders fall", "falling orders", "order intake falls", "bookings decline",
    "order cancellations", "orders cancelled", "orders canceled",
    "customers cancel orders", "customer cancellations", "backlog shrinks",
    "backlog falls", "loses contract", "contract terminated",
    "customers consider alternatives", "customer considers alternatives",
    "customers switch to competitors", "customers turn to rivals",
    "loses market share", "market share loss", "market share declines",
    "competition intensifies", "faces growing competition", "pricing pressure",
    "price cuts pressure margins", "customer spending cuts",
    "hyperscaler capex cuts", "cuts data center spending", "ai spending slows",
    "export restrictions", "export restriction", "export ban", "export bans",
    "tightens export controls", "export controls tighten", "export curbs",
    "ban on exports", "restricts sales to china", "china sales restrictions",
    "sanctions imposed", "new sanctions", "license revoked", "licence revoked",
    "production halted", "production halt", "production disrupted",
    "production disruption", "factory shutdown", "fab shutdown",
    "supply disruption", "shipment delays", "delays shipments",
    "delays product launch", "launch delayed", "launch postponed",
    "regulatory rejection", "approval denied", "approval rejected",
    "antitrust investigation", "regulatory investigation", "faces investigation",
    "lawsuit filed", "class action lawsuit", "fined by regulators",
    "recall announced", "product recall", "safety incident", "robot malfunction",
    "autonomous vehicle crash", "vehicle deliveries fall", "deliveries decline",
    "profitability deteriorates", "operating loss widens", "layoffs announced",
    "job cuts", "ceo resigns", "dividend cut", "shares plunge", "shares tumble",
    "shares slide", "shares fall", "stock drops", "stock falls", "shares sell off",
    "price target cut", "analyst downgrade", "analysts downgrade",
    "etf outflows", "fund outflows", "expense ratio rises", "management fee increase",
    "equities sell off", "global stocks sell off", "stocks sell off", "market selloff",
    "equity market selloff", "export control restrictions", "new export controls",
    "new export restrictions", "antitrust ruling", "antitrust penalty",
    "customers cut spending", "customers reduce spending", "cloud spending declines",
    "bookings fall", "vehicle recall", "announces a vehicle recall", "falling profits", "pours cold water on", "cold water on humanoid robot", "robotaxi pause", "service pause"
]

# Flexible headline structures complement the exact phrase list. These are
# tied to financial metrics, orders, company milestones or market action.
POSITIVE_PATTERNS = [
    ("financial metric improves", r"\b(?:revenue|income|earnings|profits?|sales|cash flow|backlog|orders?|bookings|shipments|deliveries|procedures|market share)\b(?:\s+\w+){0,4}\s+\b(?:up|higher|rose|rises|surged|surges|grew|grows|increased|increases|accelerated|accelerates|expanded|expands|jumped|jumps|rebounded|rebounds|recovered|recovers|doubled|doubles)\b"),
    ("financial metric growth stated before the metric", r"\b(?:up|higher|rose|rises|surged|surges|grew|grows|increased|increases|accelerated|accelerates|expanded|expands|jumped|jumps|rebounded|rebounds|recovered|recovers|doubled|doubles)\b(?:\s+\w+){0,5}\b(?:revenue|income|earnings|profits?|sales|cash flow|backlog|orders?|bookings|shipments|deliveries|procedures|market share)\b"),
    ("large customer order", r"\borders?\s+\$?\d+(?:[.,]\d+)?\s*(?:billion|bn|million|m)\b"),
    ("market share or foundry growth gains", r"\b(?:capture|captures|captured|gain|gains|gained|take|takes|took)\b(?:\s+\w+){0,6}\s+(?:foundry\s+growth|market\s+share|share of .{0,18}growth)\b"),
    ("demand drives share rally", r"\bdemand\b(?:\s+\w+){0,5}\s+fuels?\b(?:\s+\w+){0,4}\s+share rally\b"),
    ("business rides strong demand", r"\b(?:rides?|benefits?|benefiting)\b(?:\s+\w+){0,5}\s+(?:strong|robust|rising|growing)\b(?:\s+\w+){0,5}\s+demand\b"),
    ("demand outpaces or fills supply", r"\bdemand\b(?:\s+\w+){0,5}\b(?:outpaces?|exceeds?|fills?|surges?|accelerates?)\b"),
    ("wins contract or approval", r"\b(?:wins?|secures?|secured|awarded|receives?|received|gains?|gained)\b(?:\s+\w+){0,6}\b(?:contracts?|approval|clearance|deal|design wins?|orders?)\b"),
    ("share price rebounds or rallies", r"\b(?:stock|shares|share price)\b.{0,45}\b(?:rebound(?:s|ed)?|rall(?:y|ies|ied)|jump(?:s|ed)?|rise(?:s|n)?|climb(?:s|ed)?|gain(?:s|ed)?)\b"),
    ("capacity or production milestone", r"\b(?:begins|starts|enters|ramps up|commences)\b(?:\s+\w+){0,4}\b(?:mass production|production ramp)\b|\bproduction begins\b|\bcapacity doubles\b|\bdoubles capacity\b"),
    ("growth outlook improves", r"\b(?:lifts?|raises?|upgrades?|boosts?)\b(?:\s+\w+){0,3}\s+(?:guidance|outlook|forecast|target)\b"),
    ("record financial result", r"\b(?:record|all time high|all time record)\b(?:\s+\w+){0,3}\b(?:revenue|income|earnings|profits?|sales|orders?|backlog|bookings)\b"),
    ("price increase or pricing power", r"\b(?:price|prices|pricing)\b(?:\s+\w+){0,4}\b(?:hike|hikes|hiked|increase|increases|increased|raised|rise|rises)\b|\bhikes?\b(?:\s+\w+){0,6}\s+prices?\b"),
    ("investment analyst upgrade", r"\b(?:analyst|analysts)\b(?:\s+\w+){0,3}\b(?:upgrade|upgrades|upgraded|raise|raises|raised)\b"),
]

NEGATIVE_PATTERNS = [
    ("financial metric declines", r"\b(?:revenue|income|earnings|profits?|sales|cash flow|backlog|orders?|bookings|shipments|deliveries|procedures|market share)\b(?:\s+\w+){0,4}\s+\b(?:down|lower|fell|fall|declined|declines|dropped|drops|decreased|decreases|slowed|slows|weakened|weakens|contracted|contracts|shrunk|shrinks)\b"),
    ("financial metric falls before the metric", r"\b(?:falls?|fell|drops?|dropped|declines?|declined|decreases?|decreased|weakened|weakens|slowed|slows)\b(?:\s+\w+){0,5}\b(?:revenue|income|earnings|profits?|sales|cash flow|backlog|orders?|bookings|shipments|deliveries|procedures|market share)\b"),
    ("expanded investigation or probe", r"\b(?:investigation|investigations|probe|probes)\b.{0,55}\b(?:expand(?:s|ed)?|widen(?:s|ed)?|cover(?:s|ed)?|target(?:s|ed)?)\b|\bregulators?\b.{0,30}\bexpand(?:s|ed)?\b.{0,45}\b(?:investigation|probe)\b"),
    ("regulator starts or expands probe", r"\b(?:regulator|regulators|agency|authorities)\b.{0,55}\b(?:probe|investigat(?:e|es|ed|ing)|scrutiniz(?:e|es|ed|ing))\b"),
    ("tighter export controls", r"\b(?:tightens?|tightened|expands?|expanded|widens?|widened|imposes?|imposed)\b(?:\s+\w+){0,5}\s+(?:export controls?|export restrictions?|export bans?)\b"),
    ("robotaxi or product service paused", r"\b(?:robotaxi|service|production|deliveries|launch)\b(?:\s+\w+){0,4}\b(?:pause|pauses|paused|suspend|suspends|suspended|halt|halts|halted)\b"),
    ("stock price declines", r"\b(?:stock|shares|share price)\b.{0,45}\b(?:slip(?:s|ped)?|fall(?:s|en)?|drop(?:s|ped)?|declin(?:e|es|ed)|plung(?:e|es|ed)|tumble(?:s|d)?|sell off)\b"),
    ("company faces a fine or revenue risk", r"\b(?:faces?|risks?)\b(?:\s+\w+){0,4}\b(?:fine|penalty|revenue risk|lawsuit|investigation|probe|recall)\b"),
    ("analyst downgrade or cut", r"\b(?:analyst|analysts)\b(?:\s+\w+){0,3}\b(?:downgrade|downgrades|downgraded|cut|cuts|cutting)\b"),
    ("robotaxi or product launch delayed", r"\b(?:launch|rollout|deployment|robotaxi)\b(?:\s+\w+){0,4}\b(?:delay(?:ed|s)?|postpon(?:e|es|ed)|push(?:ed)? back)\b"),
]

def normalize_sentiment_text(value):
    """Normalize punctuation and hyphenation so equivalent phrases match consistently."""
    text = clean(value).lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()

def phrase_is_negated(text, start):
    """Ignore a directional phrase when a short, explicit negation precedes it."""
    prefix = text[max(0, start - 60):start].strip()
    if re.search(r"\bnot only\b", prefix):
        return False
    return bool(re.search(
        r"\b(?:not|never|no|without|failed to|fails to|did not|does not|do not|"
        r"has not|have not|had not|unable to|unlikely to)\b(?:\s+\w+){0,3}\s*$",
        prefix
    ))

def phrase_hits(text, phrases):
    """Return unique matched phrases, excluding simple negated mentions."""
    hits = []
    for phrase in phrases:
        normalized = normalize_sentiment_text(phrase)
        pattern = r"(?<![a-z0-9])" + re.escape(normalized) + r"(?![a-z0-9])"
        matches = list(re.finditer(pattern, text))
        if any(not phrase_is_negated(text, match.start()) for match in matches):
            hits.append(phrase)
    return hits

def regex_direction_hits(text, patterns):
    """Return labels for flexible regex cues found in normalized headline text."""
    return [label for label, pattern in patterns if re.search(pattern, text)]


def classify_direction(event):
    """Classify headline/snippet direction while preserving ambiguity when cues are absent."""
    text = normalize_sentiment_text(
        event.get("title", "") + " " + event.get("summary", "")
    )
    positive_hits = phrase_hits(text, POSITIVE)
    positive_hits.extend(regex_direction_hits(text, POSITIVE_PATTERNS))
    negative_hits = phrase_hits(text, NEGATIVE)
    negative_hits.extend(regex_direction_hits(text, NEGATIVE_PATTERNS))
    if positive_hits and negative_hits:
        direction = "mixed"
    elif positive_hits:
        direction = "positive"
    elif negative_hits:
        direction = "negative"
    else:
        direction = "unclear"

    basis = []
    if positive_hits:
        basis.append("Positive cues: " + ", ".join(positive_hits[:5]))
    if negative_hits:
        basis.append("Negative cues: " + ", ".join(negative_hits[:5]))
    if not basis:
        basis.append("No explicit positive or negative business-impact phrase was found in the available headline or snippet; direction remains unclear.")
    return {
        "direction": direction,
        "direction_basis": basis,
    }

def classify_symbol_directions(event, event_direction=None):
    """Keep single-company news from being mislabelled as news for every sector neighbour."""
    symbols = list(dict.fromkeys(event.get("symbols", [])))
    direction = event_direction or event.get("direction", "unclear")
    text = normalize_sentiment_text(event.get("title", "") + " " + event.get("summary", ""))
    raw_text = (event.get("title", "") + " " + event.get("summary", "")).lower()

    direct_symbols = set()
    for investment in CONFIG["investments"]:
        symbol = investment["symbol"]
        if symbol not in symbols:
            continue
        direct = event.get("source_type") == "SEC filing" or any(
            has_term(raw_text, keyword.lower()) for keyword in investment.get("keywords", [])
        )
        if direct:
            direct_symbols.add(symbol)

    policy_words = ("export control", "export restriction", "export ban", "sanction", "chip control")
    semiconductor_words = ("semiconductor", "chip equipment", "chipmaking", "advanced computing", "gpu", "wafer", "foundry")
    sector_wide_chip_policy = (
        any(word in text for word in policy_words)
        and any(word in text for word in semiconductor_words)
    )
    semiconductor_symbols = {"ASML", "TSMC", "AMAT", "NVDA", "QCOM"}

    result = {}
    for symbol in symbols:
        if symbol in direct_symbols or len(symbols) == 1:
            result[symbol] = direction
        elif sector_wide_chip_policy and symbol in semiconductor_symbols:
            result[symbol] = direction
        else:
            # The story is linked through a broad sector/theme search. Its tone is not
            # assumed to describe this company's own prospects unless the link is explicit.
            result[symbol] = "unclear"
    return result


def reclassify_saved_events(events):
    """Re-run only the direction classifier on saved history; preserve prior impact grades."""
    changed = 0
    for event in events:
        previous = event.get("direction", "unclear")
        result = classify_direction(event)
        event.update(result)
        event["symbol_directions"] = classify_symbol_directions(event, result["direction"])
        if previous != result["direction"]:
            changed += 1
        analysis = event.get("analysis")
        if isinstance(analysis, dict):
            analysis["direction"] = result["direction"]
            interpretation = analysis.get("interpretation", [])
            interpretation = [
                item for item in interpretation
                if not str(item).startswith("Sentiment evidence:")
            ]
            interpretation.extend("Sentiment evidence: " + item for item in result["direction_basis"])
            analysis["interpretation"] = interpretation
    return changed
HIGH_CRED_DOMAINS = ["reuters.com", "ft.com", "bloomberg.com", "wsj.com", "nikkei.com", "cnbc.com"]
INDUSTRY_DOMAINS = ["digitimes.com", "thelec.net", "semiengineering.com", "eetimes.com", "anandtech.com", "tomshardware.com"]
OFFICIAL_DOMAINS = ["asml.com", "tsmc.com", "appliedmaterials.com", "vanguard.com", "ftserussell.com", "nvidia.com", "abc.xyz", "google.com", "google", "intuitive.com", "fanuc.com", "aboutamazon.com", "amazon.com", "qualcomm.com", "symbotic.com", "teradyne.com", "hyundai.com", "bostondynamics.com", "tesla.com", "sec.gov", "bis.gov", "commerce.gov", "ec.europa.eu", "europa.eu", "gov.tw", "mof.gov.tw", "moi.gov.tw", "fsc.gov.tw", "moea.gov.tw", "whitehouse.gov"]

def iso(dt):
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()

def clean(value):
    value = re.sub(r"<[^>]+>", " ", str(value or ""))
    value = value.replace("&nbsp;", " ").replace("&#39;", "'").replace("&amp;", "&")
    return re.sub(r"\s+", " ", value).strip()

def parse_date(entry):
    for key in ("published", "updated", "created"):
        value = entry.get(key)
        if value:
            try:
                dt = parsedate_to_datetime(value)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt.astimezone(timezone.utc)
            except Exception:
                pass
    for key in ("published_parsed", "updated_parsed"):
        if entry.get(key):
            return datetime.fromtimestamp(time.mktime(entry[key]), timezone.utc)
    return NOW

def normalized_title(title):
    title = clean(title).lower()
    title = re.sub(r"\s[-|–—:·]\s(?:reuters|bloomberg|cnbc|financial times|simply wall st|marketwatch|yahoo finance|the register|techcrunch).*$", "", title)
    title = re.sub(r"\b(updated|live updates?)\b", " ", title)
    title = re.sub(r"[^a-z0-9]+", " ", title)
    return re.sub(r"\s+", " ", title).strip()

def canonical_url(url):
    if not url or not str(url).strip():
        return ""
    try:
        parts = urlsplit(str(url).strip())
        host = parts.netloc.lower().removeprefix("www.")
        path = re.sub(r"/+$", "", parts.path) or "/"
        ignored = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "fbclid", "gclid", "ocid", "ref"}
        query = urlencode(sorted((k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k.lower() not in ignored))
        return urlunsplit((parts.scheme.lower(), host, path, query, ""))
    except Exception:
        return (url or "").strip()

def event_id(url, title):
    # Keep historical identity stable while removing tracking parameters and publisher suffixes.
    identity = normalized_title(title)
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24]

def title_similarity(left, right):
    a, b = normalized_title(left), normalized_title(right)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    ta, tb = set(a.split()), set(b.split())
    overlap = len(ta & tb) / max(1, len(ta | tb))
    ratio = SequenceMatcher(None, a, b).ratio()
    return max(overlap, ratio if ratio >= 0.92 else 0.0)

def deduplicate_events(events):
    # Prefer primary disclosures, then established media, then specialist outlets.
    rank = {"Primary": 4, "Established media": 3, "Industry media": 2, "Aggregator": 1, "Unverified": 0}
    chosen = []
    for event in events:
        title = event.get("title", "")
        symbols = set(event.get("symbols", []))
        url_key = canonical_url(event.get("url", ""))
        match_index = None
        for index, current in enumerate(chosen):
            same_exposure = bool(symbols & set(current.get("symbols", [])))
            same_url = bool(url_key and url_key == canonical_url(current.get("url", "")))
            near_title = same_exposure and title_similarity(title, current.get("title", "")) >= 0.86
            if same_url or near_title:
                match_index = index
                break
        if match_index is None:
            chosen.append(event)
            continue
        current = chosen[match_index]
        current_rank = rank.get(current.get("source_quality", "Unverified"), 0)
        incoming_rank = rank.get(event.get("source_quality", "Unverified"), 0)
        # Keep the stronger source record but enrich it with the most complete summary and combined exposure.
        preferred, secondary = (event, current) if incoming_rank > current_rank else (current, event)
        merged = dict(preferred)
        if len(secondary.get("summary", "")) > len(merged.get("summary", "")):
            merged["summary"] = secondary["summary"]
        merged["symbols"] = sorted(set(current.get("symbols", [])) | set(event.get("symbols", [])))
        chosen[match_index] = merged
    return chosen

def has_term(text, term):
    return re.search(r"(?<![a-z0-9])" + re.escape(term.lower()) + r"(?![a-z0-9])", text) is not None

def match_investments(text):
    text = text.lower()
    matched = []
    for investment in CONFIG["investments"]:
        if any(has_term(text, keyword.lower()) for keyword in investment["keywords"]):
            matched.append(investment["symbol"])

    semiconductor_terms = [
        "semiconductor export control", "chip export restriction", "chip supply chain",
        "taiwan strait", "taiwan earthquake", "semiconductor equipment export",
        "advanced semiconductor export", "chipmaking equipment"
    ]
    if any(term in text for term in semiconductor_terms):
        for symbol in ("ASML", "TSMC", "AMAT", "NVDA", "QCOM"):
            if symbol not in matched:
                matched.append(symbol)

    ai_terms = [
        "ai infrastructure", "ai data center", "ai data centre", "ai accelerator demand",
        "gpu demand", "hyperscaler capex", "ai server demand", "cloud ai spending",
        "artificial intelligence infrastructure"
    ]
    if any(term in text for term in ai_terms):
        for symbol in ("NVDA", "GOOGL", "AMZN", "QCOM", "ASML", "TSMC", "AMAT"):
            if symbol not in matched:
                matched.append(symbol)

    robotics_terms = [
        "industrial robotics", "warehouse robotics", "warehouse automation",
        "humanoid robot", "humanoid robotics", "robotic surgery",
        "collaborative robot", "autonomous mobile robot", "robotics market"
    ]
    if any(term in text for term in robotics_terms):
        for symbol in ("ISRG", "6954.T", "SYM", "TER", "005380.KS", "TSLA"):
            if symbol not in matched:
                matched.append(symbol)

    mobility_terms = ["robotaxi", "autonomous driving", "self-driving technology", "autonomous vehicle"]
    if any(term in text for term in mobility_terms):
        for symbol in ("GOOGL", "QCOM", "005380.KS", "TSLA"):
            if symbol not in matched:
                matched.append(symbol)

    # VWCE is a broad global-equity ETF: macro and index-level events can affect it,
    # but this is not a constituent-level holdings feed.
    global_market_terms = [
        "global equities", "global stock markets", "world stock market", "ftse russell",
        "ftse all-world", "vanguard etf", "global recession", "global inflation",
        "federal reserve rate", "fed rate decision", "ecb rate decision",
        "european central bank", "us treasury yields", "global trade tariffs",
        "global equity index", "equity market selloff", "market-wide risk-off"
    ]
    if any(term in text for term in global_market_terms) and "VWCE" not in matched:
        matched.append("VWCE")
    return matched
def domain_of(url):
    try:
        return urlparse(url).netloc.lower().removeprefix("www.")
    except Exception:
        return ""

def domain_matches(host, domains):
    return any(host == d or host.endswith("." + d) for d in domains)

def source_quality(host):
    if domain_matches(host, ["sec.gov", "bis.gov", "commerce.gov", "ec.europa.eu", "europa.eu", "gov.tw", "mof.gov.tw", "moi.gov.tw", "fsc.gov.tw", "moea.gov.tw", "whitehouse.gov"]):
        return "Primary", "Official regulator or government source", 18
    if domain_matches(host, OFFICIAL_DOMAINS):
        return "Primary", "Company, fund provider or index-owner source", 18
    if domain_matches(host, HIGH_CRED_DOMAINS):
        return "Established media", "Established financial news publisher; verify the underlying document", 12
    if domain_matches(host, INDUSTRY_DOMAINS):
        return "Industry media", "Specialist semiconductor / technology publisher", 7
    if "news.google.com" in host:
        return "Aggregator", "News aggregator; original publisher attribution may be available separately", 0
    return "Unverified", "Publisher has not been independently assessed by this rule set", 0

def fetch_rss():
    events, errors, feed_stats = [], [], []
    for feed_cfg in CONFIG["rss_feeds"]:
        try:
            response = SESSION.get(feed_cfg["url"], timeout=TIMEOUT)
            response.raise_for_status()
            parsed = feedparser.parse(response.content)
            count = 0
            for entry in parsed.entries[:100]:
                title = clean(entry.get("title"))
                summary = clean(entry.get("summary") or entry.get("description"))
                url = entry.get("link", "").strip()
                if not title or not url:
                    continue
                published = parse_date(entry)
                full_text = title + " " + summary
                symbols = match_investments(full_text)
                if not symbols:
                    continue
                # Ignore generic ticker mentions without a recognisable event signal.
                if not any(term in full_text.lower() for rule in SIGNALS.values() for term in rule["terms"]):
                    continue
                source = entry.get("source", {})
                source_name = clean(source.get("title", "")) if isinstance(source, dict) else ""
                source_url = source.get("href", "") if isinstance(source, dict) else ""
                publisher_host = domain_of(source_url) or domain_of(url)
                publisher = publisher_host or source_name or feed_cfg["name"]
                quality, quality_note, _ = source_quality(publisher_host)
                events.append({
                    "id": event_id(url, title),
                    "title": title,
                    "summary": summary[:2400],
                    "url": url,
                    "published_at": iso(published),
                    "publisher": publisher,
                    "publisher_name": source_name or publisher,
                    "source_type": feed_cfg.get("type", "News discovery feed"),
                    "source_feed": feed_cfg["name"],
                    "symbols": symbols,
                    "source_quality": quality,
                    "source_quality_note": quality_note
                })
                count += 1
            feed_stats.append({"name": feed_cfg["name"], "status": "ok", "items_matched": count})
            if getattr(parsed, "bozo", False):
                errors.append(feed_cfg["name"] + ": feed parse warning")
        except Exception as exc:
            errors.append(feed_cfg["name"] + ": " + str(exc)[:240])
            feed_stats.append({"name": feed_cfg["name"], "status": "error", "items_matched": 0})
    return events, errors, feed_stats

def fetch_sec():
    events, errors = [], []
    for company in CONFIG["sec_companies"]:
        try:
            url = f"https://data.sec.gov/submissions/CIK{company['cik']}.json"
            response = SESSION.get(url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip, deflate"}, timeout=TIMEOUT)
            response.raise_for_status()
            recent = response.json().get("filings", {}).get("recent", {})
            count = len(recent.get("accessionNumber", []))
            for i in range(min(count, 100)):
                form = recent.get("form", [""])[i]
                # Routine Form 4 insider filings create noise without transaction-size analysis.
                if form not in {"6-K", "20-F", "8-K", "10-Q", "10-K", "SC 13D", "SC 13G"}:
                    continue
                filed = recent.get("filingDate", [""])[i]
                try:
                    published = datetime.strptime(filed, "%Y-%m-%d").replace(tzinfo=timezone.utc)
                except Exception:
                    continue
                accession = recent["accessionNumber"][i].replace("-", "")
                document = recent.get("primaryDocument", [""])[i]
                filing_url = f"https://www.sec.gov/Archives/edgar/data/{int(company['cik'])}/{accession}/{document}"
                title = f"{company['name']} filed SEC form {form} ({filed})"
                events.append({
                    "id": event_id(filing_url, title),
                    "title": title,
                    "summary": f"SEC filing form {form}. The filing is a primary disclosure source. The form type alone does not establish whether the information is positive or negative.",
                    "url": filing_url,
                    "published_at": iso(published),
                    "publisher": "sec.gov",
                    "publisher_name": "U.S. Securities and Exchange Commission",
                    "source_type": "SEC filing",
                    "source_feed": "SEC EDGAR submissions",
                    "symbols": [company["symbol"]],
                    "filing_type": form,
                    "source_quality": "Primary",
                    "source_quality_note": "Official regulatory filing; read the filing before interpreting it"
                })
        except Exception as exc:
            errors.append("SEC " + company["symbol"] + ": " + str(exc)[:240])
    return events, errors

def assess_event(event):
    text = (event.get("title", "") + " " + event.get("summary", "")).lower()
    categories = []
    strongest = 0
    for category, rule in SIGNALS.items():
        hits = [term for term in rule["terms"] if term in text]
        if hits:
            categories.append({"category": category, "matched_terms": hits[:5], "weight": rule["weight"]})
            strongest = max(strongest, rule["weight"])
    host = domain_of(event.get("url", ""))
    quality, quality_note, source_bonus = source_quality(host)
    # Publisher metadata from the RSS source element is preferred to the Google redirect host.
    publisher_quality, publisher_note, publisher_bonus = source_quality(domain_of("https://" + event.get("publisher", "")))
    if publisher_quality != "Unverified" and publisher_quality != "Aggregator":
        quality, quality_note, source_bonus = publisher_quality, publisher_note, publisher_bonus
    elif event.get("source_quality"):
        quality, quality_note = event["source_quality"], event.get("source_quality_note", "")
        source_bonus = {"Primary": 18, "Established media": 12, "Industry media": 7}.get(quality, 0)
    direction_result = classify_direction(event)
    direction = direction_result["direction"]
    # A company filing by itself is not evidence of a material price-impact event.
    filing_adjustment = 0
    if event.get("source_type") == "SEC filing":
        form = event.get("filing_type", "")
        filing_adjustment = 5 if form in {"8-K", "6-K"} else 0
    score = min(100, 8 + strongest + source_bonus + filing_adjustment)
    if len(categories) >= 2:
        score = min(100, score + 8)
    if direction == "mixed":
        score = max(8, score - 3)
    if not categories and not event.get("filing_type"):
        score = min(score, 20)
    # Confidence describes evidence quality/completeness, not probability of a share move.
    confidence = 25
    if quality == "Primary":
        confidence += 35
    elif quality == "Established media":
        confidence += 25
    elif quality == "Industry media":
        confidence += 15
    if categories:
        confidence += 10
    if event.get("summary") and len(event["summary"]) > 180:
        confidence += 5
    confidence = min(75, confidence)
    thresholds = SETTINGS.get("screening", {})
    critical_threshold = int(thresholds.get("critical_threshold", 78))
    significant_threshold = int(thresholds.get("significant_threshold", 52))
    severity = "CRITICAL" if score >= critical_threshold else "SIGNIFICANT" if score >= significant_threshold else "ROUTINE"
    return {
        "impact_score": score,
        "severity": severity,
        "direction": direction,
        "direction_basis": direction_result["direction_basis"],
        "symbol_directions": classify_symbol_directions(event, direction),
        "confidence": confidence,
        "source_quality": quality,
        "source_quality_note": quality_note,
        "matched_signals": categories,
        "analysis_mode": "Transparent rule-based screening",
        "analysis": {
            "what_happened": event.get("summary") or event.get("title", ""),
            "financial_relevance": "Potential relevance is inferred from the monitored company and the matched event categories. This rule set does not estimate revenue, earnings, valuation or share-price changes.",
            "short_term_implications": "Manual review required. Check whether the information is new, confirmed, already expected and reflected in the market price.",
            "long_term_implications": "Assess persistence, customer exposure, competitive position, capacity, margins and management commentary using the original disclosure.",
            "direction": direction,
            "impact_score_0_100": score,
            "confidence_0_100": confidence,
            "facts": [
                "Collected headline and publisher metadata; open the source for the complete disclosure.",
                "Matched monitored exposure: " + ", ".join(event.get("symbols", []))
            ],
            "interpretation": [
                "Matched screening categories: " + (", ".join(x["category"] for x in categories) if categories else "none; low-information headline"),
                *["Sentiment evidence: " + item for item in direction_result["direction_basis"]],
                "Impact score is a prioritisation heuristic, not a forecast or probability."
            ],
            "limitations": [
                "No paid AI service is used. The system does not independently verify claims or infer financial results.",
                "A positive or negative keyword is not proof of a positive or negative financial impact.",
                "Publisher credibility is a coarse domain rule and does not validate the article's accuracy."
            ]
        }
    }

def exposure_assessment(event):
    """Explain which monitored holdings are directly named or only thematically exposed."""
    text = (event.get("title", "") + " " + event.get("summary", "")).lower()
    result = []
    semiconductor_terms = ["semiconductor", "chip supply chain", "chipmaking equipment", "taiwan strait"]
    ai_terms = ["ai infrastructure", "ai data center", "ai data centre", "gpu demand", "hyperscaler capex"]
    robotics_terms = ["robotics", "warehouse automation", "humanoid robot", "robotic surgery", "collaborative robot", "autonomous mobile robot"]
    mobility_terms = ["robotaxi", "autonomous driving", "autonomous vehicle", "self-driving technology"]
    for symbol in event.get("symbols", []):
        investment = next((item for item in CONFIG["investments"] if item["symbol"] == symbol), None)
        direct = bool(investment and any(has_term(text, keyword.lower()) for keyword in investment["keywords"]))
        if event.get("source_type") == "SEC filing":
            direct = True
        if direct:
            reason = "The headline or summary explicitly identifies this company or fund."
            impact_type = "DIRECT"
        elif symbol == "VWCE":
            reason = "The story matched a broad-market or index theme relevant to the global ETF; exposure through individual fund holdings has not been verified."
            impact_type = "INDIRECT"
        elif symbol in {"ASML", "TSMC", "AMAT", "NVDA", "QCOM"} and any(term in text for term in semiconductor_terms):
            reason = "The story matched a semiconductor industry or supply-chain theme; the company-specific financial exposure is not confirmed by this headline."
            impact_type = "INDIRECT"
        elif symbol in {"NVDA", "GOOGL", "AMZN", "QCOM", "ASML", "TSMC", "AMAT"} and any(term in text for term in ai_terms):
            reason = "The story matched a broad AI infrastructure theme; the link to this company is thematic and is not confirmed by this headline alone."
            impact_type = "INDIRECT"
        elif symbol in {"ISRG", "6954.T", "SYM", "TER", "005380.KS", "TSLA"} and any(term in text for term in robotics_terms):
            reason = "The story matched a robotics or automation industry theme; the link to this company is thematic and is not confirmed by this headline alone."
            impact_type = "INDIRECT"
        elif symbol in {"GOOGL", "QCOM", "005380.KS", "TSLA"} and any(term in text for term in mobility_terms):
            reason = "The story matched an autonomous-mobility theme; the link to this company is thematic and is not confirmed by this headline alone."
            impact_type = "INDIRECT"
        else:
            reason = "The story was associated through a related sector search; company-specific exposure is not confirmed."
            impact_type = "INDIRECT"
        result.append({"symbol": symbol, "impact_type": impact_type, "reason": reason})
    return result
def plain_language_summary(event):
    """Create a short, cautious explanation suitable for a phone notification."""
    names = {"VWCE": "your global-market ETF", "ASML": "ASML", "TSMC": "TSMC", "AMAT": "Applied Materials", "NVDA": "NVIDIA", "GOOGL": "Alphabet / Google", "ISRG": "Intuitive Surgical", "6954.T": "FANUC", "AMZN": "Amazon", "QCOM": "Qualcomm", "SYM": "Symbotic", "TER": "Teradyne", "005380.KS": "Hyundai Motor / Boston Dynamics", "TSLA": "Tesla"}
    exposure = ", ".join(names.get(s, s) for s in event.get("symbols", [])) or "the monitored investments"
    categories = {item.get("category") for item in event.get("matched_signals", [])}
    explanations = {
        "geopolitical_or_export_control": "This concerns government policy, trade restrictions or geopolitical tensions that could affect customers or semiconductor supply chains. The actual effect depends on which products and companies are covered.",
        "operational_disruption": "This reports a possible interruption to making or delivering products. If confirmed and prolonged, it could delay sales, reduce output or increase costs.",
        "earnings_or_guidance": "This concerns business results or management's outlook. It may show whether sales, profits or expectations are improving or weakening; the full report is needed to judge the change.",
        "capital_and_capacity": "This concerns investment in factories, equipment or production capacity. It may support future growth, but requires substantial spending and does not guarantee enough future demand.",
        "orders_and_demand": "This concerns customer demand or orders. Stronger orders can support future revenue, while weaker orders or cancellations can signal that customers are spending less.",
        "regulatory_or_legal": "This concerns a legal or regulatory matter. The financial effect depends on the decision, possible penalties or restrictions, and whether it changes what the company can do.",
        "technology_or_product": "This concerns a technology or product development. It could strengthen the company's position, but commercial success depends on performance, production costs and customer adoption.",
        "ai_infrastructure_and_demand": "This concerns AI computing, data-centre investment or demand for AI infrastructure. It may create opportunities for chip, cloud and equipment suppliers, but spending plans do not guarantee profitable returns.",
        "robotics_and_automation": "This concerns industrial, warehouse, medical or humanoid robotics. Commercial impact depends on real deployments, customer economics, reliability, safety and recurring demand.",
        "autonomous_mobility": "This concerns autonomous vehicles or robotaxis. Adoption depends on safety, regulation, operating economics, technical performance and customer acceptance.",
        "corporate_transaction": "This concerns a partnership, acquisition or other major deal. It could create opportunities, but also brings execution, integration and financing risks.",
        "fund_or_index": "This concerns the ETF, its provider or the index it follows. It could affect costs, what the fund owns or how closely it tracks its benchmark."
    }
    matched = [explanations[key] for key in explanations if key in categories]
    if event.get("source_type") == "SEC filing" and not matched:
        meaning = "A company has submitted a document to the US securities regulator. A filing is an official disclosure, but the filing notice alone does not tell us whether the news is good or bad."
    elif matched:
        meaning = " ".join(matched[:2])
    else:
        meaning = "This headline has been linked to a monitored investment, but the available information is not detailed enough to explain its likely business effect confidently."
    direction_text = {
        "positive": "The wording contains a potentially favourable signal, but this does not prove the investment will benefit.",
        "negative": "The wording contains a potentially unfavourable signal, but the actual financial damage is not established.",
        "mixed": "The wording contains both favourable and unfavourable signals, so the overall effect is unclear.",
        "unclear": "The direction is unclear from the available headline and summary.",
    }.get(event.get("direction", "uncertain"), "The direction is unclear.")
    return (
        f"IN SIMPLE TERMS — {exposure}: {meaning}\n"
        f"WHY IT MATTERS — {direction_text}\n"
        "IMPORTANT — This is an automated headline-based explanation, not a verified full-article analysis. Open the source before acting."
    )

def notify(event):
    title = f"Impact {event['impact_score']}/100: {event['title']}"
    exposure_lines = "\n".join(
        f"- {item['symbol']} — {item['impact_type']}: {item['reason']}"
        for item in exposure_assessment(event)
    ) or "- No specific holding identified."
    body = (
        f"AFFECTED INVESTMENTS\n{exposure_lines}\n\n"
        f"{plain_language_summary(event)}\n\n"
        f"DETAILS — {', '.join(event['symbols'])} | Impact score {event['impact_score']}/100 | "
        f"{event['direction'].upper()} | Evidence confidence {event['confidence']}/100\n"
        f"Source quality: {event['source_quality']}\n"
        f"Headline: {event.get('title', '')}\n"
        f"Original source: {event['url']}"
    )
    topic = os.getenv("NTFY_TOPIC")
    token = os.getenv("NTFY_TOKEN")
    if topic:
        headers = {
            "Title": title.encode("ascii", "replace").decode("ascii"),
            "Priority": "urgent" if event["severity"] == "CRITICAL" else "high",
            "Tags": "warning" if event["direction"] == "negative" else "newspaper"
        }
        if token:
            headers["Authorization"] = "Bearer " + token
        try:
            SESSION.post("https://ntfy.sh/" + topic, data=body.encode("utf-8"), headers=headers, timeout=TIMEOUT).raise_for_status()
        except Exception as exc:
            print("ntfy notification error:", str(exc))
    bot, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if bot and chat:
        try:
            SESSION.post(f"https://api.telegram.org/bot{bot}/sendMessage",
                         json={"chat_id": chat, "text": title + "\n" + body, "disable_web_page_preview": True},
                         timeout=TIMEOUT).raise_for_status()
        except Exception as exc:
            print("Telegram notification error:", str(exc))

def main():
    old = {"events": []}
    if DATA_PATH.exists():
        try:
            old = json.loads(DATA_PATH.read_text())
        except Exception as exc:
            print("Existing event history could not be parsed:", str(exc))
    old_events = old.get("events", [])
    historical_direction_changes = reclassify_saved_events(old_events)
    seen = {event.get("id") for event in old_events}
    rss_events, rss_errors, feed_stats = fetch_rss()
    sec_events, sec_errors = fetch_sec()
    raw_candidates = rss_events + sec_events
    deduped_candidates = deduplicate_events(raw_candidates)
    candidates = {event["id"]: event for event in deduped_candidates}
    cutoff = NOW - timedelta(hours=CONFIG.get("lookback_hours", 168))
    new_events = []
    stale_count = 0
    for event in candidates.values():
        try:
            published = datetime.fromisoformat(event["published_at"].replace("Z", "+00:00"))
        except Exception:
            published = NOW
        if published < cutoff:
            stale_count += 1
            continue
        if event["id"] in seen:
            continue
        event.update(assess_event(event))
        event["detected_at"] = iso(NOW)
        new_events.append(event)
    new_events.sort(key=lambda item: (item["impact_score"], item["published_at"]), reverse=True)
    significant_sent = 0
    significant_limit = int(SETTINGS.get("alerts", {}).get("max_significant_notifications_per_run", 5))
    for event in new_events:
        if event["severity"] == "CRITICAL" and SETTINGS.get("alerts", {}).get("critical", True):
            notify(event)
        elif event["severity"] == "SIGNIFICANT" and SETTINGS.get("alerts", {}).get("significant", True):
            if significant_sent < significant_limit:
                notify(event)
                significant_sent += 1
            else:
                print("Significant alert rate limit reached; remaining items stay in dashboard history.")
    all_events = deduplicate_events(old_events + new_events)
    all_events = sorted(all_events, key=lambda item: item.get("published_at", ""), reverse=True)
    all_events = all_events[:SETTINGS.get("max_events", CONFIG.get("max_events", 500))]
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated_at": iso(NOW),
        "system": {
            "mode": "free-rule-based",
            "ai_api_enabled": False,
            "rss_feeds_ok": sum(1 for item in feed_stats if item["status"] == "ok"),
            "rss_feeds_total": len(feed_stats),
            "feed_status": feed_stats,
            "errors": rss_errors + sec_errors,
            "new_events_this_run": len(new_events),
            "historical_direction_changes": historical_direction_changes,
            "sentiment_rules_version": 2,
            "candidates_this_run": len(raw_candidates),
            "deduplicated_candidates": len(raw_candidates) - len(deduped_candidates),
            "unique_candidates_this_run": len(deduped_candidates),
            "historical_records_before_pruning": len(old_events) + len(new_events),
            "stale_candidates_ignored": stale_count,
            "last_run_status": "partial" if rss_errors or sec_errors else "ok"
        },
        "events": all_events
    }
    DATA_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2))
    print("Monitor run complete")
    print(f"RSS feeds healthy: {payload['system']['rss_feeds_ok']}/{payload['system']['rss_feeds_total']}")
    print(f"Candidates: {len(candidates)} | new events: {len(new_events)} | stale ignored: {stale_count}")
    print(f"History retained: {len(all_events)}")
    print(f"Historical direction labels corrected: {historical_direction_changes}")
    if payload["system"]["errors"]:
        print("Collection warnings:")
        for error in payload["system"]["errors"]:
            print(" -", error)

if __name__ == "__main__":
    main()
