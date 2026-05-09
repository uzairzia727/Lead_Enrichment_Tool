# ⚙️ Setup Guide — Cold Outreach System

## 📁 Project Folder Structure
```
cold-outreach/
├── main.py            ← Master orchestrator
├── enrichment.py      ← Lead scraping & AI extraction
├── caller.py          ← VAPI.ai cold caller
├── outreach.py        ← WhatsApp & email fallback
├── sheets.py          ← Google Sheets CRM
├── credentials.json   ← Google service account key (you download this)
├── .env               ← All your API keys (never share this)
└── requirements.txt   ← Python dependencies
```

---

## 📦 requirements.txt
```
playwright
beautifulsoup4
requests
groq
gspread
google-auth
schedule
```
Install all: `pip install -r requirements.txt && playwright install chromium`

---

## 🔑 .env File (create this in your project folder)
```env
GROQ_API_KEY=your_groq_key
SERP_API_KEY=your_serpapi_key
VAPI_API_KEY=your_vapi_key
VAPI_ASSISTANT_ID=your_assistant_id
WA_PHONE_ID=your_whatsapp_phone_id
WA_TOKEN=your_meta_access_token
GMAIL_ADDRESS=you@gmail.com
GMAIL_APP_PASS=your_gmail_app_password
HUNTER_API_KEY=your_hunter_key
APOLLO_API_KEY=your_apollo_key
```
Load in Python: `from dotenv import load_dotenv; load_dotenv()`
Install: `pip install python-dotenv`

---

## 🪜 STEP-BY-STEP SETUP

### Step 1 — Google Sheets + Service Account
1. Go to https://console.cloud.google.com
2. Create new project → name it "ColdOutreach"
3. Enable APIs: search and enable **Google Sheets API** + **Google Drive API**
4. Go to **IAM & Admin → Service Accounts** → Create service account
5. Download JSON key → rename it `credentials.json` → place in project folder
6. Go to your Google Sheet → **Share** → paste the service account email → Editor

### Step 2 — Create Google Sheet
1. Create a new Google Sheet named exactly: `ColdOutreachCRM`
2. Add two tabs: `Leads` and `CallLog`
3. Run `python sheets.py` once — it auto-creates headers

### Step 3 — VAPI.ai (AI Caller)
1. Sign up at https://vapi.ai (free $10 credits)
2. Go to **Assistants** → Create Assistant
3. Set voice to: `Eleven Labs - Rachel` (sounds most human)
4. Paste the SYSTEM_PROMPT from `caller.py` as the system prompt
5. Add your Calendly link as a variable: `{{calendly_link}}`
6. Copy the **Assistant ID** → add to `.env`
7. Go to **API Keys** → copy key → add to `.env`

### Step 4 — Groq (Free AI for Enrichment)
1. Sign up at https://console.groq.com
2. Go to **API Keys** → Create key → copy to `.env`

### Step 5 — SerpAPI (Google Search)
1. Sign up at https://serpapi.com (100 free searches/month)
2. Copy API key → add to `.env`

### Step 6 — Gmail App Password
1. Go to https://myaccount.google.com/security
2. Enable **2-Step Verification** (required)
3. Search "App Passwords" → generate one for "Mail"
4. Copy the 16-character password → add to `.env` as `GMAIL_APP_PASS`

### Step 7 — WhatsApp Business API (Meta)
1. Go to https://developers.facebook.com → Create App → Business type
2. Add **WhatsApp** product
3. Get a test phone number (free) or add your business number
4. Copy **Phone Number ID** and **Access Token** → add to `.env`
5. Note: 1,000 free conversations/month

### Step 8 — Optional: Apollo.io & Hunter.io
- Apollo: https://app.apollo.io → Settings → API Keys (50 free contacts/month)
- Hunter: https://hunter.io → API → copy key (25 free/month)

---

## 🚀 Running the System

```bash
# One-time run (enrichment + calls + outreach + summary)
python main.py

# Auto-schedule (runs every weekday at 9 AM — keep terminal open)
python main.py --schedule

# Run individual modules
python sheets.py       # test Google Sheets connection
python enrichment.py   # run enrichment only
python caller.py       # run calls only
python outreach.py     # run email/WA only
```

---

## 🔁 Full Data Flow
```
enrichment.py
  └─ Scrapes Google/job boards/pages
  └─ AI extracts: company, gap, pitch, phone, email
  └─ sheets.py.add_lead() → Row added to Leads tab (Status: New)

main.py reads Leads (Status: New)
  ├─ Has phone? → caller.py → VAPI call → result logged
  └─ No phone?  → outreach.py
                    ├─ Has phone (WA)? → WhatsApp message
                    └─ Has email?      → Gmail email

sheets.py updates Status column + appends to CallLog tab
```

---

## ✅ Test Checklist
- [ ] `python sheets.py` → sees "Leads sheet headers created"
- [ ] `python enrichment.py` → adds at least 1 lead to sheet
- [ ] VAPI dashboard → test call to your own number first
- [ ] `python caller.py` → calls first lead, updates sheet
- [ ] `python outreach.py` → sends email to a test address
- [ ] `python main.py` → full pipeline runs end-to-end