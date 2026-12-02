import concurrent.futures
import html
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import requests

USER_AGENT = "AutoApplyATS/2.0 (Live Job Discovery)"
REQUEST_TIMEOUT = 10

# Verified public Greenhouse company boards (India, GCC, Remote/APAC/Global)
GREENHOUSE_BOARDS: List[Tuple[str, str]] = [
    ("Razorpay", "razorpaysoftwareprivatelimited"),
    ("InMobi", "inmobi"),
    ("Groww", "groww"),
    ("Careem", "careem"),
    ("Deliveroo", "deliveroo"),
    ("Tamara", "tamara"),
    ("Stripe", "stripe"),
    ("Airbnb", "airbnb"),
    ("Databricks", "databricks"),
    ("HighRadius", "highradius"),
    ("Zenoti", "zenoti"),
    ("Druva", "druva"),
    ("PubMatic", "pubmatic"),
    ("Observe.AI", "observeai"),
    ("Agoda", "agoda"),
    ("Coursera", "coursera"),
    ("Twilio", "twilio"),
    ("Fivetran", "fivetran"),
    ("MongoDB", "mongodb"),
    ("Elastic", "elastic"),
    ("Datadog", "datadog"),
    ("GitLab", "gitlab"),
    ("Mixpanel", "mixpanel"),
    ("ZoomInfo", "zoominfo"),
    ("6sense", "6sense"),
    ("Adyen", "adyen"),
    ("Cloudflare", "cloudflare"),
]

# Verified public Lever company boards
LEVER_BOARDS: List[Tuple[str, str]] = [
    ("CRED", "cred"),
    ("Meesho", "meesho"),
    ("Paytm", "paytm"),
    ("Zeta", "zeta"),
    ("Porter", "porter"),
    ("Mindtickle", "mindtickle"),
    ("Fi Money", "fi"),
    ("Binance", "binance"),
    ("Toptal", "toptal"),
]

# Verified public Ashby company boards
ASHBY_BOARDS: List[Tuple[str, str]] = [
    ("Sarvam AI", "sarvam"),
    ("Composio", "composio"),
    ("Supabase", "supabase"),
    ("PostHog", "posthog"),
    ("Render", "render"),
    ("Vanta", "vanta"),
    ("Hex", "hex"),
    ("ElevenLabs", "elevenlabs"),
]


def strip_html(raw_html: str) -> str:
    if not raw_html:
        return ""
    unescaped = html.unescape(raw_html)
    text = re.sub(r"<[^>]+>", " ", unescaped)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def parse_iso_days_ago(iso_str: str, now_utc: datetime) -> Tuple[int, str]:
    if not iso_str:
        return 99, now_utc.strftime("%Y-%m-%d")
    try:
        cleaned = iso_str.strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        days = max(0, (now_utc - dt.astimezone(timezone.utc)).days)
        return days, dt.strftime("%Y-%m-%d")
    except Exception:
        return 99, now_utc.strftime("%Y-%m-%d")


def fetch_greenhouse_board(company: str, slug: str, max_age_days: int) -> List[Dict[str, Any]]:
    url = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"
    now_utc = datetime.now(timezone.utc)
    results: List[Dict[str, Any]] = []
    try:
        resp = requests.get(url, timeout=REQUEST_TIMEOUT, headers={"User-Agent": USER_AGENT})
        if resp.status_code != 200:
            return results
        for job in resp.json().get("jobs", []):
            date_str = job.get("first_published") or job.get("updated_at") or ""
            days_ago, posted_date = parse_iso_days_ago(date_str, now_utc)
            if days_ago > max_age_days:
                # Also check updated_at if first_published wasn't set or was older bump
                upd_days, upd_date = parse_iso_days_ago(job.get("updated_at", ""), now_utc)
                if upd_days > max_age_days:
                    continue
                days_ago, posted_date = upd_days, upd_date

            loc_name = (job.get("location") or {}).get("name") or "Remote"
            desc = strip_html(job.get("content", ""))
            results.append({
                "title": (job.get("title") or "").strip(),
                "company": company,
                "location": loc_name.strip(),
                "description": desc,
                "url": job.get("absolute_url") or "",
                "source": f"{company} Careers (Greenhouse)",
                "posted_date": posted_date,
                "days_ago": days_ago,
                "experience_req": "0-2 Years",
            })
    except Exception:
        pass
    return results


