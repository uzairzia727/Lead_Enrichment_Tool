"""
caller.py — AI Cold Caller using VAPI.ai
==========================================
Reads leads from Google Sheets and makes AI voice calls.
Updates the sheet with call results automatically.

SETUP:
1. Sign up at https://vapi.ai → get API Key
2. Create an Assistant in VAPI dashboard → copy Assistant ID
3. Add your Calendly free link for bookings
4. pip install requests

FREE TIER: VAPI gives $10 free credits ≈ 100 minutes of calls
"""

import os, time, requests
from sheets import get_new_leads, update_lead_and_log

# ── CONFIG ────────────────────────────────────────────────────────────────────
VAPI_API_KEY     = os.getenv("VAPI_API_KEY", "your_vapi_api_key_here")
VAPI_ASSISTANT_ID = os.getenv("VAPI_ASSISTANT_ID", "your_assistant_id_here")
CALENDLY_LINK    = "https://calendly.com/your_link"   # your free Calendly link
DELAY_BETWEEN_CALLS = 30    # seconds between calls (compliance + rate limit)

VAPI_BASE = "https://api.vapi.ai"
HEADERS   = {
    "Authorization": f"Bearer {VAPI_API_KEY}",
    "Content-Type":  "application/json"
}

# ── ASSISTANT SYSTEM PROMPT ───────────────────────────────────────────────────
# This is set once in VAPI dashboard, but shown here for reference.
# Variables like {{company_name}} are filled at call time.
SYSTEM_PROMPT_TEMPLATE = """
You are Sarah, a friendly and professional outreach specialist.
You are calling on behalf of a technology services company.
Always sound natural, warm, and human — never robotic.
You MUST disclose you are an AI assistant if directly asked.

Your goal for this call:
1. Introduce yourself and the company briefly
2. Mention a specific gap you noticed: {{gap_identified}}
3. Present the value: {{sales_pitch}}
4. Try to book a 15-minute discovery call
5. If they agree, give them this link: {{calendly_link}}

Handling objections:
- "Not interested" → "I completely understand! Could I send you a quick email instead?"
- "Call back later" → "Of course! What day and time works best for you?"
- "We already have a solution" → "That's great to hear! Just curious — are you happy with it or open to exploring options?"
- Voicemail → Leave a brief 20-second message and hang up

Always be respectful and never push hard.
"""

# ── MAKE A CALL ───────────────────────────────────────────────────────────────
def make_call(lead: dict) -> dict:
    """
    Initiates an outbound AI call via VAPI.
    Returns the call result dict.
    """
    phone = f"{lead.get('phone', '')}".strip()
    if not phone:
        return {"status": "skipped", "remarks": "No phone number"}

    # Ensure phone has + prefix
    if not phone.startswith("+"):
        phone = "+" + phone

    payload = {
        "assistantId": VAPI_ASSISTANT_ID,
        "customer": {
            "number": phone,
            "name":   lead.get("company", "")
        },
        "assistantOverrides": {
            "variableValues": {
                "company_name":    lead.get("company", ""),
                "gap_identified":  lead.get("gap", ""),
                "sales_pitch":     lead.get("pitch", ""),
                "calendly_link":   CALENDLY_LINK
            }
        }
    }

    try:
        resp = requests.post(f"{VAPI_BASE}/call/phone", headers=HEADERS, json=payload, timeout=15)
        resp.raise_for_status()
        call_data = resp.json()
        call_id = call_data.get("id")
        print(f"📞 Call started → {lead['company']} ({phone}) | Call ID: {call_id}")
        return {"call_id": call_id, "status": "initiated"}
    except requests.HTTPError as e:
        print(f"❌ Call failed [{lead['company']}]: {e.response.text}")
        return {"status": "error", "remarks": str(e)}


