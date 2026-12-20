import hmac
import ipaddress
import json
import math
import os
import re
import socket
import smtplib
import ssl
import tempfile
import threading
import time
from collections import OrderedDict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import dns.resolver
import gradio as gr
import html2text
import requests
from bs4 import BeautifulSoup

# ---------------------------------------------------------------------------
# Configuration & Constants
# ---------------------------------------------------------------------------
MAX_FREE_TRIES = 2
SELAR_UPGRADE_URL = "https://selar.com/98i8q790p0"
TELEGRAM_BOTS_URL = "https://t.me/BethelmindGrowth"

DISPOSABLE_DOMAINS = {
    "10minutemail.com", "10minutemail.net", "guerrillamail.com", "guerrillamail.org",
    "mailinator.com", "tempmail.com", "temp-mail.org", "throwawaymail.com",
    "yopmail.com", "yopmail.fr", "sharklasers.com", "trashmail.com",
    "getnada.com", "maildrop.cc", "dispostable.com", "fakeinbox.com",
    "mintemail.com", "mytemp.email", "mohmal.com", "emailondeck.com",
    "tempail.com", "burnermail.io", "inboxbear.com", "guerrillamailblock.com",
    "pokemail.net", "spam4.me", "grr.la", "harakirimail.com",
}

ROLE_PREFIXES = {
    "info", "admin", "administrator", "support", "sales", "contact",
    "noreply", "no-reply", "billing", "help", "office", "team", "hello",
    "marketing", "hr", "jobs", "careers", "press", "media", "security",
}

EMAIL_REGEX = re.compile(
    r"^[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+$"
)

USER_AGENT = (
    "Mozilla/5.0 (compatible; BethelmindB2BSuites/1.0; "
    "+https://huggingface.co/spaces/tosinoye/bethelmind-ai-b2b-suite)"
)


# ---------------------------------------------------------------------------
# 2-Free-Tries-Per-Visitor Quota Manager
# ---------------------------------------------------------------------------
class VisitorQuotaManager:
    """Thread-safe per-visitor rate limiter enforcing 2 free tries per visitor."""

    def __init__(self, max_tries: int = MAX_FREE_TRIES, max_tracked_ips: int = 10000):
        self.max_tries = max_tries
        self.max_tracked_ips = max_tracked_ips
        self._lock = threading.Lock()
        self._usage: "OrderedDict[str, int]" = OrderedDict()

    @staticmethod
    def extract_visitor_id(request: Optional[gr.Request]) -> str:
        if request is None:
            return "anonymous-local"
        client = getattr(request, "client", None)
        host = getattr(client, "host", None) if client else None
        if host and host not in ("127.0.0.1", "::1"):
            return host
        headers = getattr(request, "headers", None) or {}
        forwarded = headers.get("x-forwarded-for") or headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return host or "anonymous-local"

    @staticmethod
    def is_valid_pro_key(api_key: str) -> bool:
        key = (api_key or "").strip()
        if not key:
            return False
        env_keys = [
            k.strip()
            for k in os.getenv("BETHELMIND_PRO_KEYS", "").split(",")
            if k.strip()
        ]
        return any(hmac.compare_digest(key, valid_k) for valid_k in env_keys)

    def check_and_consume(
        self, request: Optional[gr.Request], session_tries: int, api_key: str = ""
    ) -> Tuple[bool, int, int, str]:
        """
        Returns (allowed, remaining_tries, updated_session_tries, status_banner_md).
        """
        if self.is_valid_pro_key(api_key):
            return True, 999, session_tries, (
                "**Pro API Key Active** — Unlimited access unlocked."
            )

        visitor_id = self.extract_visitor_id(request)
        with self._lock:
            if visitor_id in self._usage:
                self._usage.move_to_end(visitor_id)
            elif len(self._usage) >= self.max_tracked_ips:
                self._usage.popitem(last=False)
            ip_tries = self._usage.get(visitor_id, 0)
            used = max(ip_tries, session_tries)
            if used >= self.max_tries:
                return False, 0, used, self._upgrade_banner_md()
            new_used = used + 1
            self._usage[visitor_id] = new_used
            remaining = max(0, self.max_tries - new_used)

        banner = (
            f"**Free Playground Quota:** `{remaining} / {self.max_tries}` free tries remaining "
            f"for your session. Need bulk API & unlimited runs? "
            f"[Upgrade for $29/mo]({SELAR_UPGRADE_URL}) or use our "
            f"[5 Free Telegram Bots]({TELEGRAM_BOTS_URL})."
        )
        return True, remaining, new_used, banner

    def get_remaining(self, request: Optional[gr.Request], session_tries: int) -> int:
        visitor_id = self.extract_visitor_id(request)
        with self._lock:
            used = max(self._usage.get(visitor_id, 0), session_tries)
        return max(0, self.max_tries - used)

    @staticmethod
    def _upgrade_banner_md() -> str:
        return (
            "### Free Playground Limit Reached (2 / 2 Used)\n"
            "You have used your **2 free browser tries** on this playground.\n\n"
            f"- **Unlock Unlimited Web & API Access ($29/mo):** [Upgrade on Selar]({SELAR_UPGRADE_URL})\n"
            f"- **Use 5 Free Telegram Bots & Daily Tools:** [Join @BethelmindGrowth]({TELEGRAM_BOTS_URL})"
        )