def fetch_lever_board(company: str, slug: str, max_age_days: int) -> List[Dict[str, Any]]:
    url = f"https://api.lever.co/v0/postings/{slug}?mode=json"
    now_utc = datetime.now(timezone.utc)
    results: List[Dict[str, Any]] = []
    try:
        resp = requests.get(url, timeout=REQUEST_TIMEOUT, headers={"User-Agent": USER_AGENT})
        if resp.status_code != 200:
            return results
        items = resp.json()
        if not isinstance(items, list):
            return results
        for job in items:
            created_ms = job.get("createdAt")
            if not created_ms:
                continue
            dt = datetime.fromtimestamp(created_ms / 1000.0, tz=timezone.utc)
            days_ago = max(0, (now_utc - dt).days)
            if days_ago > max_age_days:
                continue

            cats = job.get("categories") or {}
            loc_name = cats.get("location") or ", ".join(cats.get("allLocations") or []) or "India"
            desc_parts = [job.get("descriptionPlain") or ""]
            for lst in job.get("lists") or []:
                desc_parts.append(f"{lst.get('text', '')}: {strip_html(lst.get('content', ''))}")
            desc = re.sub(r"\s+", " ", " ".join(desc_parts)).strip()

            results.append({
                "title": (job.get("text") or "").strip(),
                "company": company,
                "location": loc_name.strip(),
                "description": desc,
                "url": job.get("hostedUrl") or job.get("applyUrl") or "",
                "source": f"{company} Careers (Lever)",
                "posted_date": dt.strftime("%Y-%m-%d"),
                "days_ago": days_ago,
                "experience_req": "0-2 Years",
            })
    except Exception:
        pass
    return results


def fetch_ashby_board(company: str, slug: str, max_age_days: int) -> List[Dict[str, Any]]:
    url = f"https://api.ashbyhq.com/posting-api/job-board/{slug}"
    now_utc = datetime.now(timezone.utc)
    results: List[Dict[str, Any]] = []
    try:
        resp = requests.get(url, timeout=REQUEST_TIMEOUT, headers={"User-Agent": USER_AGENT})
        if resp.status_code != 200:
            return results
        for job in resp.json().get("jobs", []):
            days_ago, posted_date = parse_iso_days_ago(job.get("publishedAt", ""), now_utc)
            if days_ago > max_age_days:
                continue

            loc_name = job.get("location") or "Remote"
            if job.get("isRemote") and "remote" not in loc_name.lower():
                loc_name = f"Remote ({loc_name})"
            desc = strip_html(job.get("descriptionHtml") or job.get("descriptionPlain") or "")
            results.append({
                "title": (job.get("title") or "").strip(),
                "company": company,
                "location": loc_name.strip(),
                "description": desc,
                "url": job.get("jobUrl") or job.get("applyUrl") or "",
                "source": f"{company} Careers (Ashby)",
                "posted_date": posted_date,
                "days_ago": days_ago,
                "experience_req": "0-2 Years",
            })
    except Exception:
        pass
    return results


def fetch_himalayas_jobs(max_age_days: int) -> List[Dict[str, Any]]:
    url = "https://himalayas.app/jobs/api?limit=50"
    now_utc = datetime.now(timezone.utc)
    results: List[Dict[str, Any]] = []
    try:
        resp = requests.get(url, timeout=REQUEST_TIMEOUT, headers={"User-Agent": USER_AGENT})
        if resp.status_code != 200:
            return results
        for job in resp.json().get("jobs", []):
            pub_ts = job.get("pubDate")
            if not pub_ts:
                continue
            dt = datetime.fromtimestamp(float(pub_ts), tz=timezone.utc)
            days_ago = max(0, (now_utc - dt).days)
            if days_ago > max_age_days:
                continue

            locs = job.get("locationRestrictions") or []
            loc_str = f"Remote ({', '.join(locs)})" if locs else "Remote (Worldwide)"
            desc = strip_html(job.get("description") or job.get("excerpt") or "")
            results.append({
                "title": (job.get("title") or "").strip(),
                "company": (job.get("companyName") or "Remote Company").strip(),
                "location": loc_str,
                "description": desc,
                "url": job.get("applicationLink") or job.get("guid") or "",
                "source": "Himalayas (Direct ATS)",
                "posted_date": dt.strftime("%Y-%m-%d"),
                "days_ago": days_ago,
                "experience_req": "0-2 Years",
            })
    except Exception:
        pass
    return results


def fetch_remotive_jobs(max_age_days: int) -> List[Dict[str, Any]]:
    now_utc = datetime.now(timezone.utc)
    results: List[Dict[str, Any]] = []
    for category in ("data", "business"):
        url = f"https://remotive.com/api/remote-jobs?category={category}&limit=30"
        try:
            resp = requests.get(url, timeout=REQUEST_TIMEOUT, headers={"User-Agent": USER_AGENT})
            if resp.status_code != 200:
                continue
            for job in resp.json().get("jobs", []):
                days_ago, posted_date = parse_iso_days_ago(job.get("publication_date", ""), now_utc)
                if days_ago > max_age_days:
                    continue
                req_loc = (job.get("candidate_required_location") or "Worldwide").strip()
                results.append({
                    "title": (job.get("title") or "").strip(),
                    "company": (job.get("company_name") or "Remote Company").strip(),
                    "location": f"Remote ({req_loc})",
                    "description": strip_html(job.get("description") or ""),
                    "url": job.get("url") or "",
                    "source": "Remotive",
                    "posted_date": posted_date,
                    "days_ago": days_ago,
                    "experience_req": "0-2 Years",
                })
        except Exception:
            pass
    return results


