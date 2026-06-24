# Running Coach Agent - Configuration
# Edit this file with your credentials and personal settings

# ── Garmin ──────────────────────────────────────────
GARMIN_EMAIL = "tjlaaron@gmail.com"
GARMIN_PASSWORD = "Wizard92@"

# ── Athlete Profile ──────────────────────────────────
ATHLETE_NAME = "Aaron"
GOAL_RACE = "Garmin Run KL 10km"
GOAL_RACE_DATE = "2026-11-01"  # Update with exact date
GOAL_TIME_MINUTES = 60         # Sub-60 target

# ── HR Zones (Friel LTHR method) ────────────────────
MAX_HR = 210
RESTING_HR = 58
LTHR = 170                     # Lactate threshold HR
ZONE2_CEILING = 152            # Top of Zone 2 (adjust after recalibration)

# ── Cadence baseline ────────────────────────────────
CADENCE_BASELINE = 171        # Your cemented cadence target
CADENCE_WARNING_LOW = 165     # Alert if below this

# ── Telegram ─────────────────────────────────────────
TELEGRAM_BOT_TOKEN = ""        # Fill in after we create the bot
TELEGRAM_CHAT_ID = ""          # Fill in after we create the bot

# ── Cloudflare ───────────────────────────────────────
CLOUDFLARE_ACCOUNT_ID = ""     # Fill in during Step 7
CLOUDFLARE_API_TOKEN = ""      # Fill in during Step 7
R2_BUCKET_NAME = "running-coach-dashboards"
DASHBOARD_BASE_URL = ""        # e.g. https://runs.yourdomain.com