quota_manager = VisitorQuotaManager()


def _normalize_url(raw_url: str) -> str:
    url = (raw_url or "").strip()
    if not url:
        return ""
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url


def _is_safe_public_url(url: str) -> bool:
    """Block SSRF against loopback, RFC1918 private, link-local, and reserved IPs."""
    try:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return False
        for info in socket.getaddrinfo(parsed.hostname, None):
            ip_obj = ipaddress.ip_address(info[4][0])
            if (
                ip_obj.is_private
                or ip_obj.is_loopback
                or ip_obj.is_link_local
                or ip_obj.is_multicast
                or ip_obj.is_reserved
            ):
                return False
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Tool 1: B2B Email Verifier
# ---------------------------------------------------------------------------
def run_email_verifier(
    email: str,
    api_key: str,
    session_tries: int,
    request: gr.Request,
) -> Tuple[str, Dict[str, Any], str, int]:
    allowed, remaining, new_tries, banner = quota_manager.check_and_consume(
        request, session_tries, api_key
    )
    if not allowed:
        return banner, {"status": "QUOTA_EXCEEDED", "upgrade_url": SELAR_UPGRADE_URL}, banner, new_tries

    cleaned = (email or "").strip().lower()
    if not cleaned:
        return "Please enter an email address to verify.", {"error": "Empty email"}, banner, new_tries

    syntax_valid = bool(EMAIL_REGEX.match(cleaned))
    if not syntax_valid:
        result = {
            "email": cleaned,
            "deliverable": False,
            "score": 0,
            "syntax_valid": False,
            "reason": "Invalid RFC 5322 email syntax",
        }
        return f"### Invalid Syntax\n`{cleaned}` failed RFC 5322 format validation.", result, banner, new_tries

    local_part, domain = cleaned.rsplit("@", 1)
    is_role_based = local_part in ROLE_PREFIXES
    is_disposable = domain in DISPOSABLE_DOMAINS

    mx_records: List[str] = []
    mx_error: Optional[str] = None
    try:
        answers = dns.resolver.resolve(domain, "MX", lifetime=5.0)
        mx_sorted = sorted(answers, key=lambda r: r.preference)
        mx_records = [str(r.exchange).rstrip(".") for r in mx_sorted]
    except Exception as exc:
        mx_error = str(exc)

    has_spf = False
    has_dmarc = False
    try:
        txt_answers = dns.resolver.resolve(domain, "TXT", lifetime=4.0)
        for r in txt_answers:
            if "v=spf1" in str(r).lower():
                has_spf = True
                break
    except Exception:
        pass

    try:
        dmarc_answers = dns.resolver.resolve(f"_dmarc.{domain}", "TXT", lifetime=4.0)
        for r in dmarc_answers:
            if "v=dmarc1" in str(r).lower():
                has_dmarc = True
                break
    except Exception:
        pass

    smtp_status = "Not attempted (no MX)"
    smtp_accepted: Optional[bool] = None
    if mx_records and not is_disposable:
        primary_mx = mx_records[0]
        try:
            with smtplib.SMTP(primary_mx, 25, timeout=3.5) as server:
                server.ehlo("bethelmindanalytics.com")
                server.mail("verify@bethelmindanalytics.com")
                code, msg = server.rcpt(cleaned)
                if code in (250, 251):
                    smtp_accepted = True
                    smtp_status = f"Accepted ({code})"
                elif code >= 500:
                    smtp_accepted = False
                    smtp_status = f"Rejected ({code}: {msg.decode(errors='ignore')[:80]})"
                else:
                    smtp_status = f"Inconclusive ({code})"
        except Exception as exc:
            smtp_status = f"Port 25 restricted/timeout ({type(exc).__name__}); MX DNS verified"

    score = 0
    if syntax_valid:
        score += 20
    if not is_disposable:
        score += 20
    if mx_records:
        score += 35
    if has_spf:
        score += 10
    if has_dmarc:
        score += 10
    if smtp_accepted is True:
        score += 5
    elif smtp_accepted is False:
        score = max(10, score - 50)
    if is_role_based:
        score = max(0, score - 5)

    verdict = "VERIFIED" if (mx_records and not is_disposable and smtp_accepted is not False) else "RISKY / INVALID"
    result = {
        "email": cleaned,
        "verdict": verdict,
        "confidence_score": score,
        "syntax_valid": syntax_valid,
        "is_disposable": is_disposable,
        "is_role_based": is_role_based,
        "domain": domain,
        "mx_records": mx_records,
        "mx_error": mx_error,
        "spf_present": has_spf,
        "dmarc_present": has_dmarc,
        "smtp_probe": smtp_status,
    }

    summary_md = (
        f"### {verdict} — Score: `{score}/100`\n"
        f"- **Email:** `{cleaned}`\n"
        f"- **Disposable Domain:** `{'Yes' if is_disposable else 'No'}`\n"
        f"- **Role-Based Prefix:** `{'Yes' if is_role_based else 'No'}`\n"
        f"- **MX Records:** `{', '.join(mx_records[:3]) if mx_records else 'None found'}`\n"
        f"- **SPF / DMARC:** `SPF={'Yes' if has_spf else 'No'}` | `DMARC={'Yes' if has_dmarc else 'No'}`\n"
        f"- **SMTP Probe:** `{smtp_status}`"
    )
    return summary_md, result, banner, new_tries