def fetch_adzuna_jobs(max_age_days: int) -> List[Dict[str, Any]]:
    """Optional live search via Adzuna API if ADZUNA_APP_ID and ADZUNA_APP_KEY are configured."""
    app_id = os.getenv("ADZUNA_APP_ID", "").strip()
    app_key = os.getenv("ADZUNA_APP_KEY", "").strip()
    if not app_id or not app_key:
        return []

    now_utc = datetime.now(timezone.utc)
    results: List[Dict[str, Any]] = []
    queries = [
        ("in", "data analyst"),
        ("in", "business analyst"),
        ("in", "pricing analyst"),
        ("ae", "analyst"),
    ]
    for country, what in queries:
        url = f"https://api.adzuna.com/v1/api/jobs/{country}/search/1"
        params = {
            "app_id": app_id,
            "app_key": app_key,
            "results_per_page": 20,
            "what": what,
            "max_days_old": max_age_days,
            "sort_by": "date",
        }
        try:
            resp = requests.get(url, params=params, timeout=REQUEST_TIMEOUT, headers={"User-Agent": USER_AGENT})
            if resp.status_code != 200:
                continue
            for job in resp.json().get("results", []):
                days_ago, posted_date = parse_iso_days_ago(job.get("created", ""), now_utc)
                loc = (job.get("location") or {}).get("display_name") or ("UAE" if country == "ae" else "India")
                results.append({
                    "title": (job.get("title") or "").strip(),
                    "company": ((job.get("company") or {}).get("display_name") or "Hiring Company").strip(),
                    "location": loc,
                    "description": strip_html(job.get("description") or ""),
                    "url": job.get("redirect_url") or "",
                    "source": f"Adzuna ({country.upper()})",
                    "posted_date": posted_date,
                    "days_ago": min(days_ago, max_age_days),
                    "experience_req": "0-2 Years",
                })
        except Exception:
            pass
    return results


LINKEDIN_SEARCH_QUERIES: List[Tuple[str, str]] = [
    ("Data Analyst", "Bengaluru, Karnataka, India"),
    ("Business Analyst", "Bengaluru, Karnataka, India"),
    ("Pricing Analyst", "Bengaluru, Karnataka, India"),
    ("Data Analyst", "Kerala, India"),
    ("Business Analyst", "Kerala, India"),
    ("Data Analyst", "Mumbai, Maharashtra, India"),
    ("Business Analyst", "Hyderabad, Telangana, India"),
    ("Operations Analyst", "Chennai, Tamil Nadu, India"),
    # Dedicated UAE & Dubai queries to keep the 12-tile UAE/Dubai Hub fresh daily
    ("Data Analyst", "Dubai, United Arab Emirates"),
    ("Business Analyst", "Dubai, United Arab Emirates"),
    ("Pricing Analyst", "Dubai, United Arab Emirates"),
    ("Operations Analyst", "Dubai, United Arab Emirates"),
    ("Reporting Analyst", "Dubai, United Arab Emirates"),
    ("BI Analyst", "Dubai, United Arab Emirates"),
    ("Revenue Analyst", "Dubai, United Arab Emirates"),
    ("Account Manager", "Dubai, United Arab Emirates"),
    ("Data Analyst", "Abu Dhabi, United Arab Emirates"),
    ("Business Analyst", "United Arab Emirates"),
    ("Data Analyst", "Saudi Arabia"),
]


def _fetch_linkedin_job_description(job_id: str) -> str:
    if not job_id:
        return ""
    try:
        resp = requests.get(
            f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{job_id}",
            timeout=REQUEST_TIMEOUT,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
        )
        if resp.status_code != 200:
            return ""
        match = re.search(
            r'class="show-more-less-html__markup[^"]*">(.*?)</div>',
            resp.text,
            re.S,
        )
        return strip_html(match.group(1)) if match else ""
    except Exception:
        return ""