# ── POLL CALL RESULT ──────────────────────────────────────────────────────────
def get_call_result(call_id: str, max_wait: int = 300) -> dict:
    """
    Polls VAPI until the call ends and returns the result.
    max_wait: seconds to wait before giving up (default 5 min)
    """
    poll_interval = 10
    elapsed = 0

    while elapsed < max_wait:
        try:
            resp = requests.get(f"{VAPI_BASE}/call/{call_id}", headers=HEADERS, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            status = data.get("status", "")

            if status in ("ended", "failed"):
                return parse_call_result(data)

            print(f"  ⏳ Call status: {status} (waiting...)")
            time.sleep(poll_interval)
            elapsed += poll_interval

        except Exception as e:
            print(f"⚠️  Polling error: {e}")
            time.sleep(poll_interval)
            elapsed += poll_interval

    return {"status": "timeout", "remarks": "Call polling timed out"}


def parse_call_result(call_data: dict) -> dict:
    """
    Translates VAPI call data into a standardized result dict.
    """
    end_reason = call_data.get("endedReason", "").lower()
    transcript = call_data.get("transcript", "")
    summary    = call_data.get("summary", "")
    duration   = call_data.get("duration", 0)

    # Map VAPI end reasons to our status labels
    if "voicemail" in end_reason:
        status  = "Called - Voicemail"
        remarks = "Voicemail left"
    elif "no-answer" in end_reason or "no_answer" in end_reason:
        status  = "Called - No Answer"
        remarks = "No answer"
    elif "busy" in end_reason:
        status  = "Called - Busy"
        remarks = "Line busy"
    elif "customer-ended" in end_reason or "completed" in end_reason:
        # Call was picked — check if appointment was booked
        booked = any(kw in transcript.lower() for kw in
                     ["book", "calendly", "schedule", "appointment", "meeting", "yes"])
        status  = "Appointment Booked" if booked else "Called - Picked"
        remarks = summary or ("Appointment booked!" if booked else "Call completed, no appointment")
    elif "error" in end_reason or "failed" in end_reason:
        status  = "Error"
        remarks = f"Call failed: {end_reason}"
    else:
        status  = "Called - Unknown"
        remarks = end_reason or "Unknown outcome"

    return {
        "status":      status,
        "remarks":     remarks,
        "duration":    duration,
        "transcript":  transcript,
        "appointment": "Appointment Booked" in status
    }


# ── CALL ALL NEW LEADS ────────────────────────────────────────────────────────
def run_call_campaign(max_calls: int = 50):
    """
    Main calling loop.
    Reads all 'New' leads → calls each → updates sheet.
    Only calls leads that have a phone number.
    """
    leads = get_new_leads()
    callable_leads = [l for l in leads if l.get("phone")]
    print(f"📞 Starting call campaign: {len(callable_leads)} leads with phone numbers.")

    called = 0
    for lead in callable_leads:
        if called >= max_calls:
            break

        print(f"\n[{called+1}/{len(callable_leads)}] Calling: {lead['company']}")

        # Initiate call
        init = make_call(lead)
        if init.get("status") == "skipped":
            update_lead_and_log(
                row_index=lead["row"],
                company=lead["company"],
                phone=lead.get("phone", ""),
                email=lead.get("email", ""),
                channel="Call",
                status="Skipped - No Phone",
                remarks=init["remarks"]
            )
            continue

        if init.get("status") == "error":
            update_lead_and_log(
                row_index=lead["row"],
                company=lead["company"],
                phone=lead.get("phone", ""),
                email=lead.get("email", ""),
                channel="Call",
                status="Error",
                remarks=init.get("remarks", "API error")
            )
            continue

        # Wait for call to complete
        result = get_call_result(init["call_id"])

        # Update Google Sheets
        update_lead_and_log(
            row_index=lead["row"],
            company=lead["company"],
            phone=lead.get("phone", ""),
            email=lead.get("email", ""),
            channel="Call",
            status=result["status"],
            remarks=result["remarks"],
            next_action="Follow up in 2 days" if "No Answer" in result["status"] else "",
            appointment=result.get("appointment", False)
        )

        called += 1
        print(f"  ✅ Done: {result['status']} — {result['remarks']}")

        # Polite delay between calls
        if called < len(callable_leads):
            print(f"  ⏱️  Waiting {DELAY_BETWEEN_CALLS}s before next call...")
            time.sleep(DELAY_BETWEEN_CALLS)

    print(f"\n🎉 Campaign done. {called} calls made.")


# ── ENTRY POINT ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    run_call_campaign(max_calls=50)