# ---------------------------------------------------------------------------
# Tool 2: SEO & SSL Audit
# ---------------------------------------------------------------------------
def _inspect_ssl(hostname: str, port: int = 443) -> Dict[str, Any]:
    ctx = ssl.create_default_context()
    try:
        with socket.create_connection((hostname, port), timeout=5.0) as sock:
            with ctx.wrap_socket(sock, server_hostname=hostname) as ssock:
                cert = ssock.getpeercert()
                tls_version = ssock.version()
        not_after_str = cert.get("notAfter", "")
        days_left = None
        if not_after_str:
            expires_dt = datetime.strptime(not_after_str, "%b %d %H:%M:%S %Y %Z").replace(
                tzinfo=timezone.utc
            )
            days_left = (expires_dt - datetime.now(timezone.utc)).days
        issuer = dict(x[0] for x in cert.get("issuer", ()))
        subject = dict(x[0] for x in cert.get("subject", ()))
        return {
            "ssl_valid": True,
            "tls_version": tls_version,
            "issuer": issuer.get("organizationName") or issuer.get("commonName", "Unknown"),
            "common_name": subject.get("commonName", hostname),
            "expires_at": not_after_str,
            "days_remaining": days_left,
        }
    except Exception as exc:
        return {"ssl_valid": False, "error": str(exc)}