def fetch_linkedin_guest_jobs(max_age_days: int = 7) -> List[Dict[str, Any]]:
    """
    Fetches recent (<=7d) entry-level & associate openings from LinkedIn's
    public guest jobs endpoint across Bengaluru, Kerala, Metro hubs, and GCC.
    """
    now_utc = datetime.now(timezone.utc)
    seen_jids = set()
    candidates: List[Dict[str, Any]] = []
    browser_ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

    for keywords, location in LINKEDIN_SEARCH_QUERIES:
        try:
            resp = requests.get(
                "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search",
                params={
                    "keywords": keywords,
                    "location": location,
                    "f_TPR": "r604800",  # Last 7 days
                    "f_E": "1,2",        # Internship / Entry level
                    "start": "0",
                },
                timeout=REQUEST_TIMEOUT,
                headers={"User-Agent": browser_ua},
            )
            if resp.status_code != 200:
                continue

            per_query_count = 0
            for card in resp.text.split("<li>")[1:]:
                if per_query_count >= 12:
                    break
                jid_m = re.search(r'data-entity-urn="urn:li:jobPosting:(\d+)"', card)
                jid = jid_m.group(1) if jid_m else ""
                if not jid or jid in seen_jids:
                    continue

                title_m = re.search(r'<h3[^>]*class="base-search-card__title[^"]*"[^>]*>(.*?)</h3>', card, re.S)
                comp_m = re.search(r'<h4[^>]*class="base-search-card__subtitle[^"]*"[^>]*>(.*?)</h4>', card, re.S)
                loc_m = re.search(r'<span[^>]*class="job-search-card__location[^"]*"[^>]*>(.*?)</span>', card, re.S)
                dt_m = re.search(r'datetime="(\d{4}-\d{2}-\d{2})"', card)
                link_m = re.search(r'href="(https://[^"]*linkedin\.com/jobs/view/[^"]+?)(?:\?|")', card)

                title_text = strip_html(title_m.group(1)) if title_m else ""
                comp_text = strip_html(comp_m.group(1)) if comp_m else ""
                loc_text = strip_html(loc_m.group(1)) if loc_m else location

                if not title_text or not comp_text or not link_m:
                    continue

                posted_date = dt_m.group(1) if dt_m else now_utc.strftime("%Y-%m-%d")
                days_ago, _ = parse_iso_days_ago(f"{posted_date}T00:00:00+00:00", now_utc)
                if days_ago > max_age_days:
                    continue

                seen_jids.add(jid)
                per_query_count += 1
                candidates.append({
                    "jid": jid,
                    "title": title_text,
                    "company": comp_text,
                    "location": loc_text,
                    "url": link_m.group(1).strip(),
                    "source": "LinkedIn Jobs",
                    "posted_date": posted_date,
                    "days_ago": days_ago,
                    "experience_req": "0-2 Years",
                })
        except Exception:
            continue

    # Fetch full job descriptions concurrently across balanced per-query cards
    to_enrich = candidates[:180]
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        descs = list(executor.map(lambda c: _fetch_linkedin_job_description(c["jid"]), to_enrich))

    results: List[Dict[str, Any]] = []
    for item, desc in zip(to_enrich, descs):
        results.append({
            "title": item["title"],
            "company": item["company"],
            "location": item["location"],
            "description": desc or f"{item['title']} opening at {item['company']} in {item['location']}. Seeking analytical candidate with SQL, Excel, Power BI, and reporting skills.",
            "url": item["url"],
            "source": item["source"],
            "posted_date": item["posted_date"],
            "days_ago": item["days_ago"],
            "experience_req": item["experience_req"],
        })
    return results


def fetch_all_live_jobs(max_age_days: int = 7) -> List[Dict[str, Any]]:
    """
    Concurrently fetches live job postings from official public ATS boards
    (Greenhouse, Lever, Ashby), LinkedIn public job postings, remote feeds
    (Himalayas, Remotive), and Adzuna (if credentials are configured).
    """
    tasks = []
    all_jobs: List[Dict[str, Any]] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as executor:
        for company, slug in GREENHOUSE_BOARDS:
            tasks.append(executor.submit(fetch_greenhouse_board, company, slug, max_age_days))
        for company, slug in LEVER_BOARDS:
            tasks.append(executor.submit(fetch_lever_board, company, slug, max_age_days))
        for company, slug in ASHBY_BOARDS:
            tasks.append(executor.submit(fetch_ashby_board, company, slug, max_age_days))

        tasks.append(executor.submit(fetch_linkedin_guest_jobs, max_age_days))
        tasks.append(executor.submit(fetch_himalayas_jobs, max_age_days))
        tasks.append(executor.submit(fetch_remotive_jobs, max_age_days))
        tasks.append(executor.submit(fetch_adzuna_jobs, max_age_days))

        for future in concurrent.futures.as_completed(tasks):
            try:
                batch = future.result()
                if batch:
                    all_jobs.extend(batch)
            except Exception:
                pass

    return all_jobs
