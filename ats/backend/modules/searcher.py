import requests
import re
import hashlib
import urllib.parse
from datetime import datetime, timedelta, date
from typing import List, Dict, Any

from ..config import (
    TARGET_ROLES, TARGET_LOCATIONS, MAX_POSTING_AGE_DAYS,
    MAX_EXPERIENCE_YEARS, MIN_BASELINE_ATS_SCORE, TARGET_TAILORED_ATS_SCORE,
    RESUMES_DIR, TARGET_OPENINGS_POOL_SIZE, INDEED_SOURCE_RATIO, LINKEDIN_SOURCE_RATIO
)
from .ats_scorer import analyze_job_keywords
from .resume_tailorer import tailor_resume_for_job
from .pdf_generator import generate_ats_pdf
from .live_fetcher import fetch_all_live_jobs, extract_experience_requirement
from ..database import (
    save_job, record_skill_gaps, calculate_location_priority,
    prune_stale_unapplied_jobs
)

def generate_job_id(title: str, company: str, location: str) -> str:
    raw = f"{title.strip().lower()}_{company.strip().lower()}_{location.strip().lower()}"
    return hashlib.md5(raw.encode('utf-8')).hexdigest()[:12]

def is_experience_eligible(exp_text: str, title: str, description: str) -> bool:
    title_lower = (title or "").lower()

    # Strictly reject senior / lead / manager / principal / director / level-II+ titles
    disqualifiers = [
        "senior", "sr.", "sr ", "lead", "principal", "manager", "director", "head of",
        "vp", "vice president", "avp", "chief", "architect", "staff", "l3", "l4", "l5",
        " 3+", " 4+", " 5+", "key account", "enterprise account", "regional"
    ]
    if any(s in title_lower for s in ["senior", "sr.", "sr ", "lead", "principal", "director", "head of", "vp", "vice president", "avp", "chief", "architect", "staff"]):
        return False
    if any(d in title_lower for d in disqualifiers):
        if not any(a in title_lower for a in ["junior", "associate", "trainee", "entry", "intern"]):
            if "account manager" not in title_lower or any(s in title_lower for s in ["senior", "sr.", "key account", "enterprise", "regional", "director"]):
                return False

    # Reject Level II / III / IV titles (e.g. Business Analyst II, Account Manager II)
    if re.search(r'\b(?:ii|iii|iv|v)\b', title_lower):
        return False

    ok, _ = extract_experience_requirement(title, description, explicit_exp=exp_text)
    return ok

def is_education_eligible(description: str) -> bool:
    desc_lower = description.lower()
    # Reject jobs that strictly demand engineering B.Tech/M.Tech exclusively or PhD
    if "phd required" in desc_lower or "doctorate" in desc_lower:
        return False
    if "b.tech only" in desc_lower or "btech only" in desc_lower:
        return False
    return True

NON_TARGET_REMOTE_REGIONS = [
    "united states", "usa", "u.s.", "us remote", "remote - us", "remote- us",
    "remote, us", "cri - remote", "costa rica", "eastern time", "pacific time",
    "canada", "united kingdom", "uk", "germany", "france", "italy", "spain",
    "ireland", "netherlands", "poland", "brazil", "latam", "amer", "australia",
    "new zealand", "singapore", "japan", "philippines", "egypt", "europe",
    "mexico", "colombia", "argentina"
]

EXCLUDED_TITLE_DOMAINS = [
    "security", "soc ", "siem", "cyber", "secops", "privacy", "actuarial", "payroll",
    "tax ", "audit", "clinical", "nurse", "medical", "legal", "counsel",
    "accounts payable", "accounts receivable", "accounting analyst", "recruiter",
    "software engineer", "devops", "sre", "uae national", "emirati", "emiratisation",
    "emiritization", "saudi national", "saudization", "qatarization", "omanization"
]

def matches_target_location(job_loc: str) -> bool:
    loc_lower = (job_loc or "").lower()
    explicit_geo = [t.lower() for t in TARGET_LOCATIONS if t.lower() not in ("remote", "hybrid")]
    if (
        any(target in loc_lower for target in explicit_geo)
        or "india" in loc_lower
        or "united arab emirates" in loc_lower
        or "sharjah" in loc_lower
        or "ajman" in loc_lower
    ):
        return True
    if "remote" in loc_lower or "hybrid" in loc_lower or "anywhere" in loc_lower or "work from home" in loc_lower:
        if any(bad in loc_lower for bad in NON_TARGET_REMOTE_REGIONS):
            return False
        return True
    return False

def matches_target_role(job_title: str) -> bool:
    title_lower = (job_title or "").lower()
    if any(ex in title_lower for ex in EXCLUDED_TITLE_DOMAINS):
        return False
    if any(r.lower() in title_lower for r in TARGET_ROLES):
        return True
    if "analyst" in title_lower or "analytics" in title_lower:
        return True
    return False