def run_seo_ssl_audit(
    raw_url: str,
    api_key: str,
    session_tries: int,
    request: gr.Request,
) -> Tuple[str, Dict[str, Any], str, int]:
    allowed, remaining, new_tries, banner = quota_manager.check_and_consume(
        request, session_tries, api_key
    )
    if not allowed:
        return banner, {"status": "QUOTA_EXCEEDED", "upgrade_url": SELAR_UPGRADE_URL}, banner, new_tries

    url = _normalize_url(raw_url)
    if not url or not _is_safe_public_url(url):
        return "Blocked or invalid URL (private/internal IPs not allowed).", {"error": "Invalid or private URL"}, banner, new_tries

    parsed = urlparse(url)
    hostname = parsed.hostname or ""
    if not hostname:
        return "Could not parse hostname from URL.", {"error": "Invalid URL"}, banner, new_tries

    ssl_info = _inspect_ssl(hostname) if parsed.scheme == "https" else {"ssl_valid": False, "error": "HTTP only"}

    start = time.perf_counter()
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=10, allow_redirects=False)
        elapsed_ms = round((time.perf_counter() - start) * 1000, 1)
    except Exception as exc:
        return f"### Request Failed\nCould not fetch `{url}`: `{exc}`", {"error": str(exc)}, banner, new_tries

    soup = BeautifulSoup(resp.text, "html.parser")
    title_text = soup.title.get_text(strip=True) if soup.title else ""
    meta_desc_tag = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)})
    meta_desc = (meta_desc_tag.get("content") or "").strip() if meta_desc_tag else ""
    canonical_tag = soup.find("link", attrs={"rel": lambda v: v and "canonical" in v})
    canonical_url = canonical_tag.get("href", "") if canonical_tag else ""

    h1_count = len(soup.find_all("h1"))
    h2_count = len(soup.find_all("h2"))
    imgs = soup.find_all("img")
    imgs_missing_alt = sum(1 for img in imgs if not (img.get("alt") or "").strip())

    og_title = bool(soup.find("meta", property="og:title"))
    og_desc = bool(soup.find("meta", property="og:description"))
    og_image = bool(soup.find("meta", property="og:image"))

    base_origin = f"{parsed.scheme}://{parsed.netloc}"
    has_robots = False
    has_sitemap = False
    try:
        r_rob = requests.head(urljoin(base_origin, "/robots.txt"), headers={"User-Agent": USER_AGENT}, timeout=4)
        has_robots = r_rob.status_code == 200
    except Exception:
        pass
    try:
        r_map = requests.head(urljoin(base_origin, "/sitemap.xml"), headers={"User-Agent": USER_AGENT}, timeout=4)
        has_sitemap = r_map.status_code == 200
    except Exception:
        pass

    score = 0
    issues: List[str] = []
    if ssl_info.get("ssl_valid"):
        score += 20
    else:
        issues.append("SSL certificate invalid or missing HTTPS.")
    if resp.status_code == 200:
        score += 10
    if 15 <= len(title_text) <= 65:
        score += 15
    else:
        issues.append(f"Title length is {len(title_text)} chars (ideal: 15-65).")
    if 70 <= len(meta_desc) <= 160:
        score += 15
    else:
        issues.append(f"Meta description length is {len(meta_desc)} chars (ideal: 70-160).")
    if h1_count == 1:
        score += 10
    else:
        issues.append(f"Found {h1_count} H1 tags (ideal: exactly 1).")
    if canonical_url:
        score += 10
    else:
        issues.append("Missing canonical link tag.")
    if og_title and og_desc and og_image:
        score += 10
    else:
        issues.append("Incomplete Open Graph tags (og:title, og:description, og:image).")
    if has_robots:
        score += 5
    if has_sitemap:
        score += 5

    report = {
        "url": resp.url,
        "status_code": resp.status_code,
        "response_time_ms": elapsed_ms,
        "seo_ssl_score": score,
        "ssl": ssl_info,
        "seo": {
            "title": title_text,
            "title_length": len(title_text),
            "meta_description": meta_desc,
            "meta_description_length": len(meta_desc),
            "canonical": canonical_url,
            "h1_count": h1_count,
            "h2_count": h2_count,
            "total_images": len(imgs),
            "images_missing_alt": imgs_missing_alt,
            "open_graph_complete": og_title and og_desc and og_image,
            "robots_txt": has_robots,
            "sitemap_xml": has_sitemap,
        },
        "recommendations": issues,
    }

    rec_lines = "\n".join(f"- {item}" for item in issues) if issues else "- All core SEO & SSL checks passed!"
    summary_md = (
        f"### SEO & SSL Health Score: `{score}/100`\n"
        f"- **Final URL:** `{resp.url}` (HTTP `{resp.status_code}` in `{elapsed_ms} ms`)\n"
        f"- **SSL / TLS:** `{'Valid' if ssl_info.get('ssl_valid') else 'Invalid'}` "
        f"({ssl_info.get('tls_version', 'N/A')}, Days Left: `{ssl_info.get('days_remaining', 'N/A')}`)\n"
        f"- **Title ({len(title_text)} chars):** {title_text or '_Missing_'}\n"
        f"- **H1 / H2 Tags:** `{h1_count}` H1 | `{h2_count}` H2 | Images missing alt: `{imgs_missing_alt}/{len(imgs)}`\n"
        f"- **robots.txt / sitemap.xml:** `{has_robots}` / `{has_sitemap}`\n\n"
        f"**Actionable Recommendations:**\n{rec_lines}"
    )
    return summary_md, report, banner, new_tries


