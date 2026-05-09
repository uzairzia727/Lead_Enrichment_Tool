"""
outreach.py — WhatsApp & Email Fallback Outreach
==================================================
Used when a lead has NO phone number.
Priority: WhatsApp → Email → Log as "No Contact Info"

SETUP:
  WhatsApp: Meta Business API (free 1000 msgs/month)
    → https://developers.facebook.com/docs/whatsapp/cloud-api/get-started
  Email: Gmail App Password
    → Google Account → Security → App Passwords → Generate

pip install requests
"""

import os, smtplib
import requests
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from sheets import get_new_leads, update_lead_and_log

# ── CONFIG ────────────────────────────────────────────────────────────────────
# WhatsApp (Meta Cloud API — free)
WA_PHONE_ID   = os.getenv("WA_PHONE_ID", "your_whatsapp_phone_id")
WA_TOKEN      = os.getenv("WA_TOKEN",    "your_meta_access_token")

# Gmail SMTP (free)
GMAIL_ADDRESS  = os.getenv("GMAIL_ADDRESS",  "you@gmail.com")
GMAIL_APP_PASS = os.getenv("GMAIL_APP_PASS", "your_app_password")   # NOT your normal password

CALENDLY_LINK  = "xxxxxxxxxxxxxxxxxx"
YOUR_COMPANY   = "Pheriphle Solutions"
YOUR_NAME      = "Uzair"


# ── WHATSAPP ──────────────────────────────────────────────────────────────────
def send_whatsapp(phone: str, company: str, gap: str, pitch: str) -> bool:
    """
    Sends a WhatsApp text message via Meta Cloud API.
    Phone must include country code e.g. +923001234567
    Free: 1000 conversations/month
    """
    if not phone.startswith("+"):
        phone = "+" + phone

    message = (
        f"Hi {company} Team! 👋\n\n"
        f"I'm {YOUR_NAME} from {YOUR_COMPANY}. "
        f"I came across your business and noticed {gap}.\n\n"
        f"{pitch}\n\n"
        f"Would you be open to a quick 15-min discovery call? "
        f"You can pick a time here: {CALENDLY_LINK}\n\n"
        f"Feel free to reply here if you have any questions! 😊"
    )

    url = f"https://graph.facebook.com/v18.0/{WA_PHONE_ID}/messages"
    payload = {
        "messaging_product": "whatsapp",
        "to":   phone,
        "type": "text",
        "text": {"preview_url": False, "body": message}
    }
    headers = {
        "Authorization": f"Bearer {WA_TOKEN}",
        "Content-Type":  "application/json"
    }

    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=10)
        resp.raise_for_status()
        print(f"✅ WhatsApp sent → {company} ({phone})")
        return True
    except Exception as e:
        print(f"❌ WhatsApp failed [{company}]: {e}")
        return False


# ── EMAIL ─────────────────────────────────────────────────────────────────────
def build_email_html(company: str, gap: str, pitch: str) -> str:
    """Builds a clean HTML email body."""
    return f"""
    <html><body style="font-family:Arial,sans-serif;max-width:600px;margin:auto;color:#333;">
      <p>Hi <strong>{company}</strong> Team,</p>
      <p>
        I'm {YOUR_NAME} from {YOUR_COMPANY}. I came across your business recently 
        and noticed something that caught my attention: <em>{gap}</em>.
      </p>
      <p>{pitch}</p>
      <p>
        I'd love to learn more about your current setup and explore whether we can help. 
        Would you be open to a quick <strong>15-minute discovery call</strong>?
      </p>
      <p>
        📅 <a href="{CALENDLY_LINK}" style="color:#0066cc;">Click here to book a time that works for you</a>
      </p>
      <p>
        If you have any questions, just reply to this email — I'd be happy to chat!
      </p>
      <p>Best regards,<br>
      <strong>{YOUR_NAME}</strong><br>
      {YOUR_COMPANY}<br>
      <small style="color:#999;">To unsubscribe, reply with UNSUBSCRIBE.</small>
      </p>
    </body></html>
    """


def send_email(to_email: str, company: str, gap: str, pitch: str) -> bool:
    """
    Sends an HTML email via Gmail SMTP.
    Free: 500 emails/day via Gmail.
    """
    subject = f"Quick question for {company} — {gap[:40]}..."

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = f"{YOUR_NAME} <{GMAIL_ADDRESS}>"
    msg["To"]      = to_email

    # Plain text fallback
    plain = (
        f"Hi {company} Team,\n\n"
        f"I'm {YOUR_NAME} from {YOUR_COMPANY}.\n"
        f"I noticed: {gap}\n\n"
        f"{pitch}\n\n"
        f"Would you be open to a 15-min call? Book here: {CALENDLY_LINK}\n\n"
        f"Best,\n{YOUR_NAME}"
    )

    msg.attach(MIMEText(plain, "plain"))
    msg.attach(MIMEText(build_email_html(company, gap, pitch), "html"))

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(GMAIL_ADDRESS, GMAIL_APP_PASS)
            server.sendmail(GMAIL_ADDRESS, to_email, msg.as_string())
        print(f"✅ Email sent → {company} ({to_email})")
        return True
    except Exception as e:
        print(f"❌ Email failed [{company}]: {e}")
        return False


# ── FALLBACK OUTREACH PIPELINE ────────────────────────────────────────────────
def run_fallback_outreach(max_leads: int = 100):
    """
    Processes leads that have NO phone number.
    Tries WhatsApp first, then Email.
    """
    leads = get_new_leads()
    no_phone = [l for l in leads if not l.get("phone")]
    print(f"📬 {len(no_phone)} leads without phone → running fallback outreach.")

    sent = 0
    for lead in no_phone[:max_leads]:
        company = lead["company"]
        phone   = lead.get("phone", "")
        email   = lead.get("email", "")
        gap     = lead.get("gap",   "a potential gap in your workflow")
        pitch   = lead.get("pitch", "we help businesses automate and grow")

        if phone and len(phone) >= 10:
            # Try WhatsApp (phone exists but maybe outbound call failed)
            success = send_whatsapp(phone, company, gap, pitch)
            if success:
                update_lead_and_log(
                    row_index=lead["row"], company=company,
                    phone=phone, email=email,
                    channel="WhatsApp", status="WhatsApp Sent",
                    remarks="Message sent via WhatsApp"
                )
                sent += 1
                continue

        if email:
            # Send email
            success = send_email(email, company, gap, pitch)
            if success:
                update_lead_and_log(
                    row_index=lead["row"], company=company,
                    phone=phone, email=email,
                    channel="Email", status="Email Sent",
                    remarks="Outreach email sent"
                )
                sent += 1
            else:
                update_lead_and_log(
                    row_index=lead["row"], company=company,
                    phone=phone, email=email,
                    channel="Email", status="Email Failed",
                    remarks="Email delivery failed"
                )
        else:
            # No contact info at all
            update_lead_and_log(
                row_index=lead["row"], company=company,
                phone="", email="",
                channel="None", status="No Contact Info",
                remarks="No phone or email found — manual research needed"
            )

    print(f"\n📬 Fallback outreach done. {sent} messages sent.")


# ── ENTRY POINT ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    run_fallback_outreach(max_leads=100)