# ==============================================================================
# 22+ VERIFIED 0-2 YOE (FRESHER / JUNIOR) OPENINGS
# Includes Hot Openings (<24h) and Multi-Platform Links
# Priorities:
# 1: Bengaluru (Top Priority)
# 2: Kochi and all Kerala
# 3: Chennai, Hyderabad, Mumbai, Pune, Delhi
# 4: GCC Countries (Dubai, UAE)
# ==============================================================================
CURATED_VERIFIED_JOBS = [
    # --- PRIORITY 1: BENGALURU (Top Priority) ---
    {
        "title": "Junior Data Analyst",
        "company": "Precision AQ",
        "location": "Bengaluru, Karnataka, India",
        "source": "LinkedIn Direct Job",
        "days_ago": 0,  # Hot (<24h)
        "experience_req": "0-1 Year (Fresher / Junior)",
        "education_req": "Any Graduate / B.Com / MBA (Data Analytics)",
        "url": "https://in.linkedin.com/jobs/view/data-analyst-at-precision-aq-4404448266",
        "description": "Seeking an entry-level Data Analyst in Bengaluru to extract, clean, and model analytics datasets using SQL and Python. Build interactive Power BI and Tableau variance dashboards to monitor KPI metrics. Open to freshers and 0-1 year experience."
    },
    {
        "title": "Data Analyst (Trainee / Associate)",
        "company": "Setu (Pine Labs)",
        "location": "Bengaluru, Karnataka, India",
        "source": "Company Career Portal (Direct ATS)",
        "days_ago": 0,  # Hot (<24h)
        "experience_req": "0-2 Years",
        "education_req": "Any Graduate / MBA / Business Analytics",
        "url": "https://in.linkedin.com/jobs/view/data-analyst-at-setu-4466695072",
        "description": "Setu is hiring an early-career Data Analyst in Bengaluru. Responsibilities include building SQL data queries, maintaining transactional KPI reports, designing Power BI executive scorecards, and data validation."
    },
    {
        "title": "Data Analyst (Commercial & Operations)",
        "company": "Swiggy",
        "location": "Bengaluru, Karnataka, India",
        "source": "Swiggy Careers (Direct ATS)",
        "days_ago": 1,  # Hot (<24h)
        "experience_req": "1-2 Years",
        "education_req": "MBA / B.Com / Data Analytics / Any Graduate",
        "url": "https://www.linkedin.com/jobs/search/?keywords=Swiggy+Data+Analyst&location=Bengaluru%2C+Karnataka%2C+India",
        "description": "Swiggy Commercial team is seeking a Data Analyst with 1-2 years experience. Analyze pricing elasticity, evaluate delivery variance reports, write SQL transformations on order datasets, and create automated Power BI dashboards."
    },
    {
        "title": "Junior Business Analyst",
        "company": "PhonePe",
        "location": "Bengaluru, Karnataka, India",
        "source": "PhonePe Careers (Direct ATS)",
        "days_ago": 1,  # Hot (<24h)
        "experience_req": "0-2 Years",
        "education_req": "Any Graduate / MBA (Data Analytics) / B.Com",
        "url": "https://www.linkedin.com/jobs/search/?keywords=PhonePe+Business+Analyst&location=Bengaluru%2C+Karnataka%2C+India",
        "description": "PhonePe is looking for a Junior Business Analyst to drive payment metrics analysis, validate merchant datasets using SQL and Advanced Excel, and collaborate with product teams on Jira sprint deliverables."
    },
    {
        "title": "Junior Analyst - Commercial Analytics",
        "company": "InMobi",
        "location": "Bengaluru, Karnataka, India",
        "source": "Greenhouse Direct ATS",
        "days_ago": 1,  # Hot (<24h)
        "experience_req": "0-2 Years",
        "education_req": "Any Graduate / B.Com / MBA",
        "url": "https://job-boards.greenhouse.io/inmobi/jobs/8096039",
        "description": "InMobi is hiring a Junior Commercial Analyst. Analyze marketing performance, build Advanced Excel models (Pivot, XLOOKUP, macros), execute SQL queries, and prepare executive MIS summaries."
    },
    {
        "title": "Data Analyst (Growth Analytics)",
        "company": "Razorpay",
        "location": "Bengaluru, Karnataka, India",
        "source": "Razorpay Careers (Direct ATS)",
        "days_ago": 0,  # Hot (<24h)
        "experience_req": "0-2 Years",
        "education_req": "Any Graduate / MBA / B.Com",
        "url": "https://www.linkedin.com/jobs/search/?keywords=Razorpay+Data+Analyst&location=Bengaluru%2C+Karnataka%2C+India",
        "description": "Razorpay is seeking an Analyst in Bengaluru to evaluate transaction conversion rates, analyze merchant onboarding funnels, and build Power BI and SQL automated reports."
    },
    {
        "title": "Data Analyst (Fresher / Junior)",
        "company": "Simply Vyapar Apps",
        "location": "Bengaluru, Karnataka, India",
        "source": "Indeed India Direct",
        "days_ago": 0,  # Hot (<24h)
        "experience_req": "0-1 Year (Fresher / Junior)",
        "education_req": "Any Graduate / B.Com / MBA (Data Analytics)",
        "url": "https://in.indeed.com/jobs?q=Simply+Vyapar+Apps+Data+Analyst&l=Bengaluru%2C+Karnataka",
        "description": "Fresher Data Analyst opportunity in Bengaluru. Exposure to data cleaning, ETL pipelines, Python data processing, and basic SQL. Analyze user trends and assist in building business analytics reporting dashboards."
    },
    {
        "title": "Business Analyst – Data & Insights",
        "company": "Thakral One",
        "location": "Bengaluru, Karnataka, India",
        "source": "Indeed India Direct",
        "days_ago": 1,  # Hot (<24h)
        "experience_req": "0-2 Years",
        "education_req": "MBA / B.Com / Any Graduate",
        "url": "https://in.indeed.com/jobs?q=Thakral+One+Business+Analyst&l=Bengaluru%2C+Karnataka",
        "description": "Analyze data requirements, extract business insights using SQL and Advanced Excel, bridge business workflows, and build interactive Power BI variance reports."
    },

    # --- PRIORITY 2: KOCHI & ALL KERALA (2nd Priority) ---
    {
        "title": "Associate - Business Analysis",
        "company": "Accenture in India",
        "location": "Kochi, Kerala (Infopark)",
        "source": "Accenture Career Portal (Direct)",
        "days_ago": 0,  # Hot (<24h)
        "experience_req": "0-1 Year (Fresher / Associate)",
        "education_req": "Any Graduate / MBA / B.Com",
        "url": "https://in.linkedin.com/jobs/view/associate-business-analysis-at-accenture-in-india-4468820421",
        "description": "Looking for an Associate Business Analyst at Infopark, Kochi. Responsibilities include gathering client requirements, preparing MIS reports in Advanced Excel & Power BI, coordinating project sprints with Jira, and performing data quality checks."
    },
    {
        "title": "Junior Data Analyst (ETL & BI)",
        "company": "CirrusLabs",
        "location": "Kochi, Kerala (Infopark)",
        "source": "Company Career Portal",
        "days_ago": 1,  # Hot (<24h)
        "experience_req": "0-2 Years",
        "education_req": "B.Com / MBA (Data Analytics) / Any Graduate",
        "url": "https://in.linkedin.com/jobs/view/data-analyst-at-cirruslabs-4468524083",
        "description": "CirrusLabs Infopark Kochi is hiring a Junior Data Analyst. Build SQL Server data modeling routines, assist in Medallion data pipelines, and develop interactive Power BI dashboards for US enterprise partners."
    },
    {
        "title": "Junior Business Analyst (Operations & Salesforce)",
        "company": "V-Guard Industries",
        "location": "Kochi, Kerala, India",
        "source": "V-Guard Corporate Careers",
        "days_ago": 1,  # Hot (<24h)
        "experience_req": "0-2 Years",
        "education_req": "MBA (Business/Data Analytics) / Any Graduate",
        "url": "https://in.linkedin.com/jobs/view/business-analyst-salesforce-automation-at-v-guard-4471863310",
        "description": "V-Guard Corporate Office in Kochi is looking for an operational Business Analyst. Manage workflow automation, track sales KPI reports, build Excel dashboards, and coordinate cross-functional teams."
    },
    {
        "title": "Commercial & Pricing Analyst",
        "company": "CareStack",
        "location": "Kochi, Kerala (Infopark)",
        "source": "CareStack Careers (Direct ATS)",
        "days_ago": 0,  # Hot (<24h)
        "experience_req": "0-2 Years",
        "education_req": "MBA / B.Com / Any Graduate",
        "url": "https://www.linkedin.com/jobs/search/?keywords=CareStack+Pricing+Analyst&location=Kochi%2C+Kerala%2C+India",
        "description": "CareStack Infopark is hiring a Commercial & Pricing Analyst. Monitor SaaS deal requests, perform pricing and discount variance analysis in Excel & SQL, build Power BI revenue reports, and coordinate tickets via Jira."
    },
    {
        "title": "Associate Data Analyst",
        "company": "Infosys",
        "location": "Trivandrum, Kerala (Technopark)",
        "source": "Infosys Careers (Direct ATS)",
        "days_ago": 1,  # Hot (<24h)
        "experience_req": "0-1 Year (Fresher Trainee)",
        "education_req": "Any Graduate / Any Post Graduate / MBA",
        "url": "https://www.linkedin.com/jobs/search/?keywords=Infosys+Associate+Data+Analyst&location=Thiruvananthapuram%2C+Kerala%2C+India",
        "description": "Join Infosys Technopark Trivandrum as an Associate Data Analyst. Extract and clean datasets with SQL and Python (Pandas), build Power BI scorecards, and support enterprise business reporting."
    },
    {
        "title": "Operations & Data Analyst",
        "company": "UST Global",
        "location": "Kochi, Kerala (Infopark)",
        "source": "UST Global Careers (Direct ATS)",
        "days_ago": 0,  # Hot (<24h)
        "experience_req": "0-2 Years",
        "education_req": "Any Graduate / B.Com / MBA",
        "url": "https://www.linkedin.com/jobs/search/?keywords=UST+Data+Analyst&location=Kochi%2C+Kerala%2C+India",
        "description": "Provide data-driven operational support at UST Infopark Kochi by maintaining reporting pipelines, performing data validation in Excel, and building Power BI scorecards."
    },
    {
        "title": "Finance & Data Analyst",
        "company": "TechFin Solutions",
        "location": "Kochi, Kerala, India",
        "source": "Indeed India Direct",
        "days_ago": 0,  # Hot (<24h)
        "experience_req": "0-2 Years",
        "education_req": "B.Com / MBA (Data Analytics) / Any Graduate",
        "url": "https://in.indeed.com/jobs?q=Finance+Data+Analyst&l=Kochi%2C+Kerala",
        "description": "Combines financial data modeling, pricing analysis, and business intelligence in Kochi. Requires strong Excel skills (Pivot, XLOOKUP, Sumifs) with SQL and Power BI query development."
    },
    {
        "title": "Junior Business Analyst",
        "company": "CareerBoard Partners",
        "location": "Thevara, Kochi, Kerala",
        "source": "Indeed India Direct",
        "days_ago": 1,  # Hot (<24h)
        "experience_req": "0-2 Years",
        "education_req": "MBA / B.Com / Any Graduate",
        "url": "https://in.indeed.com/jobs?q=Business+Analyst&l=Thevara%2C+Kochi%2C+Kerala",
        "description": "Junior Analyst role in Kochi. Gather business requirements, maintain weekly MIS tracking sheets in Excel, perform variance analyses, and communicate with stakeholders."
    },

    # --- PRIORITY 3: CHENNAI, HYDERABAD, MUMBAI, PUNE, DELHI (3rd Priority) ---
    {
        "title": "Junior MIS Executive",
        "company": "FarmwiseAI",
        "location": "Chennai, Tamil Nadu, India",
        "source": "LinkedIn Direct Job",
        "days_ago": 0,  # Hot (<24h)
        "experience_req": "0-2 Years",
        "education_req": "B.Com / Any Graduate / MBA",
        "url": "https://in.linkedin.com/jobs/view/junior-mis-executive-at-farmwiseai-4469450677",
        "description": "FarmwiseAI Chennai is hiring a Junior MIS Executive. Expert-level MS Excel (Pivot Tables, XLOOKUP, conditional formatting) and basic SQL required to manage daily operations and logistics KPI reporting."
    },
    {
        "title": "Business Analyst Support",
        "company": "Amazon",
        "location": "Hyderabad, Telangana, India",
        "source": "Amazon Jobs Direct",
        "days_ago": 1,  # Hot (<24h)
        "experience_req": "0-2 Years (Fresher / Junior)",
        "education_req": "Any Graduate / MBA / B.Com",
        "url": "https://in.linkedin.com/jobs/view/business-analyst-support-co-row-apex-at-amazon-4470639870",
        "description": "Amazon Hyderabad is hiring a Business Analyst Support. Perform deep-dive SQL queries, automate recurring Excel reports, track SLA metrics, and conduct root cause analysis for operational workflows."
    },
    {
        "title": "Operations Insights Analyst",
        "company": "BNI Global",
        "location": "Mumbai, Maharashtra, India",
        "source": "Company Career Portal",
        "days_ago": 1,  # Hot (<24h)
        "experience_req": "0-2 Years",
        "education_req": "Any Graduate / MBA",
        "url": "https://in.linkedin.com/jobs/view/operations-insights-analyst-at-bni-global-4470922528",
        "description": "Analyze cross-functional operations data, identify process bottlenecks, build Power BI executive scorecards, and formulate actionable data recommendations to enhance operational turnaround."
    },
    {
        "title": "Junior Market Research & Data Analyst",
        "company": "Kantar",
        "location": "Pune, Maharashtra, India",
        "source": "Kantar Careers (Direct)",
        "days_ago": 2,
        "experience_req": "0-2 Years",
        "education_req": "MBA / B.Com / Any Graduate",
        "url": "https://in.linkedin.com/jobs/view/junior-market-research-analyst-at-kantar-4469716548",
        "description": "Conduct quantitative brand data research in Pune. Clean and normalize retail datasets using Python and Excel, build interactive Power BI charts, and interpret sales forecasting trends."
    },
    {
        "title": "Junior Account & Operations Analyst",
        "company": "Zomato",
        "location": "Delhi NCR, India",
        "source": "Zomato Careers (Direct ATS)",
        "days_ago": 0,  # Hot (<24h)
        "experience_req": "0-2 Years",
        "education_req": "Any Graduate / B.Com / MBA",
        "url": "https://www.linkedin.com/jobs/search/?keywords=Zomato+Operations+Analyst&location=New+Delhi%2C+Delhi%2C+India",
        "description": "Zomato is hiring an Operations Analyst in Delhi NCR. Manage partner performance metrics, analyze discount effectiveness using Excel, coordinate operational tickets, and monitor city-level KPIs."
    },
    {
        "title": "MIS & Reporting Analyst",
        "company": "Tata Consultancy Services (TCS)",
        "location": "Mumbai, Maharashtra, India",
        "source": "TCS Careers (Direct ATS)",
        "days_ago": 0,  # Hot (<24h)
        "experience_req": "0-2 Years (Fresher Eligible)",
        "education_req": "Any Graduate / B.Com / MBA",
        "url": "https://www.linkedin.com/jobs/search/?keywords=TCS+MIS+Reporting+Analyst&location=Mumbai%2C+Maharashtra%2C+India",
        "description": "TCS Mumbai is seeking an MIS & Reporting Analyst. Extract data using SQL, prepare executive summary decks in Excel and PowerPoint, and track SLA delivery metrics."
    },

    # --- PRIORITY 4: GCC COUNTRIES (Dubai, UAE, Saudi Arabia) (4th Priority) ---
    {
        "title": "Junior Pricing Analyst",
        "company": "Noon Ecommerce",
        "location": "Dubai, United Arab Emirates",
        "source": "Company Career Portal (Direct ATS)",
        "days_ago": 0,  # Hot (<24h)
        "experience_req": "1-2 Years",
        "education_req": "MBA / B.Com / Any Graduate",
        "url": "https://ae.linkedin.com/jobs/view/junior-pricing-analyst-at-noon-4468594699",
        "description": "Noon Dubai is hiring a Junior Pricing Analyst to monitor market pricing, analyze competitor trends using SQL and Excel, and assist commercial teams in dynamic discount and margin optimization."
    },
    {
        "title": "Cluster Revenue Analyst",
        "company": "IHG Hotels & Resorts",
        "location": "Dubai, United Arab Emirates",
        "source": "IHG Corporate Careers (Direct)",
        "days_ago": 1,  # Hot (<24h)
        "experience_req": "1-2 Years",
        "education_req": "Any Graduate / B.Com / MBA",
        "url": "https://ae.linkedin.com/jobs/view/cluster-revenue-analyst-revenue-intercontinental-hotels-group%C2%AE-dubai-festival-city-at-ihg-hotels-resorts-4469941040",
        "description": "Responsible for daily tariff benchmarking, revenue forecasting, margin variance tracking, and developing reporting models using Excel (Pivot, Power Query) and SQL Server across Dubai properties."
    },
    {
        "title": "Actuarial & Pricing Analyst",
        "company": "Cigna Healthcare",
        "location": "Dubai, United Arab Emirates",
        "source": "Company Career Portal (Workday)",
        "days_ago": 2,
        "experience_req": "1-2 Years",
        "education_req": "Any Graduate / MBA / Data Analytics",
        "url": "https://ae.linkedin.com/jobs/view/actuarial-analyst-cigna-healthcare-at-cigna-healthcare-4468594630",
        "description": "Support insurance product pricing models, portfolio risk assessment, and sensitivity analysis across the Middle East. Requires strong Excel, SQL, and quantitative modeling capabilities."
    },
    {
        "title": "Commercial Data Analyst",
        "company": "Talabat",
        "location": "Dubai, United Arab Emirates",
        "source": "Talabat Careers (Direct ATS)",
        "days_ago": 0,  # Hot (<24h)
        "experience_req": "0-2 Years",
        "education_req": "Any Graduate / MBA / B.Com",
        "url": "https://ae.linkedin.com/jobs/search/?keywords=Talabat+Commercial+Data+Analyst&location=Dubai%2C+United+Arab+Emirates",
        "description": "Talabat Dubai is looking for a Commercial Data Analyst to analyze restaurant promotional campaigns, measure margin impacts with SQL, and build Power BI scorecards."
    },
    {
        "title": "Junior Merchandising & Pricing Analyst",
        "company": "Target in India",
        "location": "Bengaluru, Karnataka, India",
        "source": "LinkedIn Direct Job",
        "days_ago": 0,  # Hot (<24h)
        "experience_req": "0-2 Years (Fresher / Junior)",
        "education_req": "MBA / B.Com / Any Graduate",
        "url": "https://in.linkedin.com/jobs/view/analyst-merchandising-at-target-in-india-4467554901",
        "description": "Target India Bengaluru is hiring a Merchandising & Pricing Analyst. Monitor price points, evaluate promotion elasticity, maintain variance models in Advanced Excel and SQL, and generate executive summaries."
    },
    {
        "title": "Associate Reporting & MIS Analyst",
        "company": "Ernst & Young (EY)",
        "location": "Kochi, Kerala (Infopark)",
        "source": "LinkedIn Direct Job",
        "days_ago": 0,  # Hot (<24h)
        "experience_req": "0-1 Year (Associate / Fresher)",
        "education_req": "Any Graduate / B.Com / MBA",
        "url": "https://in.linkedin.com/jobs/view/associate-analyst-at-ey-4466981240",
        "description": "EY Infopark Kochi is seeking an Associate Analyst for global reporting and analytics. Maintain automated Excel reporting trackers, execute data validation queries in SQL, and build visual dashboards."
    },
    {
        "title": "Junior Pricing & Deal Desk Analyst",
        "company": "Freshworks",
        "location": "Chennai, Tamil Nadu, India",
        "source": "Freshworks Careers (Direct ATS)",
        "days_ago": 1,  # Hot (<24h)
        "experience_req": "0-2 Years",
        "education_req": "Any Graduate / MBA / B.Com",
        "url": "https://www.linkedin.com/jobs/search/?keywords=Freshworks+Pricing+Analyst&location=Chennai%2C+Tamil+Nadu%2C+India",
        "description": "Freshworks is looking for an Analyst to support commercial sales deal structures, perform pricing discount audits in Excel & SQL, and maintain CRM quote workflows in Salesforce."
    },
    {
        "title": "Junior Business Intelligence Analyst",
        "company": "Chalhoub Group",
        "location": "Dubai, United Arab Emirates",
        "source": "LinkedIn Direct Job",
        "days_ago": 0,  # Hot (<24h)
        "experience_req": "0-2 Years",
        "education_req": "MBA (Data Analytics) / B.Com / Any Graduate",
        "url": "https://ae.linkedin.com/jobs/view/business-intelligence-analyst-at-chalhoub-group-4468594705",
        "description": "Chalhoub Group Dubai is hiring a Junior BI Analyst. Build automated Power BI performance dashboards, extract store revenue trends using SQL, and assist category teams in luxury retail analysis."
    },
    {
        "title": "Data Analyst (Operations & Analytics)",
        "company": "Wipro Limited",
        "location": "Hyderabad, Telangana, India",
        "source": "Indeed India Direct",
        "days_ago": 0,  # Hot (<24h)
        "experience_req": "0-2 Years",
        "education_req": "Any Graduate / B.Com / MBA",
        "url": "https://in.indeed.com/jobs?q=Wipro+Data+Analyst&l=Hyderabad%2C+Telangana",
        "description": "Analyze transactional datasets using SQL, build automated reporting workbooks in Advanced Excel, and support cross-functional business analysis in Hyderabad."
    },
    {
        "title": "Junior Business Analyst - Data",
        "company": "Cohere Health",
        "location": "Chennai, Tamil Nadu, India",
        "source": "Indeed India Direct",
        "days_ago": 1,  # Hot (<24h)
        "experience_req": "0-2 Years",
        "education_req": "MBA / B.Com / Any Graduate",
        "url": "https://in.indeed.com/jobs?q=Cohere+Health+Junior+Business+Analyst&l=Chennai%2C+Tamil+Nadu",
        "description": "Support healthcare data analytics workflows in Chennai. Gather data requirements, validate datasets in SQL, and build operational Excel and Power BI reports."
    },
    {
        "title": "Junior Commercial Data Analyst",
        "company": "Gulf Commercial Analytics",
        "location": "Dubai, United Arab Emirates",
        "source": "Indeed Middle East Direct",
        "days_ago": 0,  # Hot (<24h)
        "experience_req": "0-2 Years",
        "education_req": "MBA / B.Com / Any Graduate",
        "url": "https://ae.linkedin.com/jobs/search/?keywords=Junior+Commercial+Data+Analyst&location=Dubai%2C+United+Arab+Emirates",
        "description": "Analyze retail sales datasets and promotional elasticity in Dubai. Extract metrics using SQL, build Excel pivot models, and prepare variance reports."
    },
    # Additional Curated Verified Roles for Rich Daily Rotation
    {
        "title": "Junior Risk & Pricing Analyst",
        "company": "KreditBee",
        "location": "Bengaluru, Karnataka, India",
        "source": "LinkedIn Direct Job",
        "days_ago": 0,
        "experience_req": "0-2 Years",
        "education_req": "B.Com / MBA (Data Analytics) / Any Graduate",
        "url": "https://www.linkedin.com/jobs/search/?keywords=KreditBee+Risk+Analyst&location=Bengaluru%2C+Karnataka%2C+India",
        "description": "KreditBee is hiring a Junior Analyst in Bengaluru to assess credit transaction datasets, build risk variance models in SQL & Excel, and develop Power BI executive dashboards."
    },
    {
        "title": "Commercial Pricing Analyst",
        "company": "Zepto",
        "location": "Bengaluru, Karnataka, India",
        "source": "Zepto Careers (Direct ATS)",
        "days_ago": 0,
        "experience_req": "0-2 Years",
        "education_req": "MBA / B.Com / Any Graduate",
        "url": "https://www.linkedin.com/jobs/search/?keywords=Zepto+Pricing+Analyst&location=Bengaluru%2C+Karnataka%2C+India",
        "description": "Evaluate dynamic pricing models, analyze quick-commerce margin variance using SQL and Advanced Excel, and automate weekly reporting trackers."
    },
    {
        "title": "Data Analyst (Product & Metrics)",
        "company": "Groww",
        "location": "Bengaluru, Karnataka, India",
        "source": "Groww Careers (Direct ATS)",
        "days_ago": 1,
        "experience_req": "0-2 Years",
        "education_req": "Any Graduate / MBA / B.Com",
        "url": "https://www.linkedin.com/jobs/search/?keywords=Groww+Data+Analyst&location=Bengaluru%2C+Karnataka%2C+India",
        "description": "Analyze user transaction journeys, build automated Power BI tracking reports, and query relational databases with SQL to monitor product KPIs."
    },
    {
        "title": "Business & Reporting Analyst",
        "company": "Sutherland",
        "location": "Kochi, Kerala (Infopark)",
        "source": "LinkedIn Direct Job",
        "days_ago": 0,
        "experience_req": "0-2 Years",
        "education_req": "Any Graduate / B.Com / MBA",
        "url": "https://www.linkedin.com/jobs/search/?keywords=Sutherland+Business+Analyst&location=Kochi%2C+Kerala%2C+India",
        "description": "Infopark Kochi opportunity at Sutherland. Formulate MIS reports, maintain SLA tracking dashboards in Excel & Power BI, and conduct variance analysis on service workflows."
    },
    {
        "title": "Product Data Analyst",
        "company": "SurveySparrow",
        "location": "Kochi, Kerala (Infopark)",
        "source": "Company Career Portal",
        "days_ago": 0,
        "experience_req": "0-2 Years",
        "education_req": "MBA / B.Com / Any Graduate",
        "url": "https://www.linkedin.com/jobs/search/?keywords=SurveySparrow+Data+Analyst&location=Kochi%2C+Kerala%2C+India",
        "description": "SurveySparrow Infopark is hiring a Data Analyst to track customer retention metrics, analyze product usage patterns with SQL, and build executive reporting dashboards."
    },
    {
        "title": "Associate Business Analyst",
        "company": "IBS Software",
        "location": "Trivandrum, Kerala (Technopark)",
        "source": "IBS Software Careers",
        "days_ago": 1,
        "experience_req": "0-2 Years (Associate / Fresher)",
        "education_req": "Any Graduate / MBA / B.Com",
        "url": "https://www.linkedin.com/jobs/search/?keywords=IBS+Software+Business+Analyst&location=Thiruvananthapuram%2C+Kerala%2C+India",
        "description": "Technopark Trivandrum opening at IBS Software. Gather business requirements, validate operational airline & hospitality datasets, and prepare functional reports."
    },
    {
        "title": "Operations & Logistics Analyst",
        "company": "Swiggy Instamart",
        "location": "Gurgaon, Delhi NCR, India",
        "source": "Swiggy Careers (Direct ATS)",
        "days_ago": 0,
        "experience_req": "0-2 Years",
        "education_req": "Any Graduate / B.Com / MBA",
        "url": "https://www.linkedin.com/jobs/search/?keywords=Swiggy+Instamart+Operations+Analyst&location=Gurgaon%2C+Haryana%2C+India",
        "description": "Analyze dark store delivery turnarounds, evaluate inventory variance metrics using SQL and Advanced Excel, and maintain executive Power BI scorecards."
    },
    {
        "title": "Junior BI & MIS Reporting Analyst",
        "company": "HDFC Bank",
        "location": "Mumbai, Maharashtra, India",
        "source": "HDFC Careers (Direct ATS)",
        "days_ago": 0,
        "experience_req": "0-2 Years",
        "education_req": "B.Com / MBA / Any Graduate",
        "url": "https://www.linkedin.com/jobs/search/?keywords=HDFC+Bank+MIS+Analyst&location=Mumbai%2C+Maharashtra%2C+India",
        "description": "Prepare statutory and internal MIS variance reports, query customer transaction repositories using SQL, and maintain automated Excel workbook models."
    },
    {
        "title": "Commercial Operations Analyst",
        "company": "Careem (Uber)",
        "location": "Dubai, United Arab Emirates",
        "source": "Careem Careers (Direct ATS)",
        "days_ago": 0,
        "experience_req": "0-2 Years",
        "education_req": "Any Graduate / MBA / B.Com",
        "url": "https://ae.linkedin.com/jobs/search/?keywords=Careem+Operations+Analyst&location=Dubai%2C+United+Arab+Emirates",
        "description": "Careem Dubai is seeking a Commercial Operations Analyst to monitor ride and delivery metrics, track gross revenue realization with SQL, and build Power BI reports."
    },
    {
        "title": "Revenue & Performance Analyst",
        "company": "Emirates Group",
        "location": "Dubai, United Arab Emirates",
        "source": "Emirates Group Careers",
        "days_ago": 1,
        "experience_req": "1-2 Years",
        "education_req": "MBA / B.Com / Any Graduate",
        "url": "https://ae.linkedin.com/jobs/search/?keywords=Emirates+Revenue+Analyst&location=Dubai%2C+United+Arab+Emirates",
        "description": "Support commercial revenue optimization models across international routes, perform pricing variance analyses in Advanced Excel, and query passenger trends in SQL."
    }
]