# ---------------------------------------------------------------------------
# Tool 3: Web-to-Markdown
# ---------------------------------------------------------------------------
def run_web_to_markdown(
    raw_url: str,
    strip_noise: bool,
    api_key: str,
    session_tries: int,
    request: gr.Request,
) -> Tuple[str, str, Optional[str], str, int]:
    allowed, remaining, new_tries, banner = quota_manager.check_and_consume(
        request, session_tries, api_key
    )
    if not allowed:
        return banner, "", None, banner, new_tries

    url = _normalize_url(raw_url)
    if not url or not _is_safe_public_url(url):
        return "Blocked or invalid URL (private/internal IPs not allowed).", "", None, banner, new_tries

    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=12, allow_redirects=False)
        resp.raise_for_status()
    except Exception as exc:
        return f"### Fetch Error\n`{exc}`", "", None, banner, new_tries

    soup = BeautifulSoup(resp.text, "html.parser")
    page_title = soup.title.get_text(strip=True) if soup.title else url

    tags_to_remove = ["script", "style", "noscript", "svg", "iframe"]
    if strip_noise:
        tags_to_remove.extend(["nav", "footer", "aside", "header"])
    for tag_name in tags_to_remove:
        for el in soup.find_all(tag_name):
            el.decompose()

    converter = html2text.HTML2Text()
    converter.ignore_links = False
    converter.ignore_images = True
    converter.body_width = 0
    md_body = converter.handle(str(soup)).strip()
    md_output = f"# {page_title}\n\n> Source: {resp.url}\n\n{md_body}"

    word_count = len(md_output.split())
    est_tokens = int(word_count * 1.33)
    stats_md = (
        f"### Extracted Clean Markdown\n"
        f"- **Title:** {page_title}\n"
        f"- **Words:** `{word_count:,}` | **Est. LLM Tokens:** `~{est_tokens:,}`"
    )

    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".md", prefix="bethelmind_web_")
    with open(tmp.name, "w", encoding="utf-8") as f:
        f.write(md_output)

    return stats_md, md_output, tmp.name, banner, new_tries


# ---------------------------------------------------------------------------
# Tool 4: EU EUDR GeoJSON Validator & Generator
# ---------------------------------------------------------------------------
def _polygon_area_hectares(ring: List[List[float]]) -> float:
    """Approximate geodesic polygon area in hectares for WGS84 coordinates."""
    if len(ring) < 4:
        return 0.0
    avg_lat = sum(pt[1] for pt in ring) / len(ring)
    m_per_deg_lat = 111132.92
    m_per_deg_lon = 111412.84 * math.cos(math.radians(avg_lat))
    pts_m = [(pt[0] * m_per_deg_lon, pt[1] * m_per_deg_lat) for pt in ring]
    area_m2 = 0.0
    for i in range(len(pts_m) - 1):
        x1, y1 = pts_m[i]
        x2, y2 = pts_m[i + 1]
        area_m2 += x1 * y2 - x2 * y1
    return round(abs(area_m2) / 2.0 / 10000.0, 4)


def _generate_eudr_polygon(lat: float, lon: float, area_ha: float) -> List[List[float]]:
    area_m2 = max(area_ha, 0.01) * 10000.0
    half_side_m = math.sqrt(area_m2) / 2.0
    d_lat = half_side_m / 111132.92
    d_lon = half_side_m / max(1e-6, 111412.84 * math.cos(math.radians(lat)))
    # Counter-clockwise closed ring per RFC 7946
    return [
        [round(lon - d_lon, 6), round(lat - d_lat, 6)],
        [round(lon + d_lon, 6), round(lat - d_lat, 6)],
        [round(lon + d_lon, 6), round(lat + d_lat, 6)],
        [round(lon - d_lon, 6), round(lat + d_lat, 6)],
        [round(lon - d_lon, 6), round(lat - d_lat, 6)],
    ]


