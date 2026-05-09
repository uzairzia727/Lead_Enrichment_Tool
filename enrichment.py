"""
enrichment.py — Lead Enrichment Bot
=====================================
Scrapes public pages (websites, job boards, Google) to find leads,
then uses Groq (free LLaMA 3) to extract structured data.
Finally pushes results to Google Sheets via sheets.py.

SETUP:
  pip install playwright beautifulsoup4 requests groq
  playwright install chromium

API KEYS NEEDED (all free):
  - Groq: https://console.groq.com  → free 14,400 req/day
  - SerpAPI: https://serpapi.com    → 100 free searches/month
"""
from dotenv import load_dotenv
load_dotenv()  # This line is CRITICAL
import os, re, time, json, random
import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright
import groq

from sheets import add_lead   # push directly to Google Sheets

# ── CONFIG ────────────────────────────────────────────────────────────────────
GROQ_API_KEY   = os.getenv("GROQ_API_KEY", "your_groq_key_here")
SERP_API_KEY   = os.getenv("SERP_API_KEY", "your_serpapi_key_here")

GROQ_MODEL = "xxxxxxxxxxxxxxxxx"
REQUEST_DELAY  = (3, 8)      # random seconds between requests (be polite)

# Industries / pain points to search for
SEARCH_QUERIES = [
    "top automation startups in London 2026",
    "manufacturing companies needing digital transformation",
    "new logistics companies in the world 2024-2026",
    "e-commerce businesses using outdated tech",
    "hiring automation consultant"
    'site:indeed.com "automation consultant" jobs',
    'site:linkedin.com/jobs "digital transformation" London',
    '"looking for IT consultant" startup reddit.com',
    '"budget approved" CRM implementation 2024',
    'site:facebook.com "hiring" "data analyst" small business'
]
groq_client = groq.Groq(api_key=GROQ_API_KEY)

# ── HELPERS ───────────────────────────────────────────────────────────────────
def _sleep():
    """Polite delay between requests."""
    t = random.uniform(*REQUEST_DELAY)
    time.sleep(t)


def _clean(text: str) -> str:
    return " ".join(text.split())[:4000]   # limit tokens sent to Groq


# ── AI EXTRACTION ─────────────────────────────────────────────────────────────
def extract_lead_with_ai(raw_text: str, source_url: str = "") -> dict | None:
   
    """
    Sends raw page text to Groq LLaMA 3.
    Returns a structured lead dict or None if not useful.
    """
    prompt = f"""
You are a lead extraction assistant. Analyze the following text scraped from a business website or job posting.
Extract ALL available information and return ONLY valid JSON (no markdown, no explanation).

Return this exact structure:
{{
  "company": "company name or empty string",
  "website": "website URL or empty string",
  "industry": "industry sector or empty string",
  "gap_identified": "what problem/need does this company have? be specific",
  "sales_pitch": "one sentence pitch for an IT/automation/data service provider",
  "phone": "phone number with country code or empty string",
  "email": "email address or empty string",
  "linkedin": "linkedin company URL or empty string",
  "is_useful_lead": true or false
  
}}

Source URL: {source_url}
Text:
{raw_text[:3000]}
"""
    try:
        res = groq_client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1
        )
        raw = res.choices[0].message.content.strip()
        
        # FIX: Find the JSON block using regex to ignore "Extra Data"
        json_match = re.search(r'(\{.*\})', raw, re.DOTALL)
        if json_match:
            raw = json_match.group(1)
            
        data = json.loads(raw)
        if data.get("company"):
            return data
    except Exception as e:
        print(f"⚠️ AI extraction error: {e}")
    return None


# ── STATIC SCRAPER (BeautifulSoup) ────────────────────────────────────────────
def scrape_static(url: str) -> str | None:
    """Fetch and parse a static HTML page."""
    headers = {"User-Agent": "Mozilla/5.0 (compatible; LeadBot/1.0)"}
    try:
        resp = requests.get(url, headers=headers, timeout=10)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        # Remove scripts, styles, navs
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        return _clean(soup.get_text(separator=" "))
    except Exception as e:
        print(f"⚠️  Static scrape failed [{url}]: {e}")
        return None


# ── DYNAMIC SCRAPER (Playwright — for JS-heavy sites) ─────────────────────────
def scrape_dynamic(url: str) -> str | None:
    """
    Uses a headless browser for JavaScript-rendered pages.
    Handles cookie banners automatically.
    Does NOT bypass authentication — only visits public pages.
    """
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            ctx = browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                viewport={"width": 1280, "height": 800}
            )
            page = ctx.new_page()
            page.goto(url, timeout=20000, wait_until="domcontentloaded")
            _sleep()

            # Try to dismiss cookie banners
            for selector in ["button:has-text('Accept')", "button:has-text('OK')", "#cookie-accept"]:
                try:
                    page.click(selector, timeout=2000)
                except:
                    pass

            text = page.inner_text("body")
            browser.close()
            return _clean(text)
    except Exception as e:
        print(f"⚠️  Dynamic scrape failed [{url}]: {e}")
        return None


