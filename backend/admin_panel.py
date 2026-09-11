import sys
sys.path.append('../backend')
from database import get_connection, get_latest_ward_risks


# Maps each risk category to the recommended action(s) a city official
# should consider. Kept as simple, editable data rather than buried logic,
# so it's easy to adjust for your report/demo without touching code elsewhere.
RECOMMENDED_ACTIONS = {
    "Low": {
        "summary": "No action needed",
        "details": "Continue routine monitoring. No advisories required.",
    },
    "Moderate": {
        "summary": "Monitor and advise caution",
        "details": "Issue a general advisory for outdoor workers to stay hydrated. "
                    "No cooling centers needed yet.",
    },
    "High": {
        "summary": "Issue advisory, prepare cooling centers",
        "details": "Advise against outdoor work 12 PM-4 PM. Put cooling centers "
                    "on standby. Notify local health workers to check on vulnerable residents.",
    },
    "Extreme": {
        "summary": "Activate cooling centers, restrict outdoor work",
        "details": "Activate cooling centers immediately. Suspend/restrict outdoor labor "
                    "during peak hours. Alert hospitals to prepare for heat-related admissions. "
                    "Coordinate with ward officer for door-to-door outreach in vulnerable areas.",
    },
}


def get_ward_recommendations():
    """
    Returns the latest risk data for every ward, each paired with its
    recommended action. This is what an admin dashboard would list.
    """
    # (ward_id, ward_name, adjusted_wbgt, risk_category, generated_at,
    #  predicted_daily_deaths, excess_deaths, predicted_hospitalizations)
    ward_risks = get_latest_ward_risks()

    recommendations = []
    for row in ward_risks:
        (ward_id, ward_name, adjusted_wbgt, risk_category, generated_at,
         predicted_deaths, excess_deaths, predicted_hosp) = row
        action = RECOMMENDED_ACTIONS.get(risk_category, RECOMMENDED_ACTIONS["Low"])
        recommendations.append({
            "ward_id": ward_id,
            "ward_name": ward_name,
            "adjusted_wbgt": adjusted_wbgt,
            "risk_category": risk_category,
            "predicted_daily_deaths": predicted_deaths,
            "excess_deaths": excess_deaths,
            "predicted_hospitalizations": predicted_hosp,
            "recommended_action": action["summary"],
            "recommended_details": action["details"],
            "generated_at": generated_at,
        })

    return recommendations


def log_admin_action(ward_id, action_type, risk_category_at_time=None, notes=None):
    """
    Records that an admin actually took an action for a ward (e.g.
    activated a cooling center). This creates a real audit trail --
    useful to show judges that clicking a button in your admin panel
    isn't just cosmetic, it's actually stored.
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO admin_actions (ward_id, action_type, risk_category_at_time, notes)
        VALUES (?, ?, ?, ?)
    """, (ward_id, action_type, risk_category_at_time, notes))

    conn.commit()
    action_id = cursor.lastrowid
    conn.close()

    print(f"Logged action #{action_id}: '{action_type}' for ward {ward_id}")
    return action_id


def get_action_history(ward_id=None, limit=50):
    """
    Returns past admin actions, optionally filtered to a single ward.
    Used to show "what have we already done" in the admin panel.
    """
    conn = get_connection()
    cursor = conn.cursor()

    if ward_id is not None:
        cursor.execute("""
            SELECT admin_actions.action_id, wards.ward_name, admin_actions.action_type,
                   admin_actions.risk_category_at_time, admin_actions.taken_at, admin_actions.notes
            FROM admin_actions
            JOIN wards ON admin_actions.ward_id = wards.ward_id
            WHERE admin_actions.ward_id = ?
            ORDER BY admin_actions.taken_at DESC
            LIMIT ?
        """, (ward_id, limit))
    else:
        cursor.execute("""
            SELECT admin_actions.action_id, wards.ward_name, admin_actions.action_type,
                   admin_actions.risk_category_at_time, admin_actions.taken_at, admin_actions.notes
            FROM admin_actions
            JOIN wards ON admin_actions.ward_id = wards.ward_id
            ORDER BY admin_actions.taken_at DESC
            LIMIT ?
        """, (limit,))

    rows = cursor.fetchall()
    conn.close()

    history = []
    for action_id, ward_name, action_type, risk_category, taken_at, notes in rows:
        history.append({
            "action_id": action_id,
            "ward_name": ward_name,
            "action_type": action_type,
            "risk_category_at_time": risk_category,
            "taken_at": taken_at,
            "notes": notes,
        })
    return history


if __name__ == "__main__":
    print("Recommended actions for all wards (top 5 highest risk):\n")
    recs = get_ward_recommendations()
    # Sort by adjusted_wbgt descending
    recs_sorted = sorted(recs, key=lambda r: r["adjusted_wbgt"], reverse=True)
    for rec in recs_sorted[:5]:
        print(f"{rec['ward_name']} -- {rec['risk_category']} (WBGT {rec['adjusted_wbgt']})")
        print(f"  Action: {rec['recommended_action']}")
        print(f"  Details: {rec['recommended_details']}\n")

    # Demo: log an example action for the top ward
    if recs_sorted:
        top_ward = recs_sorted[0]
        log_admin_action(
            ward_id=top_ward["ward_id"],
            action_type="Activated cooling center",
            risk_category_at_time=top_ward["risk_category"],
            notes="Triggered from admin panel test run",
        )

    print("\nRecent action history:")
    for action in get_action_history(limit=5):
        print(f"  [{action['taken_at']}] {action['ward_name']}: {action['action_type']}")