def _validate_eudr_geojson(data: Any) -> Tuple[bool, List[str], Dict[str, Any]]:
    if not isinstance(data, dict):
        return False, ["GeoJSON root must be a JSON object."], {}
    errors: List[str] = []
    if data.get("type") != "FeatureCollection":
        errors.append("Root 'type' must be 'FeatureCollection' for TRACES NT batch upload.")
    features = data.get("features")
    if not isinstance(features, list) or not features:
        errors.append("'features' must be a non-empty list.")
        return False, errors, {}

    total_ha = 0.0
    for idx, feat in enumerate(features):
        if not isinstance(feat, dict):
            errors.append(f"Feature[{idx}] must be a JSON object.")
            continue
        geom = feat.get("geometry") or {}
        if not isinstance(geom, dict):
            errors.append(f"Feature[{idx}] geometry must be an object.")
            continue
        gtype = geom.get("type")
        coords = geom.get("coordinates")
        props = feat.get("properties") or {}
        if not isinstance(props, dict):
            props = {}

        for req_prop in ("ProducerName", "CountryCode", "Commodity"):
            if not props.get(req_prop):
                errors.append(f"Feature[{idx}] missing required EUDR property '{req_prop}'.")

        if gtype == "Polygon":
            if not isinstance(coords, list) or not coords or not isinstance(coords[0], list) or len(coords[0]) < 4:
                errors.append(f"Feature[{idx}] Polygon must have at least 4 coordinate pairs.")
            else:
                ring = coords[0]
                if any(not isinstance(pt, (list, tuple)) or len(pt) < 2 or isinstance(pt[0], bool) or isinstance(pt[1], bool) or not isinstance(pt[0], (int, float)) or not isinstance(pt[1], (int, float)) for pt in ring):
                    errors.append(f"Feature[{idx}] Polygon contains invalid coordinate pairs.")
                    continue
                ring_2d = [[float(pt[0]), float(pt[1])] for pt in ring]
                if ring_2d[0] != ring_2d[-1]:
                    errors.append(f"Feature[{idx}] Polygon ring is not closed (first != last).")
                for lon, lat in ring_2d:
                    if not (-180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0):
                        errors.append(f"Feature[{idx}] coordinate [{lon}, {lat}] out of WGS84 bounds.")
                        break
                total_ha += _polygon_area_hectares(ring_2d)
        elif gtype == "Point":
            if not isinstance(coords, list) or len(coords) < 2 or isinstance(coords[0], bool) or isinstance(coords[1], bool) or not isinstance(coords[0], (int, float)) or not isinstance(coords[1], (int, float)):
                errors.append(f"Feature[{idx}] Point must have numeric [lon, lat].")
            else:
                lon, lat = float(coords[0]), float(coords[1])
                if not (-180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0):
                    errors.append(f"Feature[{idx}] Point [{lon}, {lat}] out of WGS84 bounds.")
        else:
            errors.append(f"Feature[{idx}] unsupported geometry type '{gtype}' (use Polygon or Point).")

    return len(errors) == 0, errors, {"feature_count": len(features), "computed_area_ha": round(total_ha, 4)}