# ── CONTACT EXTRACTION (regex fallback) ───────────────────────────────────────
def extract_contacts_regex(text: str) -> dict:
    """Regex-based fallback to find emails and phones directly."""
    emails = re.findall(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", text)
    phones = re.findall(r"\+?[\d][\d\s\-().]{7,15}\d", text)
    return {
        "email": emails[0] if emails else "",
        "phone": phones[0] if phones else ""
    }


# ── GOOGLE SEARCH VIA SERPAPI ─────────────────────────────────────────────────
def google_search(query: str, num=5) -> list[str]:
    try:
        resp = requests.get(
            "https://serpapi.com/search",
            params={
                "q": query,
                "api_key": SERP_API_KEY,
                "num": num,
                "engine": "google", # Explicitly set engine
                "google_domain": "google.com",
                "gl": "us", # Set location to US for better job results
                "hl": "en"
            },
            timeout=15
        )
        data = resp.json()
        
        # Add a debug print to see what SerpAPI is actually finding
        if "error" in data:
            print(f"❌ SerpAPI Account Error: {data['error']}")
            return []

        urls = [r["link"] for r in data.get("organic_results", []) if "link" in r]
        print(f"🔎 Found {len(urls)} URLs for query: {query}")
        return urls
    except Exception as e:
        print(f"⚠️ SerpAPI error: {e}")
        return []


# ── JOB BOARD SCRAPER (Indeed / Glassdoor public listings) ───────────────────
def scrape_indeed_jobs(keyword: str):
    print(f"🕵️ Searching Indeed for: {keyword}")
    with sync_playwright() as p:
        # Using 'chrome' channel makes it look like a standard install
        browser = p.chromium.launch(headless=True, channel="chrome")
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        )
        page = context.new_page()
        
        # Add a random delay to avoid rapid-fire detection
        url = f"https://www.indeed.com/jobs?q={keyword.replace(' ', '+')}&l="
        try:
            page.goto(url, wait_until="networkidle", timeout=60000)
            time.sleep(random.uniform(5, 10)) # Be very patient
            
            # Instead of scraping the whole page, find the job cards
            # and extract the 'companyName' text
            job_cards = page.locator(".jobsearch-ResultsList > li").all()
            found_leads = []
            
            for card in job_cards[:5]: # Limit to top 5 to stay under the radar
                try:
                    company = card.locator(".companyName").inner_text()
                    # Indeed often hides links, but we can search the company later
                    found_leads.append({"company": company, "gap": f"Hiring for {keyword}"})
                except:
                    continue
            
            browser.close()
            return found_leads
        except Exception as e:
            print(f"⚠️ Indeed block detected: {e}")
            return []


# ── LINKEDIN PUBLIC PAGES (No login) ─────────────────────────────────────────
def scrape_linkedin_company_page(company_url: str) -> str | None:
    """
    Scrapes publicly visible LinkedIn company page info.
    Only works on pages visible without login.
    Does NOT attempt to bypass login walls.
    """
    if "linkedin.com/company/" not in company_url:
        return None
    print(f"🔍 Scraping LinkedIn: {company_url}")
    text = scrape_dynamic(company_url)
    return text


# ── FACEBOOK PUBLIC PAGES ─────────────────────────────────────────────────────
def scrape_facebook_page(page_url: str) -> str | None:
    """
    Scrapes publicly visible Facebook business page info.
    Only works on pages visible without login.
    """
    print(f"🔍 Scraping Facebook: {page_url}")
    text = scrape_dynamic(page_url)
    return text


# ── HUNTER.IO EMAIL FINDER (25 free/month) ───────────────────────────────────
def find_email_hunter(domain: str) -> str:
    """Uses Hunter.io to find email for a domain. 25 free searches/month."""
    HUNTER_KEY = os.getenv("HUNTER_API_KEY", "your_hunter_key_here")
    try:
        resp = requests.get(
            "https://api.hunter.io/v2/domain-search",
            params={"domain": domain, "api_key": HUNTER_KEY},
            timeout=10
        )
        data = resp.json()
        emails = data.get("data", {}).get("emails", [])
        if emails:
            return emails[0].get("value", "")
    except Exception as e:
        print(f"⚠️  Hunter.io error: {e}")
    return ""


