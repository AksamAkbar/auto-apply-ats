import concurrent.futures
import html
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import requests

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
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

# Verified public Workday career sites
WORKDAY_BOARDS: List[Tuple[str, str, str]] = [
    ("Accenture", "https://accenture.wd103.myworkdayjobs.com/wday/cxs/accenture/AccentureCareers/jobs", "https://accenture.wd103.myworkdayjobs.com/en-US/AccentureCareers"),
    ("Barclays", "https://barclays.wd3.myworkdayjobs.com/wday/cxs/barclays/External_Career_Site_Barclays/jobs", "https://barclays.wd3.myworkdayjobs.com/en-US/External_Career_Site_Barclays"),
    ("Citi", "https://citi.wd5.myworkdayjobs.com/wday/cxs/citi/2/jobs", "https://citi.wd5.myworkdayjobs.com/en-US/2"),
]

LINKEDIN_SEARCH_QUERIES: List[Tuple[str, str]] = [
    # India Priority Hubs (Bengaluru, Kochi/Kerala, Mumbai, Hyderabad, Pune, Chennai, Delhi, Remote)
    ("Data Analyst", "Bengaluru, Karnataka, India"),
    ("Business Analyst", "Bengaluru, Karnataka, India"),
    ("Pricing Analyst", "Bengaluru, Karnataka, India"),
    ("Operations Analyst", "Bengaluru, Karnataka, India"),
    ("Data Analyst", "Kerala, India"),
    ("Business Analyst", "Kerala, India"),
    ("Data Analyst", "Kochi, Kerala, India"),
    ("Data Analyst", "Mumbai, Maharashtra, India"),
    ("Business Analyst", "Mumbai, Maharashtra, India"),
    ("Data Analyst", "Hyderabad, Telangana, India"),
    ("Business Analyst", "Hyderabad, Telangana, India"),
    ("Data Analyst", "Pune, Maharashtra, India"),
    ("Business Analyst", "Pune, Maharashtra, India"),
    ("Data Analyst", "Chennai, Tamil Nadu, India"),
    ("Operations Analyst", "Chennai, Tamil Nadu, India"),
    ("Data Analyst", "Delhi, India"),
    ("Business Analyst", "Delhi, India"),
    ("Data Analyst", "India"),
    ("Pricing Analyst", "India"),
    # Dubai & UAE Hubs
    ("Data Analyst", "Dubai, United Arab Emirates"),
    ("Business Analyst", "Dubai, United Arab Emirates"),
    ("Pricing Analyst", "Dubai, United Arab Emirates"),
    ("Operations Analyst", "Dubai, United Arab Emirates"),
    ("Reporting Analyst", "Dubai, United Arab Emirates"),
    ("BI Analyst", "Dubai, United Arab Emirates"),
    ("Revenue Analyst", "Dubai, United Arab Emirates"),
    ("Financial Analyst", "Dubai, United Arab Emirates"),
    ("Commercial Analyst", "Dubai, United Arab Emirates"),
    ("Junior Analyst", "Dubai, United Arab Emirates"),
    ("Account Manager", "Dubai, United Arab Emirates"),
    ("Data Analyst", "Abu Dhabi, United Arab Emirates"),
    ("Business Analyst", "United Arab Emirates"),
]

BAYT_SEARCH_URLS: List[str] = [
    "https://www.bayt.com/en/uae/jobs/data-analyst-jobs/",
    "https://www.bayt.com/en/uae/jobs/business-analyst-jobs/",
    "https://www.bayt.com/en/uae/jobs/pricing-analyst-jobs/",
    "https://www.bayt.com/en/uae/jobs/operations-analyst-jobs/",
    "https://www.bayt.com/en/uae/jobs/reporting-analyst-jobs/",
    "https://www.bayt.com/en/uae/jobs/account-manager-jobs/",
    "https://www.bayt.com/en/uae/jobs/entry-level-analyst-jobs/",
    "https://www.bayt.com/en/uae/jobs/graduate-jobs/",
]

TALENT_SEARCH_QUERIES: List[Tuple[str, str, str]] = [
    ("https://in.talent.com", "data analyst", "Bengaluru"),
    ("https://in.talent.com", "business analyst", "Bengaluru"),
    ("https://in.talent.com", "data analyst", "Kochi"),
    ("https://in.talent.com", "business analyst", "Mumbai"),
    ("https://in.talent.com", "data analyst", "Hyderabad"),
    ("https://ae.talent.com", "data analyst", "Dubai"),
    ("https://ae.talent.com", "business analyst", "Dubai"),
    ("https://ae.talent.com", "pricing analyst", "Dubai"),
    ("https://ae.talent.com", "operations analyst", "Dubai"),
    ("https://ae.talent.com", "reporting analyst", "Dubai"),
    ("https://ae.talent.com", "account manager", "Dubai"),
]