def run_eudr_geojson(
    mode: str,
    producer_name: str,
    country_code: str,
    commodity: str,
    latitude: float,
    longitude: float,
    area_hectares: float,
    raw_geojson: str,
    api_key: str,
    session_tries: int,
    request: gr.Request,
) -> Tuple[str, str, Optional[str], str, int]:
    allowed, remaining, new_tries, banner = quota_manager.check_and_consume(
        request, session_tries, api_key
    )
    if not allowed:
        return banner, "{}", None, banner, new_tries

    if mode == "Validate Existing GeoJSON":
        try:
            parsed = json.loads(raw_geojson or "{}")
        except json.JSONDecodeError as exc:
            return f"### Invalid JSON\n`{exc}`", raw_geojson, None, banner, new_tries
        is_valid, errors, stats = _validate_eudr_geojson(parsed)
        status_title = "VALID EUDR GeoJSON" if is_valid else "EUDR Validation Errors Found"
        err_md = "\n".join(f"- {e}" for e in errors) if errors else "- Ready for EU TRACES NT submission."
        summary = (
            f"### {status_title}\n"
            f"- **Features:** `{stats.get('feature_count', 0)}` | "
            f"**Computed Polygon Area:** `{stats.get('computed_area_ha', 0)} ha`\n\n"
            f"{err_md}"
        )
        formatted = json.dumps(parsed, indent=2)
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".geojson", prefix="eudr_validated_")
        with open(tmp.name, "w", encoding="utf-8") as f:
            f.write(formatted)
        return summary, formatted, tmp.name, banner, new_tries

    # Generate mode
    lat = float(latitude if latitude is not None else 0.0)
    lon = float(longitude if longitude is not None else 0.0)
    ha = float(area_hectares if area_hectares is not None else 4.5)
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        return "### Invalid Coordinates\nLatitude must be in [-90, 90] and Longitude in [-180, 180].", "{}", None, banner, new_tries

    ring = _generate_eudr_polygon(lat, lon, ha)
    computed_ha = _polygon_area_hectares(ring)
    geojson_obj = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {
                    "ProducerName": (producer_name or "Bethelmind Cooperative Plot 01").strip(),
                    "CountryCode": (country_code or "NG").strip().upper()[:2],
                    "Commodity": commodity or "Cocoa",
                    "AreaHectares": computed_ha,
                    "ComplianceStandard": "EU 2023/1115 (EUDR)",
                    "DeforestationFreeCutoff": "2020-12-31",
                    "GeneratedAtUTC": datetime.now(timezone.utc).isoformat(),
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [ring],
                },
            }
        ],
    }
    formatted = json.dumps(geojson_obj, indent=2)
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".geojson", prefix="eudr_plot_")
    with open(tmp.name, "w", encoding="utf-8") as f:
        f.write(formatted)

    summary = (
        f"### EUDR-Compliant GeoJSON Generated\n"
        f"- **Producer:** `{geojson_obj['features'][0]['properties']['ProducerName']}`\n"
        f"- **Country / Commodity:** `{geojson_obj['features'][0]['properties']['CountryCode']}` / `{commodity}`\n"
        f"- **Computed Polygon Area:** `{computed_ha} ha` (Closed WGS84 Ring, 5 vertices)"
    )
    return summary, formatted, tmp.name, banner, new_tries


# ---------------------------------------------------------------------------
# Gradio UI
# ---------------------------------------------------------------------------
CUSTOM_CSS = """
.quota-banner {
    background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
    border: 1px solid #38bdf8;
    border-radius: 10px;
    padding: 14px 18px;
    color: #f8fafc;
}
.quota-banner a { color: #38bdf8 !important; font-weight: 600; }
"""

