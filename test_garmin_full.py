from garminconnect import Garmin
import json

EMAIL = "tjlaaron@gmail.com"
PASSWORD = "Wizard92@"

client = Garmin(email=EMAIL, password=PASSWORD)
client.login()

# Get most recent activity
activities = client.get_activities(0, 1)
activity = activities[0]
activity_id = activity.get("activityId")

print(f"Activity ID: {activity_id}")
print(f"Activity Name: {activity.get('activityName')}")
print("\n--- ALL ACTIVITY FIELDS ---")
print(json.dumps(activity, indent=2))

print("\n--- DETAILED ACTIVITY DATA ---")
details = client.get_activity_details(activity_id)
print(json.dumps(details, indent=2, default=str))

print("\n--- SPLITS ---")
splits = client.get_activity_splits(activity_id)
print(json.dumps(splits, indent=2, default=str))

print("\n--- HR DATA ---")
hr = client.get_heart_rates("2026-06-24")
print(json.dumps(hr, indent=2, default=str))

print("\n--- SLEEP LAST NIGHT ---")
sleep = client.get_sleep_data("2026-06-24")
print(json.dumps(sleep, indent=2, default=str))

print("\n--- HRV ---")
hrv = client.get_hrv_data("2026-06-24")
print(json.dumps(hrv, indent=2, default=str))

print("\n--- BODY BATTERY ---")
battery = client.get_body_battery("2026-06-24", "2026-06-24")
print(json.dumps(battery, indent=2, default=str))