INTERNSHALA_SEARCH_URLS: List[str] = [
    "https://internshala.com/jobs/data-analytics-jobs/",
    "https://internshala.com/jobs/business-analytics-jobs/",
    "https://internshala.com/jobs/operations-jobs/",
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


def parse_relative_days_ago(text: str, now_utc: datetime) -> Tuple[int, str]:
    t = (text or "").lower().strip()
    if not t:
        return 99, now_utc.strftime("%Y-%m-%d")
    if any(k in t for k in ("today", "just now", "few hours", "hour ago", "hours ago", "minutes ago")):
        return 0, now_utc.strftime("%Y-%m-%d")
    if "yesterday" in t:
        dt = now_utc - timedelta(days=1)
        return 1, dt.strftime("%Y-%m-%d")
    m = re.search(r"(\d+)\s*\+?\s*day", t)
    if m:
        d = int(m.group(1))
        dt = now_utc - timedelta(days=d)
        return d, dt.strftime("%Y-%m-%d")
    if re.search(r"\b1\s*week\b", t):
        dt = now_utc - timedelta(days=7)
        return 7, dt.strftime("%Y-%m-%d")
    return 99, now_utc.strftime("%Y-%m-%d")


def extract_experience_requirement(
    title: str,
    description: str,
    explicit_exp: str = "",
    seniority: str = "",
) -> Tuple[bool, str]:
    """
    Strictly inspects explicit experience text, seniority, title, and JD body.
    Returns (is_eligible_0_to_2_years, normalized_experience_label).
    """
    t_lower = (title or "").lower()
    s_lower = (seniority or "").lower()
    exp_lower = (explicit_exp or "").lower()
    desc_lower = (description or "").lower()

    # 1. Reject senior/mid-senior LinkedIn or ATS seniority tags
    if any(tag in s_lower for tag in ("mid-senior", "director", "executive")):
        return False, seniority.strip()

    # 2. Check explicit experience field first (e.g., Internshala "No experience required", "0-2 years", "3-5 years")
    if exp_lower:
        if any(f in exp_lower for f in ("no experience", "fresher", "0 year", "0-1", "0 - 1", "0-2", "0 - 2", "1-2", "1 - 2")):
            return True, explicit_exp.strip()
        m_exp = re.search(r"(\d+)\s*(?:-|to|–)?\s*(\d+)?\s*(\+)?\s*(?:years?|yrs?)", exp_lower)
        if m_exp:
            lo = int(m_exp.group(1))
            hi = int(m_exp.group(2)) if m_exp.group(2) else None
            plus = bool(m_exp.group(3))
            if lo >= 3 or (hi is not None and hi >= 3) or (plus and lo >= 2):
                return False, explicit_exp.strip()
            return True, explicit_exp.strip()

    # 3. Scan JD text for explicit experience year requirements (0..15 yrs range to skip company history like "100 years")
    combined = f"{title} {description}".lower()
    # Strip misleading company-age phrases before scanning years
    cleaned = re.sub(r"\b(?:over|more than|for)\s+\d{2,3}\s+years?\b", " ", combined)

    # Reject explicit minimum-3+ phrases
    if re.search(r"(?:minimum|min\.?|at\s+least)\s+(?:of\s+)?(?:[3-9]|1[0-9])\s*\+?\s*(?:years?|yrs?)", cleaned):
        return False, "3+ Years Required"

    exp_matches = re.findall(
        r"\b(\d{1,2})\s*(?:(?:-|to|–)\s*(\d{1,2})|\+)?\s*(?:years?|yrs?)\b",
        cleaned,
    )
    # Also capture explicit "+" without space like "3+years" or "2+ yrs"
    plus_matches = re.findall(r"\b(\d{1,2})\+\s*(?:years?|yrs?)\b", cleaned)

    for num_str in plus_matches:
        val = int(num_str)
        if 2 <= val <= 18:
            return False, f"{val}+ Years"

    found_eligible_labels: List[str] = []
    for lo_str, hi_str in exp_matches:
        lo = int(lo_str)
        hi = int(hi_str) if hi_str else None
        if lo > 18 or (hi is not None and hi > 18):
            continue  # Likely company age or unrelated figure
        # Check if this mention is actually about work experience vs generic duration ("within 5 years" etc.)
        if lo >= 3 and hi is None:
            # Verify whether it's in an experience/qualification context
            pat = re.compile(
                rf"(?:experience|exp|minimum|min|at least|with|requiring|have|background|track record|proven|prefer)[^.\n]{{0,45}}\b{lo}\s*\+?\s*(?:years?|yrs?)"
                rf"|\b{lo}\s*\+?\s*(?:years?|yrs?)\s*(?:of\s+)?(?:experience|exp|in\s+|working|hands-on)",
                re.I,
            )
            if pat.search(cleaned):
                return False, f"{lo}+ Years"
            # Even without nearby keyword, if JD has a standalone bullet like "5 years data analysis" reject
            if re.search(rf"(?:^|[•\-\n])\s*{lo}\s*\+?\s*(?:years?|yrs?)\b", cleaned):
                return False, f"{lo}+ Years"
        elif hi is not None:
            if lo >= 3 or hi >= 3:
                return False, f"{lo}-{hi} Years"
            if lo <= 2 and hi <= 2:
                found_eligible_labels.append(f"{lo}-{hi} Years")
        else:
            if lo in (0, 1, 2):
                found_eligible_labels.append(f"{lo} Year{'s' if lo != 1 else ''}")

    if found_eligible_labels:
        # Prefer explicit ranges like "0-2 Years" or "1-2 Years"
        ranges = [lbl for lbl in found_eligible_labels if "-" in lbl]
        return True, (ranges[0] if ranges else found_eligible_labels[0])

    if any(k in cleaned for k in ("fresher", "fresh graduate", "new grad", "no prior experience", "no experience required")):
        return True, "Fresher / 0-1 Year"

    if "entry level" in s_lower or "internship" in s_lower or any(k in t_lower for k in ("junior", "trainee", "intern", "entry", "graduate")):
        return True, "Entry Level (0-2 Yrs)"

    # If LinkedIn seniority is "Associate" with NO 0-2 yrs confirmed, or no experience stated at all:
    if "associate" in s_lower:
        return True, "Associate (Exp. Not Specified)"

    return True, "Not Specified (Check Portal)"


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
                upd_days, upd_date = parse_iso_days_ago(job.get("updated_at", ""), now_utc)
                if upd_days > max_age_days:
                    continue
                days_ago, posted_date = upd_days, upd_date

            title = (job.get("title") or "").strip()
            loc_name = (job.get("location") or {}).get("name") or "Remote"
            desc = strip_html(job.get("content", ""))
            ok, exp_label = extract_experience_requirement(title, desc)
            if not ok:
                continue

            results.append({
                "title": title,
                "company": company,
                "location": loc_name.strip(),
                "description": desc,
                "url": job.get("absolute_url") or "",
                "source": f"{company} Careers (Greenhouse)",
                "posted_date": posted_date,
                "days_ago": days_ago,
                "experience_req": exp_label,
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

            title = (job.get("text") or "").strip()
            cats = job.get("categories") or {}
            loc_name = cats.get("location") or ", ".join(cats.get("allLocations") or []) or "India"
            desc_parts = [job.get("descriptionPlain") or ""]
            for lst in job.get("lists") or []:
                desc_parts.append(f"{lst.get('text', '')}: {strip_html(lst.get('content', ''))}")
            desc = re.sub(r"\s+", " ", " ".join(desc_parts)).strip()

            ok, exp_label = extract_experience_requirement(title, desc)
            if not ok:
                continue

            results.append({
                "title": title,
                "company": company,
                "location": loc_name.strip(),
                "description": desc,
                "url": job.get("hostedUrl") or job.get("applyUrl") or "",
                "source": f"{company} Careers (Lever)",
                "posted_date": dt.strftime("%Y-%m-%d"),
                "days_ago": days_ago,
                "experience_req": exp_label,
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

            title = (job.get("title") or "").strip()
            loc_name = job.get("location") or "Remote"
            if job.get("isRemote") and "remote" not in loc_name.lower():
                loc_name = f"Remote ({loc_name})"
            desc = strip_html(job.get("descriptionHtml") or job.get("descriptionPlain") or "")
            ok, exp_label = extract_experience_requirement(title, desc)
            if not ok:
                continue

            results.append({
                "title": title,
                "company": company,
                "location": loc_name.strip(),
                "description": desc,
                "url": job.get("jobUrl") or job.get("applyUrl") or "",
                "source": f"{company} Careers (Ashby)",
                "posted_date": posted_date,
                "days_ago": days_ago,
                "experience_req": exp_label,
            })
    except Exception:
        pass
    return results


def fetch_amazon_jobs(max_age_days: int) -> List[Dict[str, Any]]:
    """Fetches real India & UAE analyst openings from Amazon's official search.json API."""
    now_utc = datetime.now(timezone.utc)
    results: List[Dict[str, Any]] = []
    for query in ("Analyst", "Business Analyst", "Data Analyst"):
        try:
            resp = requests.get(
                "https://www.amazon.jobs/en/search.json",
                params={
                    "base_query": query,
                    "country[]": ["IND", "ARE"],
                    "result_limit": 20,
                    "sort": "recent",
                },
                timeout=REQUEST_TIMEOUT,
                headers={"User-Agent": USER_AGENT},
            )
            if resp.status_code != 200:
                continue
            for job in resp.json().get("jobs", []):
                posted_raw = (job.get("posted_date") or "").strip()
                posted_clean = re.sub(r"\s+", " ", posted_raw)
                try:
                    dt = datetime.strptime(posted_clean, "%B %d, %Y").replace(tzinfo=timezone.utc)
                    days_ago = max(0, (now_utc - dt).days)
                    posted_date = dt.strftime("%Y-%m-%d")
                except Exception:
                    continue
                if days_ago > max_age_days:
                    continue

                title = (job.get("title") or "").strip()
                desc = " ".join([
                    strip_html(job.get("description") or ""),
                    strip_html(job.get("basic_qualifications") or ""),
                    strip_html(job.get("preferred_qualifications") or ""),
                ]).strip()
                ok, exp_label = extract_experience_requirement(title, desc)
                if not ok:
                    continue

                loc = (job.get("normalized_location") or job.get("location") or "").strip()
                job_path = job.get("job_path") or ""
                results.append({
                    "title": title,
                    "company": "Amazon",
                    "location": loc,
                    "description": desc,
                    "url": f"https://www.amazon.jobs{job_path}" if job_path.startswith("/") else job_path,
                    "source": "Amazon Careers",
                    "posted_date": posted_date,
                    "days_ago": days_ago,
                    "experience_req": exp_label,
                })
        except Exception:
            continue
    return results


def fetch_workday_board(company: str, api_url: str, base_portal_url: str, max_age_days: int) -> List[Dict[str, Any]]:
    now_utc = datetime.now(timezone.utc)
    results: List[Dict[str, Any]] = []
    base_host = api_url.split("/wday/")[0]
    cxs_prefix = api_url.rsplit("/jobs", 1)[0]

    for search_text in ("Data Analyst", "Business Analyst", "Pricing Analyst"):
        try:
            resp = requests.post(
                api_url,
                json={"limit": 10, "offset": 0, "searchText": search_text},
                timeout=REQUEST_TIMEOUT,
                headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
            )
            if resp.status_code != 200:
                continue
            for post in resp.json().get("jobPostings", []):
                posted_on = post.get("postedOn") or ""
                days_ago, posted_date = parse_relative_days_ago(posted_on, now_utc)
                if days_ago > max_age_days:
                    continue
                ext_path = post.get("externalPath") or ""
                loc_text = (post.get("locationsText") or "").strip()
                title = (post.get("title") or "").strip()

                # Fetch Workday detail JSON for real JD & experience
                desc = ""
                if ext_path:
                    try:
                        d_resp = requests.get(
                            f"{cxs_prefix}{ext_path}",
                            timeout=REQUEST_TIMEOUT,
                            headers={"User-Agent": USER_AGENT},
                        )
                        if d_resp.status_code == 200:
                            info = d_resp.json().get("jobPostingInfo") or {}
                            desc = strip_html(info.get("jobDescription") or "")
                            if not loc_text:
                                loc_text = info.get("location") or ""
                    except Exception:
                        pass

                if not desc:
                    continue
                ok, exp_label = extract_experience_requirement(title, desc)
                if not ok:
                    continue

                results.append({
                    "title": title,
                    "company": company,
                    "location": loc_text or "India",
                    "description": desc,
                    "url": f"{base_portal_url}{ext_path}",
                    "source": f"{company} Careers (Workday)",
                    "posted_date": posted_date,
                    "days_ago": days_ago,
                    "experience_req": exp_label,
                })
        except Exception:
            continue
    return results


def fetch_bayt_uae_jobs(max_age_days: int) -> List[Dict[str, Any]]:
    """Fetches real UAE/Dubai job postings from Bayt.com using Schema.org JobPosting JSON-LD."""
    now_utc = datetime.now(timezone.utc)
    seen_urls = set()
    detail_urls: List[str] = []

    for search_url in BAYT_SEARCH_URLS:
        try:
            resp = requests.get(search_url, timeout=REQUEST_TIMEOUT, headers={"User-Agent": USER_AGENT})
            if resp.status_code != 200:
                continue
            cards = re.findall(r'<li[^>]*data-job-id="(\d+)"[^>]*>(.*?)</li>', resp.text, re.S)
            for _, card in cards[:12]:
                dt_m = re.search(r'(\d+\s*(?:day|days|hour|hours)|today|yesterday)', card, re.I)
                if dt_m:
                    d_ago, _ = parse_relative_days_ago(dt_m.group(1), now_utc)
                    if d_ago > max_age_days:
                        continue
                href_m = re.search(r'href="(/en/uae/jobs/[^"]+)"', card)
                if not href_m:
                    continue
                full_url = f"https://www.bayt.com{href_m.group(1)}"
                if full_url not in seen_urls:
                    seen_urls.add(full_url)
                    detail_urls.append(full_url)
        except Exception:
            continue

    def _parse_bayt_detail(url: str) -> Optional[Dict[str, Any]]:
        try:
            r = requests.get(url, timeout=REQUEST_TIMEOUT, headers={"User-Agent": USER_AGENT})
            if r.status_code != 200:
                return None
            ld_m = re.search(r'<script type="application/ld\+json">(.*?)</script>', r.text, re.S)
            if not ld_m:
                return None
            data = json.loads(ld_m.group(1))
            if isinstance(data, list):
                data = next((x for x in data if x.get("@type") == "JobPosting"), None)
            if not data or data.get("@type") != "JobPosting":
                return None

            days_ago, posted_date = parse_iso_days_ago(data.get("datePosted", ""), now_utc)
            if days_ago > max_age_days:
                return None

            title = html.unescape((data.get("title") or "").strip())
            org = data.get("hiringOrganization") or {}
            company = html.unescape((org.get("name") or "UAE Employer").strip())

            job_loc = data.get("jobLocation") or {}
            if isinstance(job_loc, list) and job_loc:
                job_loc = job_loc[0]
            addr = (job_loc.get("address") or {}) if isinstance(job_loc, dict) else {}
            locality = addr.get("addressLocality") or "Dubai"
            loc_str = f"{locality}, United Arab Emirates"

            exp_raw = ""
            exp_req = data.get("experienceRequirements")
            if isinstance(exp_req, dict):
                months = exp_req.get("monthsOfExperience")
                if months:
                    yrs = round(float(months) / 12.0, 1)
                    exp_raw = f"{int(yrs) if yrs.is_integer() else yrs} Years"
            elif isinstance(exp_req, str):
                exp_raw = exp_req

            desc = strip_html(data.get("description") or "")
            if not desc:
                return None

            ok, exp_label = extract_experience_requirement(title, desc, explicit_exp=exp_raw)
            if not ok:
                return None

            return {
                "title": title,
                "company": company,
                "location": loc_str,
                "description": desc,
                "url": url,
                "source": "Bayt.com (UAE)",
                "posted_date": posted_date,
                "days_ago": days_ago,
                "experience_req": exp_label,
            }
        except Exception:
            return None

    results: List[Dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for item in ex.map(_parse_bayt_detail, detail_urls[:40]):
            if item:
                results.append(item)
    return results


def fetch_internshala_jobs(max_age_days: int) -> List[Dict[str, Any]]:
    """Fetches real India 0-2 YOE / Fresher job postings from Internshala."""
    now_utc = datetime.now(timezone.utc)
    seen_links = set()
    detail_urls: List[str] = []

    for url in INTERNSHALA_SEARCH_URLS:
        try:
            resp = requests.get(url, timeout=REQUEST_TIMEOUT, headers={"User-Agent": USER_AGENT})
            if resp.status_code != 200:
                continue
            for rel in re.findall(r'href="(/job/detail/[^"]+)"', resp.text):
                full_url = f"https://internshala.com{rel}"
                if full_url not in seen_links:
                    seen_links.add(full_url)
                    detail_urls.append(full_url)
        except Exception:
            continue

    def _parse_internshala_detail(url: str) -> Optional[Dict[str, Any]]:
        try:
            r = requests.get(url, timeout=REQUEST_TIMEOUT, headers={"User-Agent": USER_AGENT})
            if r.status_code != 200:
                return None
            title_m = re.search(r'<h1[^>]*class="[^"]*heading[^"]*"[^>]*>(.*?)</h1>', r.text, re.S)
            comp_m = re.search(
                r'<div[^>]*class="[^"]*company_name[^"]*"[^>]*>(.*?)</div>|<a[^>]*class="[^"]*link_display_like_text[^"]*"[^>]*>(.*?)</a>',
                r.text,
                re.S,
            )
            loc_m = re.search(r'id="location_names"[^>]*>(.*?)</span>', r.text, re.S)
            exp_m = re.search(r'job-experience-item.*?class="item_body[^"]*"[^>]*>(.*?)</div>', r.text, re.S)
            about_m = re.search(r'class="text-container"[^>]*>(.*?)</div>', r.text, re.S)
            posted_m = re.search(
                r'(Posted\s+(?:just now|today|\d+\s+(?:day|days|week|hour|hours)\s+ago)|Few\s+hours\s+ago)',
                r.text,
                re.I,
            )

            title = strip_html(title_m.group(1)) if title_m else ""
            company = strip_html(comp_m.group(1) or comp_m.group(2)) if comp_m else ""
            loc = strip_html(loc_m.group(1)) if loc_m else "India"
            if "work from home" in loc.lower():
                loc = "Remote (India)"
            exp_raw = strip_html(exp_m.group(1)) if exp_m else ""
            desc = strip_html(about_m.group(1)) if about_m else ""
            days_ago, posted_date = parse_relative_days_ago(posted_m.group(0) if posted_m else "today", now_utc)

            if not title or not company or not desc or days_ago > max_age_days:
                return None

            ok, exp_label = extract_experience_requirement(title, desc, explicit_exp=exp_raw)
            if not ok:
                return None

            return {
                "title": title,
                "company": company,
                "location": loc,
                "description": desc,
                "url": url,
                "source": "Internshala",
                "posted_date": posted_date,
                "days_ago": days_ago,
                "experience_req": exp_label,
            }
        except Exception:
            return None

    results: List[Dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for item in ex.map(_parse_internshala_detail, detail_urls[:24]):
            if item:
                results.append(item)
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

            title = (job.get("title") or "").strip()
            locs = job.get("locationRestrictions") or []
            loc_str = f"Remote ({', '.join(locs)})" if locs else "Remote (Worldwide)"
            desc = strip_html(job.get("description") or job.get("excerpt") or "")
            ok, exp_label = extract_experience_requirement(title, desc)
            if not ok:
                continue

            results.append({
                "title": title,
                "company": (job.get("companyName") or "Remote Company").strip(),
                "location": loc_str,
                "description": desc,
                "url": job.get("applicationLink") or job.get("guid") or "",
                "source": "Himalayas (Direct ATS)",
                "posted_date": dt.strftime("%Y-%m-%d"),
                "days_ago": days_ago,
                "experience_req": exp_label,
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
                title = (job.get("title") or "").strip()
                desc = strip_html(job.get("description") or "")
                ok, exp_label = extract_experience_requirement(title, desc)
                if not ok:
                    continue

                req_loc = (job.get("candidate_required_location") or "Worldwide").strip()
                results.append({
                    "title": title,
                    "company": (job.get("company_name") or "Remote Company").strip(),
                    "location": f"Remote ({req_loc})",
                    "description": desc,
                    "url": job.get("url") or "",
                    "source": "Remotive",
                    "posted_date": posted_date,
                    "days_ago": days_ago,
                    "experience_req": exp_label,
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
                title = (job.get("title") or "").strip()
                desc = strip_html(job.get("description") or "")
                ok, exp_label = extract_experience_requirement(title, desc)
                if not ok:
                    continue
                loc = (job.get("location") or {}).get("display_name") or ("UAE" if country == "ae" else "India")
                results.append({
                    "title": title,
                    "company": ((job.get("company") or {}).get("display_name") or "Hiring Company").strip(),
                    "location": loc,
                    "description": desc,
                    "url": job.get("redirect_url") or "",
                    "source": f"Adzuna ({country.upper()})",
                    "posted_date": posted_date,
                    "days_ago": min(days_ago, max_age_days),
                    "experience_req": exp_label,
                })
        except Exception:
            pass
    return results


def fetch_talent_jobs(max_age_days: int) -> List[Dict[str, Any]]:
    """Fetches real India & UAE/Dubai openings aggregated on Talent.com (In/AE)."""
    now_utc = datetime.now(timezone.utc)
    seen_urls = set()
    candidates: List[Tuple[str, str]] = []

    for base_url, query, loc in TALENT_SEARCH_QUERIES:
        try:
            resp = requests.get(
                f"{base_url}/jobs",
                params={"k": query, "l": loc, "date": str(max_age_days)},
                timeout=REQUEST_TIMEOUT,
                headers={"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"},
            )
            if resp.status_code != 200:
                continue
            for rel in re.findall(r'href="(/view\?id=[^"]+)"', resp.text)[:8]:
                full_url = f"{base_url}{rel}"
                if full_url not in seen_urls:
                    seen_urls.add(full_url)
                    candidates.append((full_url, loc))
        except Exception:
            continue

    def _parse_talent_view(item: Tuple[str, str]) -> Optional[Dict[str, Any]]:
        url, fallback_loc = item
        try:
            r = requests.get(
                url,
                timeout=REQUEST_TIMEOUT,
                headers={"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"},
            )
            if r.status_code != 200:
                return None
            raw = (
                r.text.replace('\\"', '"')
                .replace("\\u003c", "<")
                .replace("\\u003e", ">")
                .replace("\\u0026", "&")
            )
            h1_m = re.search(r"<h1[^>]*>(.*?)</h1>", raw, re.S)
            if not h1_m:
                return None
            title = strip_html(h1_m.group(1))

            idx_h1 = raw.find("<h1")
            header_slice = strip_html(raw[idx_h1 : idx_h1 + 900])
            # Header format: "<Title> <Company> • <Location> ..."
            company = "Hiring Company"
            loc_str = fallback_loc
            comp_m = re.search(r"company_name=([^\"&]+)", raw)
            if comp_m:
                company = requests.utils.unquote(comp_m.group(1)).strip()
            bullet_m = re.search(r"•\s*([A-Za-z0-9 ,.\-()]+?)(?:\s+\d+\s+(?:hour|day|منذ)|\s*$)", header_slice)
            if bullet_m:
                loc_str = bullet_m.group(1).strip()

            dp_m = re.search(r'"datePosted"\s*:\s*"(\d{4}-\d{2}-\d{2})"', raw)
            if dp_m:
                days_ago, posted_date = parse_iso_days_ago(f"{dp_m.group(1)}T00:00:00+00:00", now_utc)
            else:
                days_ago, posted_date = 1, now_utc.strftime("%Y-%m-%d")
            if days_ago > max_age_days:
                return None

            # Extract the longest HTML job description chunk from RSC payload or body
            desc_chunks = re.findall(r'"((?:<(?:p|div|ul|h[1-6])[^>]*>.*?</(?:p|div|ul|h[1-6])>){2,})"', raw, re.S)
            desc = strip_html(max(desc_chunks, key=len)) if desc_chunks else ""
            if not desc or len(desc) < 80:
                return None

            ok, exp_label = extract_experience_requirement(title, desc)
            if not ok:
                return None

            region = "UAE" if "ae.talent.com" in url else "India"
            return {
                "title": title,
                "company": company,
                "location": loc_str,
                "description": desc,
                "url": url,
                "source": f"Talent.com ({region})",
                "posted_date": posted_date,
                "days_ago": days_ago,
                "experience_req": exp_label,
            }
        except Exception:
            return None

    results: List[Dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for res in ex.map(_parse_talent_view, candidates[:90]):
            if res:
                results.append(res)
    return results


def _fetch_linkedin_job_detail(job_id: str) -> Tuple[str, str]:
    """Returns (description_text, seniority_level) or ('', '') if unavailable/rate-limited."""
    if not job_id:
        return "", ""
    for attempt in range(3):
        try:
            time.sleep(0.35 if attempt == 0 else 1.5 * attempt)
            resp = requests.get(
                f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{job_id}",
                timeout=REQUEST_TIMEOUT,
                headers={"User-Agent": USER_AGENT},
            )
            if resp.status_code == 429:
                continue
            if resp.status_code != 200:
                return "", ""
            sen_m = re.search(r"Seniority level.*?<span[^>]*>(.*?)</span>", resp.text, re.S)
            seniority = strip_html(sen_m.group(1)) if sen_m else ""
            desc_m = re.search(r'class="show-more-less-html__markup[^"]*">(.*?)</div>', resp.text, re.S)
            desc = strip_html(desc_m.group(1)) if desc_m else ""
            return desc, seniority
        except Exception:
            return "", ""
    return "", ""


def fetch_linkedin_guest_jobs(max_age_days: int = 7) -> List[Dict[str, Any]]:
    """
    Fetches recent (<=7d) entry-level & associate openings from LinkedIn's
    public guest jobs endpoint, balancing India & Dubai/UAE queries and verifying
    real JD & seniority (never guessing 0-2 YOE).
    """
    now_utc = datetime.now(timezone.utc)
    seen_jids = set()
    india_candidates: List[Dict[str, Any]] = []
    dubai_candidates: List[Dict[str, Any]] = []
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})

    # Pre-filter titles before fetching detail pages to avoid wasting LinkedIn requests on Senior/Irrelevant roles
    title_skip_tokens = (
        "senior", "sr.", "sr ", "lead", "principal", "manager", "director", "head of",
        "vp", "vice president", "avp", "chief", "architect", "staff", "l3", "l4", "l5",
        "key account", "enterprise account", "regional", "security", "soc ", "siem",
        "cyber", "secops", "privacy", "actuarial", "payroll", "tax ", "audit", "clinical", "nurse",
        "medical", "legal", "counsel", "accounts payable", "accounts receivable",
        "accounting analyst", "recruiter", "software engineer", "devops", "sre",
        "uae national", "emirati", "emiratisation", "emiritization", "saudi national"
    )
    title_want_tokens = (
        "analyst", "analytics", "pricing", "account manager", "mis", "reporting",
        "operations", "excel", "bi ", "business intelligence", "revenue"
    )

    for keywords, location in LINKEDIN_SEARCH_QUERIES:
        is_dubai_query = "emirates" in location.lower() or "dubai" in location.lower()
        if not is_dubai_query and len(india_candidates) >= 35:
            continue
        if is_dubai_query and len(dubai_candidates) >= 28:
            continue
        target_bucket = dubai_candidates if is_dubai_query else india_candidates
        resp = None
        for attempt in range(3):
            try:
                time.sleep(0.45 if attempt == 0 else 2.0 * attempt)
                r = session.get(
                    "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search",
                    params={
                        "keywords": keywords,
                        "location": location,
                        "f_TPR": "r604800",
                        "f_E": "1,2",
                        "start": "0",
                    },
                    timeout=REQUEST_TIMEOUT,
                )
                if r.status_code == 200:
                    resp = r
                    break
                if r.status_code != 429:
                    break
            except Exception:
                break

        if not resp:
            continue

        per_query_count = 0
        for card in resp.text.split("<li>")[1:]:
            if per_query_count >= 10:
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

            t_lower = title_text.lower()
            if any(bad in t_lower for bad in title_skip_tokens):
                continue
            if re.search(r"\b(?:ii|iii|iv|v)\b", t_lower):
                continue
            if not any(good in t_lower for good in title_want_tokens):
                continue

            posted_date = dt_m.group(1) if dt_m else now_utc.strftime("%Y-%m-%d")
            days_ago, _ = parse_iso_days_ago(f"{posted_date}T00:00:00+00:00", now_utc)
            if days_ago > max_age_days:
                continue

            seen_jids.add(jid)
            per_query_count += 1
            target_bucket.append({
                "jid": jid,
                "title": title_text,
                "company": comp_text,
                "location": loc_text,
                "url": link_m.group(1).strip(),
                "source": "LinkedIn Jobs",
                "posted_date": posted_date,
                "days_ago": days_ago,
            })

    # Balance India and Dubai/UAE detail checks so both regions stay well stocked (~40% cap)
    print(f"[LinkedIn] Search queued: india={len(india_candidates)}, dubai={len(dubai_candidates)}")
    to_enrich = india_candidates[:30] + dubai_candidates[:25]
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        details = list(executor.map(lambda c: _fetch_linkedin_job_detail(c["jid"]), to_enrich))

    results: List[Dict[str, Any]] = []
    for item, (desc, seniority) in zip(to_enrich, details):
        # Strictly require fetched JD so we NEVER fabricate 0-2 YOE for an unverified 3-5 yr job
        if not desc:
            continue
        ok, exp_label = extract_experience_requirement(item["title"], desc, seniority=seniority)
        if not ok:
            continue

        results.append({
            "title": item["title"],
            "company": item["company"],
            "location": item["location"],
            "description": desc,
            "url": item["url"],
            "source": item["source"],
            "posted_date": item["posted_date"],
            "days_ago": item["days_ago"],
            "experience_req": exp_label,
        })
    print(f"[LinkedIn] Enriched eligible 0-2 YOE: {len(results)} / {len(to_enrich)}")
    return results


def fetch_indeed_rss_jobs(max_age_days: int = 7) -> List[Dict[str, Any]]:
    """
    Checks official Indeed RSS feeds for India & Dubai without bypassing any anti-bot/Cloudflare gates.
    Returns [] immediately if Indeed blocks automated RSS requests with 403/429.
    """
    now_utc = datetime.now(timezone.utc)
    feeds = [
        ("https://in.indeed.com/rss?q=data+analyst&l=Bengaluru", "Bengaluru, India", "Indeed India"),
        ("https://in.indeed.com/rss?q=business+analyst&l=India", "India", "Indeed India"),
        ("https://ae.indeed.com/rss?q=analyst&l=Dubai", "Dubai, United Arab Emirates", "Indeed UAE"),
    ]
    results: List[Dict[str, Any]] = []
    for url, fallback_loc, source_label in feeds:
        try:
            resp = requests.get(url, timeout=REQUEST_TIMEOUT, headers={"User-Agent": USER_AGENT})
            if resp.status_code != 200 or "<rss" not in resp.text.lower():
                continue
            items = re.findall(r"<item>(.*?)</item>", resp.text, re.S)
            for item_xml in items:
                title_m = re.search(r"<title>(.*?)</title>", item_xml, re.S)
                link_m = re.search(r"<link>(.*?)</link>", item_xml, re.S)
                desc_m = re.search(r"<description>(.*?)</description>", item_xml, re.S)
                pub_m = re.search(r"<pubDate>(.*?)</pubDate>", item_xml, re.S)
                if not title_m or not link_m:
                    continue
                title = strip_html(title_m.group(1))
                desc = strip_html(desc_m.group(1)) if desc_m else ""
                ok, exp_label = extract_experience_requirement(title, desc)
                if not ok:
                    continue
                results.append({
                    "title": title,
                    "company": "Indeed Listing",
                    "location": fallback_loc,
                    "description": desc,
                    "url": strip_html(link_m.group(1)),
                    "source": source_label,
                    "posted_date": now_utc.strftime("%Y-%m-%d"),
                    "days_ago": 0,
                    "experience_req": exp_label,
                })
        except Exception:
            continue
    return results


def fetch_indeed_via_serpapi(max_age_days: int = 7) -> List[Dict[str, Any]]:
    """
    Fetches live Indeed-indexed openings for India & Dubai via SerpAPI Google Jobs
    when SERPAPI_KEY is configured (avoids Cloudflare blocks cleanly).
    Uses entry-level/junior queries + next_page_token pagination up to 2 pages per query,
    stopping once India and UAE targets are filled so API quota stays minimal.
    """
    api_key = (os.getenv("SERPAPI_KEY") or os.getenv("SERPAPI_API_KEY") or "").strip()
    if not api_key:
        print("[Indeed/SerpAPI] Skipped: SERPAPI_KEY is not set in environment/secrets.")
        return []

    now_utc = datetime.now(timezone.utc)
    queries = [
        # India 0-2 YOE Analyst queries
        ("Junior Data Analyst", "India", "in", "google.co.in", "India", "india"),
        ("Data Analyst", "Bengaluru, Karnataka, India", "in", "google.co.in", "Bengaluru, India", "india"),
        ("Business Analyst", "India", "in", "google.co.in", "India", "india"),
        ("Data Analyst fresher", "India", "in", "google.co.in", "India", "india"),
        ("Operations Analyst", "India", "in", "google.co.in", "India", "india"),
        # Dubai & UAE 0-2 YOE Analyst queries
        ("Data Analyst", "Dubai, United Arab Emirates", "ae", "google.ae", "Dubai, United Arab Emirates", "uae"),
        ("Business Analyst", "Dubai, United Arab Emirates", "ae", "google.ae", "Dubai, United Arab Emirates", "uae"),
        ("Junior Analyst", "Dubai, United Arab Emirates", "ae", "google.ae", "Dubai, United Arab Emirates", "uae"),
        ("Operations Analyst", "United Arab Emirates", "ae", "google.ae", "Dubai, United Arab Emirates", "uae"),
    ]
    results: List[Dict[str, Any]] = []
    seen_links = set()
    raw_total = 0
    indeed_total = 0
    india_count = 0
    uae_count = 0
    max_pages = 2

    for q, loc, gl_code, domain, fallback_loc, region_bucket in queries:
        if region_bucket == "india" and india_count >= 18:
            continue
        if region_bucket == "uae" and uae_count >= 10:
            continue

        params: Dict[str, Any] = {
            "engine": "google_jobs",
            "q": q,
            "location": loc,
            "gl": gl_code,
            "google_domain": domain,
            "hl": "en",
            "chips": "date_posted:week",
            "api_key": api_key,
        }

        for _page in range(max_pages):
            if (region_bucket == "india" and india_count >= 18) or (region_bucket == "uae" and uae_count >= 10):
                break
            try:
                resp = requests.get("https://serpapi.com/search.json", params=params, timeout=REQUEST_TIMEOUT)
                if resp.status_code != 200:
                    print(f"[Indeed/SerpAPI] query='{q}' gl='{gl_code}' HTTP {resp.status_code}: {resp.text[:160]}")
                    break
                payload = resp.json()
                if payload.get("error"):
                    print(f"[Indeed/SerpAPI] query='{q}' gl='{gl_code}' error: {payload.get('error')}")
                    break

                jobs_list = payload.get("jobs_results", [])
                raw_total += len(jobs_list)
                for job in jobs_list:
                    via = (job.get("via") or "").lower()
                    apply_opts = job.get("apply_options") or []
                    indeed_link = next(
                        (
                            o.get("link")
                            for o in apply_opts
                            if "indeed" in (o.get("title") or "").lower()
                            or "indeed" in (o.get("link") or "").lower()
                            or "indeed" in (o.get("detected_site") or "").lower()
                        ),
                        None,
                    )
                    if "indeed" not in via and not indeed_link:
                        continue
                    indeed_total += 1

                    link = indeed_link or (apply_opts[0].get("link") if apply_opts else "") or (job.get("share_link") or "")
                    if not link or link in seen_links:
                        continue
                    seen_links.add(link)

                    title = (job.get("title") or "").strip()
                    desc = strip_html(job.get("description") or "")
                    ok, exp_label = extract_experience_requirement(title, desc)
                    if not ok:
                        continue

                    posted_raw = ((job.get("detected_extensions") or {}).get("posted_at") or "today")
                    days_ago, posted_date = parse_relative_days_ago(posted_raw, now_utc)
                    if days_ago > max_age_days:
                        continue

                    raw_loc = (job.get("location") or fallback_loc).strip()
                    if raw_loc.lower() in ("anywhere", "work from home", "remote"):
                        job_loc = f"Remote ({fallback_loc})"
                    else:
                        job_loc = raw_loc

                    is_uae = region_bucket == "uae" or any(
                        k in job_loc.lower() for k in ("dubai", "uae", "united arab emirates", "abu dhabi", "sharjah")
                    )
                    region_tag = "Indeed UAE" if is_uae else "Indeed India"
                    if is_uae:
                        uae_count += 1
                    else:
                        india_count += 1

                    results.append({
                        "title": title,
                        "company": (job.get("company_name") or "Indeed Employer").strip(),
                        "location": job_loc,
                        "description": desc,
                        "url": link,
                        "source": region_tag,
                        "posted_date": posted_date,
                        "days_ago": days_ago,
                        "experience_req": exp_label,
                    })

                next_token = (payload.get("serpapi_pagination") or {}).get("next_page_token")
                if not next_token:
                    break
                params = {
                    "engine": "google_jobs",
                    "next_page_token": next_token,
                    "api_key": api_key,
                }
            except Exception as exc:
                print(f"[Indeed/SerpAPI] Exception on query='{q}': {exc}")
                break
    print(f"[Indeed/SerpAPI] Summary: raw={raw_total}, indeed_matched={indeed_total}, eligible_0_2yoe={len(results)} (india={india_count}, uae={uae_count})")
    return results


def fetch_indeed_via_jsearch(max_age_days: int = 7) -> List[Dict[str, Any]]:
    """
    Fetches live Indeed openings for India & Dubai via RapidAPI JSearch
    when RAPIDAPI_KEY is configured.
    """
    api_key = (os.getenv("RAPIDAPI_KEY") or os.getenv("JSEARCH_API_KEY") or os.getenv("RAPID_API_KEY") or "").strip()
    if not api_key:
        print("[Indeed/JSearch] Skipped: RAPIDAPI_KEY is not set in environment/secrets.")
        return []

    now_utc = datetime.now(timezone.utc)
    queries = [
        ("Data Analyst in Bengaluru India", "in", "India"),
        ("Business Analyst in India", "in", "India"),
        ("Operations Analyst in India", "in", "India"),
        ("Data Analyst in Kochi Kerala", "in", "Kochi, India"),
        ("Data Analyst in Dubai UAE", "ae", "Dubai, United Arab Emirates"),
        ("Business Analyst in Dubai UAE", "ae", "Dubai, United Arab Emirates"),
        ("Pricing Operations Analyst in Dubai UAE", "ae", "Dubai, United Arab Emirates"),
    ]
    results: List[Dict[str, Any]] = []
    seen_links = set()
    raw_total = 0
    indeed_total = 0

    for query_text, country_code, fallback_loc in queries:
        try:
            resp = requests.get(
                "https://jsearch.p.rapidapi.com/search",
                params={"query": query_text, "page": "1", "num_pages": "2", "date_posted": "week", "country": country_code},
                headers={
                    "X-RapidAPI-Key": api_key,
                    "X-RapidAPI-Host": "jsearch.p.rapidapi.com",
                },
                timeout=REQUEST_TIMEOUT,
            )
            if resp.status_code != 200:
                print(f"[Indeed/JSearch] query='{query_text}' country='{country_code}' HTTP {resp.status_code}: {resp.text[:160]}")
                continue
            items = resp.json().get("data", [])
            raw_total += len(items)
            for job in items:
                pub = (job.get("job_publisher") or "").lower()
                apply_link = (job.get("job_apply_link") or "").strip()
                apply_opts = job.get("apply_options") or []
                indeed_opt_link = next(
                    (
                        (o.get("apply_link") or "").strip()
                        for o in apply_opts
                        if "indeed" in (o.get("publisher") or "").lower()
                        or "indeed" in (o.get("apply_link") or "").lower()
                    ),
                    "",
                )
                if "indeed" not in pub and "indeed" not in apply_link.lower() and not indeed_opt_link:
                    continue
                indeed_total += 1

                final_link = indeed_opt_link or apply_link
                if not final_link or final_link in seen_links:
                    continue
                seen_links.add(final_link)

                title = (job.get("job_title") or "").strip()
                desc = strip_html(job.get("job_description") or "")
                ok, exp_label = extract_experience_requirement(title, desc)
                if not ok:
                    continue

                posted_iso = job.get("job_posted_at_datetime_utc") or ""
                if posted_iso:
                    days_ago, posted_date = parse_iso_days_ago(posted_iso, now_utc)
                elif job.get("job_posted_at_timestamp"):
                    ts_dt = datetime.fromtimestamp(int(job["job_posted_at_timestamp"]), tz=timezone.utc)
                    days_ago = max(0, (now_utc - ts_dt).days)
                    posted_date = ts_dt.strftime("%Y-%m-%d")
                else:
                    days_ago, posted_date = 0, now_utc.strftime("%Y-%m-%d")
                if days_ago > max_age_days:
                    continue

                city = job.get("job_city") or ""
                country = job.get("job_country") or ""
                loc_str = ", ".join(filter(None, [city, country])) or fallback_loc
                region_tag = "Indeed UAE" if country_code == "ae" else "Indeed India"
                results.append({
                    "title": title,
                    "company": (job.get("employer_name") or "Indeed Employer").strip(),
                    "location": loc_str,
                    "description": desc,
                    "url": final_link,
                    "source": region_tag,
                    "posted_date": posted_date,
                    "days_ago": days_ago,
                    "experience_req": exp_label,
                })
        except Exception as exc:
            print(f"[Indeed/JSearch] Exception on query='{query_text}': {exc}")
            continue
    print(f"[Indeed/JSearch] Summary: raw={raw_total}, indeed_matched={indeed_total}, eligible_0_2yoe={len(results)}")
    return results


def fetch_indeed_cached_jobs(max_age_days: int = 7) -> List[Dict[str, Any]]:
    """
    Loads browser-verified Indeed India & UAE openings cached cleanly in storage/indeed_verified_cache.json,
    filtering dynamically by max_age_days so listings expire automatically after 7 days.
    """
    cache_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        "storage",
        "indeed_verified_cache.json",
    )
    if not os.path.exists(cache_path):
        return []
    now_utc = datetime.now(timezone.utc)
    results: List[Dict[str, Any]] = []
    try:
        with open(cache_path, "r", encoding="utf-8") as fh:
            payload = json.load(fh)
        for item in payload.get("jobs", []):
            posted_date = (item.get("posted_date") or "").strip()
            days_ago, parsed_date = parse_iso_days_ago(f"{posted_date}T00:00:00+00:00", now_utc)
            if days_ago > max_age_days:
                continue
            title = (item.get("title") or "").strip()
            desc = (item.get("description") or "").strip()
            ok, exp_label = extract_experience_requirement(
                title, desc, explicit_exp=item.get("experience_req", "")
            )
            if not ok:
                continue
            results.append({
                "title": title,
                "company": (item.get("company") or "Indeed Employer").strip(),
                "location": (item.get("location") or "India").strip(),
                "description": desc,
                "url": (item.get("url") or "").strip(),
                "source": item.get("source") or "Indeed",
                "posted_date": parsed_date,
                "days_ago": days_ago,
                "experience_req": exp_label,
            })
    except Exception as exc:
        print(f"[Indeed/Cache] Error reading verified cache: {exc}")
    print(f"[Indeed/Cache] Summary: loaded={len(results)} (<= {max_age_days}d)")
    return results


def fetch_all_live_jobs(max_age_days: int = 7, cache_retention_days: int = 14) -> List[Dict[str, Any]]:
    """
    Fetches live job postings strictly from LinkedIn and Indeed across India and Dubai/UAE.
    """
    tasks = []
    all_jobs: List[Dict[str, Any]] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        tasks.append(executor.submit(fetch_linkedin_guest_jobs, max_age_days))
        tasks.append(executor.submit(fetch_indeed_rss_jobs, max_age_days))
        tasks.append(executor.submit(fetch_indeed_via_serpapi, max_age_days))
        tasks.append(executor.submit(fetch_indeed_via_jsearch, max_age_days))
        tasks.append(executor.submit(fetch_indeed_cached_jobs, cache_retention_days))

        for future in concurrent.futures.as_completed(tasks):
            try:
                batch = future.result()
                if batch:
                    all_jobs.extend(batch)
            except Exception:
                pass

    return all_jobs