with gr.Blocks(title="Bethelmind AI & B2B Productivity Suite", theme=gr.themes.Soft(), css=CUSTOM_CSS) as demo:
    session_tries_state = gr.State(0)

    gr.Markdown(
        "# Bethelmind AI & B2B Productivity Suite\n"
        "Test all **4 production B2B & compliance tools** right in your browser (**2 free tries per visitor**). "
        f"Need unlimited bulk runs & API access? **[Upgrade for $29/mo]({SELAR_UPGRADE_URL})** or "
        f"use our **[5 Free Telegram Bots]({TELEGRAM_BOTS_URL})**."
    )

    quota_banner = gr.Markdown(
        f"**Free Playground Quota:** `{MAX_FREE_TRIES} / {MAX_FREE_TRIES}` free tries remaining for your session. "
        f"[Upgrade to Unlimited ($29/mo)]({SELAR_UPGRADE_URL}) | [5 Free Telegram Bots]({TELEGRAM_BOTS_URL})",
        elem_classes=["quota-banner"],
    )

    with gr.Accordion("Have a $29/mo BETHELMIND_API_KEY? Unlock Unlimited Runs", open=False):
        api_key_input = gr.Textbox(
            label="Pro API Key (Optional)",
            placeholder="Paste your BETHELMIND_API_KEY to bypass the 2-try playground limit",
            type="password",
        )

    with gr.Tabs():
        # Tab 1: B2B Email Verifier
        with gr.Tab("B2B Email Verifier"):
            gr.Markdown("Verify B2B prospect emails via RFC 5322 syntax, disposable domain check, DNS MX, SPF/DMARC, and live SMTP probe.")
            with gr.Row():
                email_in = gr.Textbox(label="Prospect Email Address", placeholder="cto@stripe.com")
                email_btn = gr.Button("Verify Email", variant="primary")
            email_md_out = gr.Markdown()
            email_json_out = gr.JSON(label="Verification Payload")
            email_btn.click(
                fn=run_email_verifier,
                inputs=[email_in, api_key_input, session_tries_state],
                outputs=[email_md_out, email_json_out, quota_banner, session_tries_state],
            )

        # Tab 2: SEO & SSL Audit
        with gr.Tab("SEO & SSL Audit"):
            gr.Markdown("Audit any domain's TLS certificate expiry, HTTP latency, meta tags, Open Graph tags, `robots.txt`, and `sitemap.xml`.")
            with gr.Row():
                seo_url_in = gr.Textbox(label="Website URL", placeholder="https://www.bethelmindanalytics.com")
                seo_btn = gr.Button("Run SEO & SSL Audit", variant="primary")
            seo_md_out = gr.Markdown()
            seo_json_out = gr.JSON(label="Full Audit Report")
            seo_btn.click(
                fn=run_seo_ssl_audit,
                inputs=[seo_url_in, api_key_input, session_tries_state],
                outputs=[seo_md_out, seo_json_out, quota_banner, session_tries_state],
            )

        # Tab 3: Web-to-Markdown
        with gr.Tab("Web-to-Markdown"):
            gr.Markdown("Convert any webpage into clean, token-efficient Markdown ready for LLMs, RAG pipelines, and documentation.")
            with gr.Row():
                w2m_url_in = gr.Textbox(label="Webpage URL", placeholder="https://example.com")
                w2m_strip = gr.Checkbox(label="Strip nav, header & footer noise", value=True)
                w2m_btn = gr.Button("Convert to Markdown", variant="primary")
            w2m_stats_out = gr.Markdown()
            w2m_text_out = gr.Textbox(label="Clean Markdown Output", lines=14, show_copy_button=True)
            w2m_file_out = gr.File(label="Download .md File")
            w2m_btn.click(
                fn=run_web_to_markdown,
                inputs=[w2m_url_in, w2m_strip, api_key_input, session_tries_state],
                outputs=[w2m_stats_out, w2m_text_out, w2m_file_out, quota_banner, session_tries_state],
            )

        # Tab 4: EU EUDR GeoJSON
        with gr.Tab("EU EUDR GeoJSON"):
            gr.Markdown("Generate or validate **EU Deforestation Regulation (EU 2023/1115)** TRACES NT compliant GeoJSON polygons.")
            eudr_mode = gr.Radio(
                choices=["Generate EUDR GeoJSON", "Validate Existing GeoJSON"],
                value="Generate EUDR GeoJSON",
                label="Mode",
            )
            with gr.Row():
                eudr_producer = gr.Textbox(label="Producer / Cooperative Name", value="Ondo Cocoa Cooperative Plot 04")
                eudr_country = gr.Textbox(label="Country Code (ISO-2)", value="NG")
                eudr_commodity = gr.Dropdown(
                    choices=["Cocoa", "Coffee", "Palm Oil", "Soy", "Rubber", "Wood", "Cattle"],
                    value="Cocoa",
                    label="EUDR Commodity",
                )
            with gr.Row():
                eudr_lat = gr.Number(label="Center Latitude", value=7.2571)
                eudr_lon = gr.Number(label="Center Longitude", value=5.2058)
                eudr_ha = gr.Number(label="Plot Area (Hectares)", value=4.5)
            eudr_raw_in = gr.Textbox(
                label="Raw GeoJSON (Only used in 'Validate Existing GeoJSON' mode)",
                lines=6,
                placeholder='{"type": "FeatureCollection", "features": [...]}',
            )
            eudr_btn = gr.Button("Run EUDR GeoJSON Tool", variant="primary")
            eudr_summary_out = gr.Markdown()
            eudr_code_out = gr.Code(label="GeoJSON Output", language="json")
            eudr_file_out = gr.File(label="Download .geojson File")
            eudr_btn.click(
                fn=run_eudr_geojson,
                inputs=[
                    eudr_mode, eudr_producer, eudr_country, eudr_commodity,
                    eudr_lat, eudr_lon, eudr_ha, eudr_raw_in,
                    api_key_input, session_tries_state,
                ],
                outputs=[eudr_summary_out, eudr_code_out, eudr_file_out, quota_banner, session_tries_state],
            )

    gr.Markdown(
        "---\n"
        f"**Bethelmind Analytics** | [Unlock Unlimited API & Bulk Tools ($29/mo)]({SELAR_UPGRADE_URL}) | "
        f"[5 Free Telegram Bots]({TELEGRAM_BOTS_URL})"
    )

if __name__ == "__main__":
    demo.launch()