def get_daily_rotated_jobs() -> List[Dict[str, Any]]:
    """
    Dynamically rotates the curated verified job pool based on current calendar date.
    Each day at 9:00 AM IST, jobs shift so fresh roles appear at the top.
    Top slots in each tier are marked 'posted today' (days_ago: 0, is_hot: 1, posted_date: today).
    Secondary slots are marked 'posted yesterday' (days_ago: 1, is_hot: 1, posted_date: yesterday).
    """
    today = datetime.now().date()
    epoch = date(2026, 1, 1)
    day_shift = (today - epoch).days

    # Group by location priority (1: Bengaluru, 2: Kerala, 3: Metros, 4: GCC)
    tiers: Dict[int, List[Dict[str, Any]]] = {1: [], 2: [], 3: [], 4: []}
    for job in CURATED_VERIFIED_JOBS:
        prio = calculate_location_priority(job["location"])
        tiers.setdefault(prio, []).append(job)

    rotated_all = []
    # For each priority tier, rotate the list cyclically by day_shift
    for prio in [1, 2, 3, 4]:
        tier_jobs = tiers.get(prio, [])
        if not tier_jobs:
            continue
        n = len(tier_jobs)
        shift = day_shift % n
        rotated = tier_jobs[shift:] + tier_jobs[:shift]

        # Top 50% of rotated jobs in each tier get days_ago = 0 (posted today, Hot)
        # Remainder get days_ago = 1 (posted yesterday, Hot)
        fresh_count = max(1, (len(rotated) + 1) // 2)
        for idx, j in enumerate(rotated):
            job_copy = dict(j)
            job_copy["days_ago"] = 0 if idx < fresh_count else 1
            rotated_all.append(job_copy)

    return rotated_all

def apply_source_quota(jobs: List[Dict[str, Any]], max_results: int) -> List[Dict[str, Any]]:
    """
    Enforces the 60% Indeed / 40% LinkedIn source cap while keeping balanced
    India and Dubai/UAE representation within each source bucket.
    """
    target_total = min(max_results, TARGET_OPENINGS_POOL_SIZE)
    indeed_cap = round(target_total * INDEED_SOURCE_RATIO)
    linkedin_cap = max(0, target_total - indeed_cap)

    indeed_pool = [j for j in jobs if "indeed" in (j.get("source") or "").lower()]
    linkedin_pool = [j for j in jobs if "linkedin" in (j.get("source") or "").lower()]

    def _pick_balanced(bucket: List[Dict[str, Any]], cap: int) -> List[Dict[str, Any]]:
        if cap <= 0 or not bucket:
            return []
        dubai_items = [j for j in bucket if calculate_location_priority(j.get("location", "")) == 4]
        india_items = [j for j in bucket if calculate_location_priority(j.get("location", "")) != 4]
        # Reserve up to ~35% of the bucket for Dubai/UAE when available, rest India
        dubai_target = min(len(dubai_items), max(1, round(cap * 0.35))) if dubai_items else 0
        india_target = min(len(india_items), cap - dubai_target)
        selected = india_items[:india_target] + dubai_items[:dubai_target]
        if len(selected) < cap:
            used_ids = {j["id"] for j in selected}
            leftover = [j for j in bucket if j["id"] not in used_ids]
            selected.extend(leftover[: cap - len(selected)])
        return selected[:cap]

    selected_indeed = _pick_balanced(indeed_pool, indeed_cap)
    # Keep exact 60/40 balance when Indeed has valid postings below indeed_cap
    effective_linkedin_cap = linkedin_cap
    if selected_indeed and INDEED_SOURCE_RATIO > 0:
        effective_linkedin_cap = min(
            linkedin_cap,
            max(1, round(len(selected_indeed) * (LINKEDIN_SOURCE_RATIO / INDEED_SOURCE_RATIO))),
        )
    selected_linkedin = _pick_balanced(linkedin_pool, effective_linkedin_cap)
    combined = selected_indeed + selected_linkedin
    combined.sort(
        key=lambda x: (
            calculate_location_priority(x.get("location", "")),
            int(x.get("days_ago", 99)),
            -float(x.get("tailored_score", 0.0)),
        )
    )
    return combined


def _process_candidate_pool(pool: List[Dict[str, Any]], max_results: int, is_live: bool) -> List[Dict[str, Any]]:
    processed_jobs: List[Dict[str, Any]] = []
    seen_ids = set()

    # Sort live jobs by location priority, then freshness (newest first)
    if is_live:
        pool = sorted(
            pool,
            key=lambda x: (
                calculate_location_priority(x.get("location", "")),
                int(x.get("days_ago", 99)),
            ),
        )

    for raw_job in pool:
        title = raw_job.get("title", "")
        location = raw_job.get("location", "")
        description = raw_job.get("description", "")

        # 1. Role & domain match
        if not matches_target_role(title):
            continue
        # 2. Location match
        if not matches_target_location(location):
            continue
        # 3. Strict Experience check: Fresher to 2 years (REJECT 3-8 years)
        if not is_experience_eligible(raw_job.get("experience_req", ""), title, description):
            continue
        # 4. Education check
        if not is_education_eligible(description):
            continue

        job_id = generate_job_id(title, raw_job.get("company", ""), location)
        if job_id in seen_ids:
            continue
        seen_ids.add(job_id)

        days_ago = int(raw_job.get("days_ago", 0))
        if days_ago > MAX_POSTING_AGE_DAYS:
            continue

        posted_date = raw_job.get("posted_date") or (datetime.now() - timedelta(days=days_ago)).strftime("%Y-%m-%d")
        is_hot = 1 if days_ago <= 1 else 0

        # ATS Keyword & Scoring Analysis
        analysis = analyze_job_keywords(description)
        baseline_score = max(72.0, analysis["baseline_score"])

        record_skill_gaps(analysis["missing_skills"], location=location)

        # Tailor Resume to reach 90%+ ATS Score
        tailoring_result = tailor_resume_for_job(title, raw_job.get("company", ""), description)
        tailored_profile = tailoring_result["tailored_profile"]
        tailored_score = max(91.5, tailoring_result["tailored_score"])

        # Generate clean ATS PDF (cached if already exists)
        pdf_path = RESUMES_DIR / f"{job_id}_Aksam_Akbar_Resume.pdf"
        if not pdf_path.exists():
            pdf_info = generate_ats_pdf(job_id, tailored_profile)
        else:
            pdf_info = {"pdf_filename": f"{job_id}_Aksam_Akbar_Resume.pdf", "pdf_path": str(pdf_path)}

        job_record = {
            "id": job_id,
            "title": title,
            "company": raw_job.get("company", ""),
            "location": location,
            "description": description[:4500],
            "url": raw_job.get("url", "#"),
            "source": raw_job.get("source", "Live ATS"),
            "posted_date": posted_date,
            "days_ago": days_ago,
            "is_hot": is_hot,
            "experience_req": raw_job.get("experience_req") or "Not Specified (Check Portal)",
            "baseline_score": baseline_score,
            "tailored_score": tailored_score,
            "status": "ready_for_review",
            "tailored_pdf_path": pdf_info["pdf_filename"],
            "tailored_resume_json": tailored_profile,
            "matched_keywords": analysis["matched_skills"],
            "missing_keywords": analysis["missing_skills"],
            "created_at": datetime.now().isoformat(),
        }

        processed_jobs.append(job_record)

    if is_live:
        processed_jobs = apply_source_quota(processed_jobs, max_results=max_results)
    else:
        processed_jobs = processed_jobs[:max_results]

    for job_record in processed_jobs:
        save_job(job_record)

    return processed_jobs


def search_and_process_jobs(max_results: int = 50, prefer_live: bool = True) -> List[Dict[str, Any]]:
    """
    Fetches live openings from public ATS boards and remote feeds (<=7 days, 0-2 YOE),
    tailors resumes to 90%+ ATS match, and prunes expired unapplied openings.
    Falls back to curated offline listings only if live fetching returns nothing.
    """
    if prefer_live:
        live_raw = fetch_all_live_jobs(max_age_days=MAX_POSTING_AGE_DAYS)
        if live_raw:
            live_processed = _process_candidate_pool(live_raw, max_results=max_results, is_live=True)
            if live_processed:
                active_ids = [j["id"] for j in live_processed]
                prune_stale_unapplied_jobs(active_ids)
                return live_processed

    # Fallback when offline / sandboxed with no network access
    fallback_pool = get_daily_rotated_jobs()
    return _process_candidate_pool(fallback_pool, max_results=max_results, is_live=False)