# ── APOLLO.IO LEAD SEARCH (50 free/month) ────────────────────────────────────
def search_apollo(industry: str = "SaaS", title: str = "CEO") -> list[dict]:
    """
    Uses Apollo.io people search API to find leads.
    Free tier: 50 contacts/month.
    """
    APOLLO_KEY = os.getenv("APOLLO_API_KEY", "your_apollo_key_here")
    try:
        resp = requests.post(
            "https://api.apollo.io/v1/mixed_people/search",
            headers={"Content-Type": "application/json", "Cache-Control": "no-cache"},
            json={
                "api_key": APOLLO_KEY,
                "q_organization_industry_tag_ids": [industry],
                "person_titles": [title],
                "page": 1,
                "per_page": 10
            },
            timeout=15
        )
        people = resp.json().get("people", [])
        leads = []
        for p in people:
            org = p.get("organization", {})
            leads.append({
                "company":  org.get("name", ""),
                "website":  org.get("website_url", ""),
                "industry": org.get("industry", ""),
                "phone":    p.get("phone_numbers", [{}])[0].get("sanitized_number", "") if p.get("phone_numbers") else "",
                "email":    p.get("email", ""),
                "linkedin": p.get("linkedin_url", ""),
            })
        return leads
    except Exception as e:
        print(f"⚠️  Apollo.io error: {e}")
        return []
    
def scrape_local_html(file_path="C:\\Users\\Uzair Zia\\enriching\\venv\\Scripts\\indeed.html"):
    """Parses a locally saved HTML file to bypass Indeed's bot detection."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            soup = BeautifulSoup(f.read(), "html.parser")
            # Clean text for AI analysis
            return _clean(soup.get_text(separator=" "))
    except Exception as e:
        print(f"⚠️ Error reading local file {file_path}: {e}")
        return None

# ── MAIN ENRICHMENT PIPELINE ─────────────────────────────────────────────────
def run_enrichment(max_leads: int = 20, local_file: str = None):
    added = 0
    
    # NEW: Check if you provided a local file (e.g., 'indeed_leads.html')
    if local_file:
        print(f"📂 Processing local file: {local_file}")
        text = scrape_local_html(local_file)
        if text:
            lead = extract_lead_with_ai(text, source_url="Local Upload")
            if lead:
                success = add_lead(**lead) # Pushes to Google Sheets [cite: 39]
                if success:
                    added += 1
                    print(f"✅ Lead added from local file: {lead.get('company')}")
    """
    Main enrichment loop.
    1. Searches Google for potential leads
    2. Scrapes each result
    3. Extracts structured data with AI
    4. Pushes to Google Sheets
    """
    added = 0
    seen_urls = set()

    print("🚀 Starting enrichment pipeline...")

    # --- Source 1: Google Search ---
    for query in SEARCH_QUERIES:
        if added >= max_leads:
            break
        print(f"\n🔍 Searching: {query}")
        urls = google_search(query, num=5)

        for url in urls:
            if url in seen_urls or added >= max_leads:
                continue
            seen_urls.add(url)
            _sleep()

            # Try static first, fall back to dynamic
            text = scrape_static(url) or scrape_dynamic(url)
            if not text or len(text) < 20:
                print(f"⚠️ Page too short for {url}")
                continue

            lead = extract_lead_with_ai(text, url)
            if not lead:
                # Fallback: use regex for contacts at minimum
                contacts = extract_contacts_regex(text)
                if contacts["email"]:
                    lead = {
                        "company":        url.split("/")[2].replace("www.", ""),
                        "website":        url,
                        "industry":       "Unknown",
                        "gap_identified": "Identified via web search",
                        "sales_pitch":    "IT/automation services",
                        **contacts,
                        "linkedin":       ""
                    }

            if lead:
                # Try Hunter.io if no email found
                if not lead.get("email") and lead.get("website"):
                    domain = lead["website"].replace("https://", "").replace("http://", "").split("/")[0]
                    lead["email"] = find_email_hunter(domain)

                success = add_lead(
                    company=lead.get("company", ""),
                    website=lead.get("website", url),
                    industry=lead.get("industry", ""),
                    gap=lead.get("gap_identified", ""),
                    pitch=lead.get("sales_pitch", ""),
                    phone=lead.get("phone", ""),
                    email=lead.get("email", ""),
                    linkedin=lead.get("linkedin", "")
                )
                if success:
                    added += 1
                    print(f"✅ [{added}] Lead added: {lead.get('company', url)}")

    # --- Source 2: Apollo.io (if API key set) ---
    if os.getenv("APOLLO_API_KEY") and added < max_leads:
        print("\n🔍 Fetching from Apollo.io...")
        apollo_leads = search_apollo(industry="information technology", title="CEO")
        for lead in apollo_leads:
            if added >= max_leads:
                break
            success = add_lead(**{k: lead.get(k, "") for k in
                                  ["company", "website", "industry", "phone", "email", "linkedin"]},
                               gap="IT services opportunity via Apollo",
                               pitch="We help IT companies scale with automation")
            if success:
                added += 1

    print(f"\n🎉 Enrichment complete. {added} leads added to Google Sheets.")


# ── ENTRY POINT ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    run_enrichment(max_leads=20)