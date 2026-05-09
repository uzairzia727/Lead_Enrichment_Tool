"""
sheets.py — Google Sheets CRM Integration
==========================================
Handles all read/write operations with Google Sheets.

SETUP:
1. Go to https://console.cloud.google.com
2. Create a project → Enable "Google Sheets API" + "Google Drive API"
3. Create a Service Account → Download JSON key → save as 'credentials.json'
4. Share your Google Sheet with the service account email
5. pip install gspread google-auth
"""

import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime

# ── CONFIG ──────────────────────────────────────────────────────────────────
CREDENTIALS_FILE = "credentials.json"          # Your downloaded service account key
SPREADSHEET_NAME = "ColdOutreachCRM"           # Name of your Google Sheet

LEADS_TAB      = "Leads"                       # Tab 1: enrichment output
CALLLOG_TAB    = "CallLog"                     # Tab 2: call/outreach log

# Column indexes in Leads sheet (1-based)
COL_COMPANY   = 1
COL_WEBSITE   = 2
COL_INDUSTRY  = 3
COL_GAP       = 4
COL_PITCH     = 5
COL_PHONE     = 6
COL_EMAIL     = 7
COL_LINKEDIN  = 8
COL_STATUS    = 9

# ── CONNECTION ───────────────────────────────────────────────────────────────
def get_client():
    scope = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive"
    ]
    creds = Credentials.from_service_account_file(CREDENTIALS_FILE, scopes=scope)
    return gspread.authorize(creds)


def get_sheets():
    """Returns (leads_sheet, calllog_sheet) objects."""
    client = get_client()
    spreadsheet = client.open(SPREADSHEET_NAME)
    leads_sheet   = spreadsheet.worksheet(LEADS_TAB)
    calllog_sheet = spreadsheet.worksheet(CALLLOG_TAB)
    return leads_sheet, calllog_sheet


def ensure_headers():
    """Creates header rows if sheets are empty."""
    leads_sheet, calllog_sheet = get_sheets()

    lead_headers = [
        "Company", "Website", "Industry", "Gap Identified",
        "Sales Pitch", "Phone", "Email", "LinkedIn", "Status"
    ]
    log_headers = [
        "Company", "Phone", "Email", "Call Time",
        "Channel", "Remarks", "Next Action", "Appointment Booked"
    ]

    if not leads_sheet.row_values(1):
        leads_sheet.append_row(lead_headers)
        print("✅ Leads sheet headers created.")

    if not calllog_sheet.row_values(1):
        calllog_sheet.append_row(log_headers)
        print("✅ CallLog sheet headers created.")

# ── READ ─────────────────────────────────────────────────────────────────────
def get_new_leads():
    """
    Fetches all leads with Status = 'New' or empty.
    Returns a list of dicts.
    """
    leads_sheet, _ = get_sheets()
    all_rows = leads_sheet.get_all_records()

    new_leads = []
    for i, row in enumerate(all_rows, start=2):   # start=2 because row 1 = headers
        status = str(row.get("Status", "")).strip()
        if status in ("", "New"):
            new_leads.append({
                "row":      i,
                "company":  row.get("Company", ""),
                "website":  row.get("Website", ""),
                "industry": row.get("Industry", ""),
                "gap":      row.get("Gap Identified", ""),
                "pitch":    row.get("Sales Pitch", ""),
                "phone":    row.get("Phone", ""),
                "email":    row.get("Email", ""),
                "linkedin": row.get("LinkedIn", ""),
                "status":   status,
            })

    print(f"📋 Found {len(new_leads)} new leads.")
    return new_leads


def get_leads_by_status(status_filter: str):
    """Fetch leads by a specific status string."""
    leads_sheet, _ = get_sheets()
    all_rows = leads_sheet.get_all_records()
    return [
        {"row": i + 2, **row}
        for i, row in enumerate(all_rows)
        if row.get("Status", "").strip() == status_filter
    ]

# ── WRITE ─────────────────────────────────────────────────────────────────────
def add_lead(company, website, industry, gap, pitch, phone="", email="", linkedin=""):
    """
    Appends a new lead row to the Leads sheet.
    Call this from enrichment.py after extracting a lead.
    """
    leads_sheet, _ = get_sheets()

    # Avoid duplicates — check if company already exists
    existing = leads_sheet.col_values(COL_COMPANY)
    if company in existing:
        print(f"⚠️  Skipping duplicate: {company}")
        return False

    leads_sheet.append_row([
        company, website, industry, gap, pitch,
        phone, email, linkedin, "New"
    ])
    print(f"✅ Lead added: {company}")
    return True


def update_lead_status(row_index: int, new_status: str):
    """Updates the Status cell of a lead row."""
    leads_sheet, _ = get_sheets()
    leads_sheet.update_cell(row_index, COL_STATUS, new_status)


def log_outreach(company, phone, email, channel, remarks, next_action="", appointment=False):
    """
    Appends a row to the CallLog sheet.

    channel: "Call" | "WhatsApp" | "Email"
    remarks: "Picked" | "No Answer" | "Voicemail" | "Sent" | "Bounced"
    """
    _, calllog_sheet = get_sheets()
    calllog_sheet.append_row([
        company,
        phone,
        email,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        channel,
        remarks,
        next_action,
        "Yes" if appointment else "No"
    ])


def update_lead_and_log(row_index, company, phone, email, channel, status, remarks, next_action="", appointment=False):
    """
    Convenience wrapper: updates lead status AND logs the outreach event.
    """
    update_lead_status(row_index, status)
    log_outreach(company, phone, email, channel, remarks, next_action, appointment)
    print(f"📝 Updated [{company}] → {status} | {remarks}")


# ── QUICK TEST ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    ensure_headers()
    # Add a test lead
    add_lead(
        company="TechStartup Inc",
        website="https://techstartup.com",
        industry="SaaS",
        gap="No CRM system detected",
        pitch="We automate your sales pipeline saving 10hrs/week",
        phone="+1234567890",
        email="hello@techstartup.com",
        linkedin="https://linkedin.com/company/techstartup"
    )
    # Fetch new leads
    leads = get_new_leads()
    for l in leads:
        print(l)