import csv
import sys
sys.path.append('../backend')
from database import get_latest_ward_risks

# Set this to True only once you have real Twilio trial credentials set up
# and want to send actual SMS. Left False by default so the script is
# always safe to run/demo without needing a Twilio account at all --
# it just prints what WOULD be sent.
TWILIO_ENABLED = False

TWILIO_ACCOUNT_SID = "your_account_sid_here"
TWILIO_AUTH_TOKEN = "your_auth_token_here"
TWILIO_FROM_NUMBER = "+1XXXXXXXXXX"

# Only wards at or above this risk category trigger an alert.
# Order matters -- matches wbgt_utils.py's categories.
ALERT_THRESHOLD_CATEGORIES = ["High", "Extreme"]


def load_contacts(csv_path="alert_contacts_template.csv"):
    """
    Loads per-ward contact info (ward officer, health worker, hospital)
    from a CSV file. Returns a dict keyed by ward_id (int).
    """
    contacts = {}
    with open(csv_path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            contacts[int(row["ward_id"])] = {
                "ward_officer_phone": row["ward_officer_phone"],
                "health_worker_phone": row["health_worker_phone"],
                "hospital_phone": row["hospital_phone"],
            }
    return contacts


def build_alert_message(ward_name, risk_category, adjusted_wbgt, recipient_role):
    """
    Builds a role-specific alert message. Different recipients need
    different actions, not just the same generic text.
    """
    if recipient_role == "ward_officer":
        return (
            f"[HEAT ALERT] {ward_name} has reached {risk_category} risk "
            f"(WBGT {adjusted_wbgt}). Recommend activating cooling centers "
            f"and coordinating outdoor-work advisories for this ward."
        )
    elif recipient_role == "health_worker":
        return (
            f"[HEAT ALERT] {ward_name} is at {risk_category} risk today "
            f"(WBGT {adjusted_wbgt}). Please check on elderly/vulnerable "
            f"residents in your area and advise against outdoor exposure "
            f"12 PM-4 PM."
        )
    elif recipient_role == "hospital":
        return (
            f"[HEAT ALERT] {ward_name} is at {risk_category} risk "
            f"(WBGT {adjusted_wbgt}). Please prepare for potential "
            f"heat-related admissions today."
        )
    return f"[HEAT ALERT] {ward_name}: {risk_category} risk (WBGT {adjusted_wbgt})"


def send_alert(to_phone, message):
    """
    Sends (or simulates sending) a single alert message.
    Swaps between real Twilio sending and a safe printed simulation
    based on the TWILIO_ENABLED flag at the top of this file.
    """
    if not TWILIO_ENABLED:
        print(f"  [SIMULATED] To {to_phone}: {message}")
        return

    # Real Twilio sending -- only runs if TWILIO_ENABLED = True and
    # valid credentials are filled in above.
    from twilio.rest import Client
    client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
    client.messages.create(
        body=message,
        from_=TWILIO_FROM_NUMBER,
        to=to_phone,
    )
    print(f"  [SENT via Twilio] To {to_phone}")


def check_and_send_alerts():
    """
    Main entry point: checks the latest ward risk data from the database,
    and for any ward at High or Extreme risk, sends a tiered alert to
    that ward's officer, health worker, and nearby hospital.
    """
    # returns (ward_id, ward_name, adjusted_wbgt, risk_category, generated_at,
    #          predicted_daily_deaths, excess_deaths, predicted_hospitalizations)
    ward_risks = get_latest_ward_risks()
    contacts = load_contacts()

    alerted_wards = 0

    for row in ward_risks:
        ward_id, ward_name, adjusted_wbgt, risk_category, generated_at = row[:5]
        if risk_category not in ALERT_THRESHOLD_CATEGORIES:
            continue

        if ward_id not in contacts:
            print(f"No contact info found for ward {ward_id} ({ward_name}) -- skipping.")
            continue

        print(f"\n{ward_name} -- {risk_category} risk (WBGT {adjusted_wbgt}), alerting contacts:")

        ward_contacts = contacts[ward_id]

        officer_msg = build_alert_message(ward_name, risk_category, adjusted_wbgt, "ward_officer")
        send_alert(ward_contacts["ward_officer_phone"], officer_msg)

        health_msg = build_alert_message(ward_name, risk_category, adjusted_wbgt, "health_worker")
        send_alert(ward_contacts["health_worker_phone"], health_msg)

        hospital_msg = build_alert_message(ward_name, risk_category, adjusted_wbgt, "hospital")
        send_alert(ward_contacts["hospital_phone"], hospital_msg)

        alerted_wards += 1

    print(f"\n{alerted_wards} ward(s) triggered alerts out of {len(ward_risks)} total wards.")
    if not TWILIO_ENABLED:
        print("(TWILIO_ENABLED is False -- these were simulated, not actually sent. "
              "Set TWILIO_ENABLED = True and fill in your credentials to send real SMS.)")


if __name__ == "__main__":
    check_and_send_alerts()