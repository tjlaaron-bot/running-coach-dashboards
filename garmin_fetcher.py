import json
import sqlite3
from datetime import datetime, timedelta
from garminconnect import Garmin
from config import GARMIN_EMAIL, GARMIN_PASSWORD, LTHR, ZONE2_CEILING, MAX_HR
from database import get_connection, init_database

# ── HR Zone boundaries (Friel LTHR method) ───────────────────────────────────
ZONES = {
    1: (0,          int(ZONE2_CEILING * 0.85)),
    2: (int(ZONE2_CEILING * 0.85), ZONE2_CEILING),
    3: (ZONE2_CEILING,    int(LTHR * 1.0)),
    4: (int(LTHR * 1.0),  int(LTHR * 1.05)),
    5: (int(LTHR * 1.05), MAX_HR + 1),
}

def get_hr_zone(hr):
    for zone, (low, high) in ZONES.items():
        if low <= hr < high:
            return zone
    return 5

def speed_to_pace(speed_ms):
    if not speed_ms or speed_ms == 0:
        return None
    return int(1000 / speed_ms)

def format_pace(sec_per_km):
    if not sec_per_km:
        return "N/A"
    mins = int(sec_per_km // 60)
    secs = int(sec_per_km % 60)
    return f"{mins}:{secs:02d}"

def calculate_decoupling(splits):
    if not splits or len(splits) < 2:
        return None
    mid = len(splits) // 2
    first_half = splits[:mid]
    second_half = splits[mid:]

    def avg_pace_hr_ratio(half):
        valid = [s for s in half if s.get("averageHR") and s.get("averageSpeed") and s["averageSpeed"] > 0]
        if not valid:
            return None
        ratios = [s["averageSpeed"] / s["averageHR"] for s in valid]
        return sum(ratios) / len(ratios)

    r1 = avg_pace_hr_ratio(first_half)
    r2 = avg_pace_hr_ratio(second_half)
    if not r1 or not r2 or r1 == 0:
        return None
    return round(((r1 - r2) / r1) * 100, 2)

def calculate_zone_distribution(splits, total_duration):
    zones = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
    for split in splits:
        hr = split.get("averageHR")
        duration = split.get("duration", 0)
        if hr and duration:
            zone = get_hr_zone(hr)
            zones[zone] += duration
    total = sum(zones.values()) or 1
    return {
        "seconds": zones,
        "pct": {z: round((s / total) * 100, 1) for z, s in zones.items()}
    }

def classify_intensity(avg_hr, zone_dist):
    z4_pct = zone_dist["pct"].get(4, 0)
    z5_pct = zone_dist["pct"].get(5, 0)
    z3_pct = zone_dist["pct"].get(3, 0)
    if (z4_pct + z5_pct) > 20:
        return "hard"
    elif z3_pct > 30:
        return "moderate"
    else:
        return "easy"

def estimate_10km_equivalent(distance_km, avg_pace_sec):
    if not distance_km or not avg_pace_sec or distance_km < 3:
        return None
    total_seconds = avg_pace_sec * distance_km
    equiv_total = total_seconds * (10 / distance_km) ** 1.06
    return round(equiv_total / 10)

def login_garmin():
    print("🔐 Connecting to Garmin...")
    client = Garmin(email=GARMIN_EMAIL, password=GARMIN_PASSWORD)
    client.login()
    print("✅ Connected")
    return client

def fetch_and_store_activity(client, activity, conn):
    garmin_id = str(activity.get("activityId"))
    c = conn.cursor()

    c.execute("SELECT id FROM activities WHERE garmin_activity_id = ?", (garmin_id,))
    if c.fetchone():
        print(f"   ⏭  Already stored: {garmin_id}")
        return False

    print(f"   📥 Fetching details for activity {garmin_id}...")

    try:
        splits_data = client.get_activity_splits(garmin_id)
        laps = splits_data.get("lapDTOs", [])
    except Exception as e:
        print(f"   ⚠️  Could not fetch splits: {e}")
        laps = []

    distance_km = round((activity.get("distance") or 0) / 1000, 3)
    duration_sec = activity.get("duration") or 0
    avg_speed = activity.get("averageSpeed") or 0
    max_speed = activity.get("maxSpeed") or 0
    avg_pace = speed_to_pace(avg_speed)
    best_pace = speed_to_pace(max_speed)
    decoupling = calculate_decoupling(laps)
    zone_dist = calculate_zone_distribution(laps, duration_sec)
    avg_hr = activity.get("averageHR") or 0
    intensity = classify_intensity(avg_hr, zone_dist)
    equiv_10k = estimate_10km_equivalent(distance_km, avg_pace)

    start_time = activity.get("startTimeLocal", "")
    date_str = start_time[:10] if start_time else datetime.now().strftime("%Y-%m-%d")

    c.execute("""
    INSERT INTO activities (
        garmin_activity_id, date, name, activity_type,
        distance_km, duration_seconds, moving_duration_seconds,
        avg_pace_sec_per_km, best_pace_sec_per_km,
        avg_hr, max_hr,
        avg_cadence, max_cadence,
        elevation_gain_m, elevation_loss_m,
        avg_power, max_power, normalized_power,
        aerobic_training_effect, anaerobic_training_effect,
        training_load, recovery_time_hours,
        avg_temperature, calories,
        aerobic_decoupling_pct, intensity_zone, equivalent_10km_pace,
        raw_activity_json
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        garmin_id,
        date_str,
        activity.get("activityName"),
        activity.get("activityType", {}).get("typeKey") if isinstance(activity.get("activityType"), dict) else "running",
        distance_km,
        duration_sec,
        activity.get("movingDuration"),
        avg_pace,
        best_pace,
        avg_hr,
        activity.get("maxHR"),
        activity.get("averageRunningCadenceInStepsPerMinute") or activity.get("averageBikingCadenceInRevPerMinute"),
        activity.get("maxRunningCadenceInStepsPerMinute"),
        activity.get("elevationGain"),
        activity.get("elevationLoss"),
        activity.get("avgPower"),
        activity.get("maxPower"),
        activity.get("normPower"),
        activity.get("aerobicTrainingEffect"),
        activity.get("anaerobicTrainingEffect"),
        activity.get("activityTrainingLoad"),
        activity.get("recoveryTime"),
        activity.get("averageTemperature"),
        activity.get("calories"),
        decoupling,
        intensity,
        equiv_10k,
        json.dumps(activity)
    ))

    for lap in laps:
        lap_pace = speed_to_pace(lap.get("averageSpeed"))
        c.execute("""
        INSERT INTO splits (
            garmin_activity_id, lap_index,
            distance_m, duration_seconds, pace_sec_per_km,
            avg_hr, max_hr, avg_cadence, avg_power,
            normalized_power, stride_length_cm,
            elevation_gain_m, elevation_loss_m, avg_temperature
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            garmin_id,
            lap.get("lapIndex"),
            lap.get("distance"),
            lap.get("duration"),
            lap_pace,
            lap.get("averageHR"),
            lap.get("maxHR"),
            lap.get("averageRunCadence"),
            lap.get("averagePower"),
            lap.get("normalizedPower"),
            lap.get("strideLength") * 100 if lap.get("strideLength") else None,
            lap.get("elevationGain"),
            lap.get("elevationLoss"),
            lap.get("averageTemperature")
        ))

    z = zone_dist["seconds"]
    zp = zone_dist["pct"]
    c.execute("""
    INSERT INTO hr_zones (
        garmin_activity_id,
        zone1_seconds, zone2_seconds, zone3_seconds, zone4_seconds, zone5_seconds,
        zone1_pct, zone2_pct, zone3_pct, zone4_pct, zone5_pct
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        garmin_id,
        z[1], z[2], z[3], z[4], z[5],
        zp[1], zp[2], zp[3], zp[4], zp[5]
    ))

    conn.commit()
    print(f"   ✅ Stored: {date_str} | {distance_km}km | {format_pace(avg_pace)}/km | HR {avg_hr} | {intensity.upper()} | Decouple {decoupling}%")
    return True

def fetch_and_store_wellness(client, date_str, conn):
    c = conn.cursor()
    print(f"   🌙 Fetching wellness for {date_str}...")

    # Sleep
    try:
        sleep_data = client.get_sleep_data(date_str)
        dto = sleep_data.get("dailySleepDTO", {})
        if dto and dto.get("sleepTimeSeconds"):
            scores = dto.get("sleepScores", {})
            overall = scores.get("overall", {})
            start_ts = dto.get("sleepStartTimestampLocal")
            end_ts = dto.get("sleepEndTimestampLocal")
            c.execute("""
            INSERT OR REPLACE INTO sleep (
                date, total_sleep_seconds, deep_sleep_seconds,
                light_sleep_seconds, rem_sleep_seconds, awake_seconds,
                sleep_score, sleep_score_qualifier,
                sleep_stress_avg, awake_count, restless_moments,
                avg_respiration, low_respiration, high_respiration,
                sleep_start_local, sleep_end_local, raw_sleep_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                date_str,
                dto.get("sleepTimeSeconds"),
                dto.get("deepSleepSeconds"),
                dto.get("lightSleepSeconds"),
                dto.get("remSleepSeconds"),
                dto.get("awakeSleepSeconds"),
                overall.get("value"),
                overall.get("qualifierKey"),
                dto.get("avgSleepStress"),
                dto.get("awakeCount"),
                sleep_data.get("restlessMomentsCount"),
                dto.get("averageRespirationValue"),
                dto.get("lowestRespirationValue"),
                dto.get("highestRespirationValue"),
                datetime.fromtimestamp(start_ts / 1000).strftime("%Y-%m-%d %H:%M") if start_ts else None,
                datetime.fromtimestamp(end_ts / 1000).strftime("%Y-%m-%d %H:%M") if end_ts else None,
                json.dumps(sleep_data)
            ))
            print(f"      😴 Sleep: {round(dto.get('sleepTimeSeconds', 0)/3600, 1)}h | Score {overall.get('value')} ({overall.get('qualifierKey')})")
        else:
            print(f"      😴 Sleep: no data for {date_str}")
    except Exception as e:
        print(f"      ⚠️  Sleep fetch failed: {e}")

    # HRV
    try:
        hrv_data = client.get_hrv_data(date_str)
        summary = hrv_data.get("hrvSummary", {})
        if summary and summary.get("lastNightAvg"):
            baseline = summary.get("baseline", {})
            c.execute("""
            INSERT OR REPLACE INTO hrv (
                date, overnight_avg_ms, five_min_high_ms,
                baseline_low, baseline_high, hrv_status, raw_hrv_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                date_str,
                summary.get("lastNightAvg"),
                summary.get("lastNight5MinHigh"),
                baseline.get("balancedLow"),
                baseline.get("balancedUpper"),
                summary.get("status"),
                json.dumps(hrv_data)
            ))
            print(f"      💓 HRV: {summary.get('lastNightAvg')}ms avg | {summary.get('lastNight5MinHigh')}ms peak")
        else:
            print(f"      💓 HRV: no data for {date_str}")
    except Exception as e:
        print(f"      ⚠️  HRV fetch failed: {e}")

    # Body Battery
    try:
        bb_data = client.get_body_battery(date_str, date_str)
        if bb_data and len(bb_data) > 0:
            bb = bb_data[0]
            values = [v[1] for v in bb.get("bodyBatteryValuesArray", []) if v[1] is not None]
            wakeup = values[0] if values else None
            peak = max(values) if values else None
            end = values[-1] if values else None
            c.execute("""
            INSERT OR REPLACE INTO body_battery (
                date, wakeup_level, peak_level, end_level,
                charged, drained, raw_bb_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                date_str,
                wakeup,
                peak,
                end,
                bb.get("charged"),
                bb.get("drained"),
                json.dumps(bb_data)
            ))
            print(f"      🔋 Body Battery: wakeup {wakeup} → peak {peak} → end {end} | +{bb.get('charged')} charged")
        else:
            print(f"      🔋 Body Battery: no data for {date_str}")
    except Exception as e:
        print(f"      ⚠️  Body Battery fetch failed: {e}")

    # Resting HR
    try:
        hr_data = client.get_heart_rates(date_str)
        if hr_data:
            rhr = hr_data.get("restingHeartRate")
            avg7 = hr_data.get("lastSevenDaysAvgRestingHeartRate")
            if rhr:
                c.execute("""
                INSERT OR REPLACE INTO resting_hr (date, resting_hr, seven_day_avg)
                VALUES (?, ?, ?)
                """, (date_str, rhr, avg7))
                print(f"      ❤️  Resting HR: {rhr} bpm | 7-day avg {avg7}")
            else:
                print(f"      ❤️  Resting HR: no data for {date_str}")
    except Exception as e:
        print(f"      ⚠️  Resting HR fetch failed: {e}")

    conn.commit()

def fetch_recent(days=7):
    init_database()
    conn = get_connection()
    client = login_garmin()

    print(f"\n📊 Fetching last {days} days of data...\n")

    print("🏃 ACTIVITIES")
    activities = client.get_activities(0, 20)
    cutoff = datetime.now() - timedelta(days=days)
    new_count = 0

    for act in activities:
        start = act.get("startTimeLocal", "")
        try:
            act_date = datetime.strptime(start[:19], "%Y-%m-%d %H:%M:%S")
        except:
            continue
        if act_date < cutoff:
            continue
        activity_type = act.get("activityType", {})
        type_key = activity_type.get("typeKey", "") if isinstance(activity_type, dict) else str(activity_type)
        if "running" not in type_key.lower() and "run" not in act.get("activityName", "").lower():
            continue
        stored = fetch_and_store_activity(client, act, conn)
        if stored:
            new_count += 1

    print(f"\n   → {new_count} new activities stored\n")

    print("🌙 WELLNESS")
    for i in range(days):
        date_str = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
        fetch_and_store_wellness(client, date_str, conn)

    conn.close()
    print(f"\n✅ Sync complete")

def fetch_latest_activity():
    """Fetch only the most recent activity — used by Hermes after a run"""
    init_database()
    conn = get_connection()
    client = login_garmin()

    activities = client.get_activities(0, 1)
    if not activities:
        print("No activities found")
        return None

    activity = activities[0]
    stored = fetch_and_store_activity(client, activity, conn)
    date_str = activity.get("startTimeLocal", "")[:10]
    fetch_and_store_wellness(client, date_str, conn)

    conn.close()
    return str(activity.get("activityId"))

if __name__ == "__main__":
    fetch_recent(days=14)