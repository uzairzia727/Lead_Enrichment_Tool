"""
main.py — Master Orchestrator
================================
Runs the full pipeline in order:
  1. Enrichment  → find & add new leads to Google Sheets
  2. Caller      → AI voice calls all leads with phone numbers
  3. Outreach    → WhatsApp / Email for leads without phone
  4. Summary     → Print daily report

Run manually:        python main.py
Schedule (cron):     0 9 * * 1-5 python /path/to/main.py
                     (runs every weekday at 9 AM)

pip install schedule  (for auto-scheduling without cron)
"""

import os, time, schedule
from datetime import datetime
from enrichment import run_enrichment
from caller    import run_call_campaign
from outreach  import run_fallback_outreach
from sheets    import get_new_leads, get_leads_by_status

# ── CONFIG ────────────────────────────────────────────────────────────────────
ENRICH_LEADS_PER_RUN  = 20    # How many new leads to find per run
MAX_CALLS_PER_RUN     = 50    # Max calls per day (respect free tier limits)
MAX_OUTREACH_PER_RUN  = 100   # Max emails/WA per day

RUN_ENRICHMENT = True    # Set False to skip enrichment (use existing leads)
RUN_CALLS      = True    # Set False to skip calling
RUN_OUTREACH   = True    # Set False to skip email/WA


# ── DAILY SUMMARY ─────────────────────────────────────────────────────────────
def print_summary():
    print("\n" + "="*50)
    print(f"  📊 DAILY REPORT — {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("="*50)

    statuses = [
        "New",
        "Called - Picked",
        "Called - No Answer",
        "Called - Voicemail",
        "Appointment Booked",
        "WhatsApp Sent",
        "Email Sent",
        "No Contact Info",
        "Error",
    ]
    for s in statuses:
        leads = get_leads_by_status(s)
        if leads:
            print(f"  {s:<30} {len(leads)} leads")

    booked = get_leads_by_status("Appointment Booked")
    print(f"\n  🎯 Total Appointments Booked: {len(booked)}")
    print("="*50 + "\n")


# ── MAIN PIPELINE ─────────────────────────────────────────────────────────────
def run_pipeline():
    print(f"\n🚀 Pipeline started at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

    # ── Step 1: Enrich ──────────────────────────────────────────────────────
    if RUN_ENRICHMENT:
        print("━"*40)
        print("📡 STEP 1: ENRICHMENT")
        print("━"*40)
        run_enrichment(max_leads=ENRICH_LEADS_PER_RUN)
        time.sleep(5)

    # ── Step 2: Call ────────────────────────────────────────────────────────
    if RUN_CALLS:
        print("\n" + "━"*40)
        print("📞 STEP 2: AI COLD CALLS")
        print("━"*40)
        run_call_campaign(max_calls=MAX_CALLS_PER_RUN)
        time.sleep(5)

    # ── Step 3: Fallback Outreach ────────────────────────────────────────────
    if RUN_OUTREACH:
        print("\n" + "━"*40)
        print("📬 STEP 3: WHATSAPP / EMAIL OUTREACH")
        print("━"*40)
        run_fallback_outreach(max_leads=MAX_OUTREACH_PER_RUN)
        time.sleep(5)

    # ── Step 4: Summary ──────────────────────────────────────────────────────
    print_summary()
    print("✅ Pipeline complete.\n")


# ── SCHEDULER (optional — runs daily at 9 AM) ─────────────────────────────────
def start_scheduler():
    """
    Auto-runs the pipeline every weekday at 9:00 AM.
    Keep this script running in background (or use cron).
    """
    schedule.every().monday.at("09:00").do(run_pipeline)
    schedule.every().tuesday.at("09:00").do(run_pipeline)
    schedule.every().wednesday.at("09:00").do(run_pipeline)
    schedule.every().thursday.at("09:00").do(run_pipeline)
    schedule.every().friday.at("09:00").do(run_pipeline)

    print("⏰ Scheduler active. Pipeline runs weekdays at 09:00.")
    print("   Press Ctrl+C to stop.\n")

    while True:
        schedule.run_pending()
        time.sleep(60)


# ── ENTRY POINT ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--schedule":
        start_scheduler()       # python main.py --schedule
    else:
        run_pipeline()          # python main.py  (run once now)