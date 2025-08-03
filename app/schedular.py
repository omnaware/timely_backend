import firebase_admin
from firebase_admin import credentials, messaging
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime, timedelta
import time
import logging
from pytz import timezone as pytz_timezone # For timezone-aware datetime objects

# --- Configuration ---
FIREBASE_CRED_PATH = "C:/Users/patil/OneDrive/Desktop/timely/backend/timely-8fda3-firebase-adminsdk-fbsvc-9559680574.json"
# IMPORTANT: Ensure this path is correct and accessible by your application.
# Consider using environment variables or relative paths from your project root.

SUPABASE_MAX_RETRIES = 3
SUPABASE_INITIAL_RETRY_DELAY = 2  # seconds
SCHEDULER_TIMEZONE_STR = "Asia/Kolkata" # timezone 
SCHEDULER_RUN_START_HOUR = 9  # 9 AM
SCHEDULER_RUN_END_HOUR = 18   # 5 PM (job runs up to 16:59:59)


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format='[%(asctime)s] %(levelname)s in %(module)s: %(message)s')


scheduler = None
_firebase_initialized = False
_app_supabase_client = None # Will be set by init_scheduler

# --- Firebase Initialization ---
# def initialize_firebase_app():
#     global _firebase_initialized
#     if not _firebase_initialized and not firebase_admin._apps:
#         try:
#             cred = credentials.Certificate(FIREBASE_CRED_PATH)
#             firebase_admin.initialize_app(cred)
#             _firebase_initialized = True
#             logger.info("Firebase Admin SDK initialized successfully.")
#         except Exception as e:
#             logger.error(f"Firebase Admin SDK initialization failed: {e}", exc_info=True)
#             # Depending on requirements, you might want to raise this error
#             # or allow the app to continue without Firebase notifications.

# --- Supabase Retry Logic ---
def execute_supabase_query_with_retry(query_builder):
    if not _app_supabase_client:
        logger.error("Supabase client not initialized in scheduler.")
        raise Exception("Supabase client not initialized for scheduler.")

    last_exception = None
    for attempt in range(SUPABASE_MAX_RETRIES):
        try:
            return query_builder.execute()
        except Exception as e:
            last_exception = e
            error_str = str(e).lower()
            retryable_errors = ["server disconnected", "connection reset by peer", "read timed out", "connecttimeout"]
            if any(err_msg in error_str for err_msg in retryable_errors):
                delay = SUPABASE_INITIAL_RETRY_DELAY * (2 ** attempt)
                logger.warning(f"Supabase query failed (Attempt {attempt + 1}/{SUPABASE_MAX_RETRIES}): {e}. Retrying in {delay}s...")
                time.sleep(delay)
            else:
                logger.error(f"Supabase query failed with non-retryable error: {e}")
                raise e
    logger.error(f"Supabase query failed after {SUPABASE_MAX_RETRIES} retries.")
    if last_exception:
        raise last_exception
    raise Exception("Supabase query failed after max retries, unknown error.")


# --- Core Scheduler Job ---
def send_lecture_alerts_job():
    # if not _firebase_initialized:
    #     logger.warning("Firebase not initialized. Skipping lecture alerts.")
    #     return
    # if not _app_supabase_client:
    #     logger.warning("Supabase client not available. Skipping lecture alerts.")
    #     return

    try:
        app_timezone = pytz_timezone(SCHEDULER_TIMEZONE_STR)
        now = datetime.now(app_timezone)

        if not (SCHEDULER_RUN_START_HOUR <= now.hour < SCHEDULER_RUN_END_HOUR):
            return

        day_name = now.strftime('%A')
        logger.info(f"Running lecture alerts. Current Time: {now.strftime('%H:%M:%S')}, Day: {day_name}")

        day_query = _app_supabase_client.table("days").select("id").eq("name", day_name)
        day_res = execute_supabase_query_with_retry(day_query)
        if not day_res or not day_res.data:
            logger.warning(f"No day_id found for {day_name}")
            return
        day_id = day_res.data[0]['id']

        timetable_query = (
            _app_supabase_client.table("timetable")
            .select("semester_id, subject_id, time_slot_id")
            .eq("day_id", day_id)
        )
        timetable_res = execute_supabase_query_with_retry(timetable_query)
        if not timetable_res:
            logger.error("Fetching timetable failed after retries.")
            return

        for row in timetable_res.data:
            try:
                slot_query = _app_supabase_client.table("time_slots").select("start_time").eq("id", row["time_slot_id"])
                slot_res = execute_supabase_query_with_retry(slot_query)
                if not slot_res or not slot_res.data:
                    logger.warning(f"No time slot found for id {row['time_slot_id']}")
                    continue

                slot_time_str = slot_res.data[0]["start_time"]
                # Create a timezone-aware datetime object for the slot_time
                slot_time_naive = datetime.strptime(slot_time_str, "%H:%M:%S").time()
                slot_datetime = now.replace(hour=slot_time_naive.hour,
                                            minute=slot_time_naive.minute,
                                            second=slot_time_naive.second,
                                            microsecond=0)

                time_diff_minutes = (slot_datetime - now).total_seconds() / 60.0

                if 1.0 <= time_diff_minutes <= 5.0: # Alert 1 to 5 minutes before
                    subj_query = _app_supabase_client.table("subjects").select("name").eq("id", row["subject_id"])
                    subj_res = execute_supabase_query_with_retry(subj_query)
                    subject_name = subj_res.data[0]["name"] if (subj_res and subj_res.data) else "Lecture"

                    topic = f"semester_{row['semester_id']}"
                    title = "Lecture Alert"
                    body = f"Your {subject_name} lecture is in {int(round(time_diff_minutes))} minutes"

                    message = messaging.Message(
                        notification=messaging.Notification(title=title, body=body),
                        topic=topic
                    )
                    response = messaging.send(message)
                    logger.info(f"SENT: {title} to {topic}: {body}. MSG ID: {response}")

            except Exception as e:
                logger.error(f"Processing timetable entry {row} failed: {e}", exc_info=True)

    except Exception as e:
        logger.critical(f"send_lecture_alerts_job crashed: {e}", exc_info=True)

# --- Scheduler Control ---
def init_scheduler(supabase_client_instance):
    """
    Initializes and starts the scheduler.
    Requires the Supabase client instance from the main app.
    """
    global scheduler, _app_supabase_client
    _app_supabase_client = supabase_client_instance # Store the app's Supabase client

    if not _app_supabase_client:
        logger.error("Supabase client instance not provided to scheduler. Cannot start.")
        return

    # initialize_firebase_app() # Initialize Firebase when scheduler is initialized

    if scheduler and scheduler.running:
        logger.info("Scheduler already running.")
        return

    try:
        scheduler_tz = pytz_timezone(SCHEDULER_TIMEZONE_STR)
        scheduler = BackgroundScheduler(timezone=scheduler_tz)
        scheduler.add_job(
            send_lecture_alerts_job,
            'interval',
            minutes=1,
            id='lecture_alert_job',
            replace_existing=True
        )
        scheduler.start()
        logger.info(f"Scheduler started. Job will run every minute within defined hours ({SCHEDULER_RUN_START_HOUR}:00-{SCHEDULER_RUN_END_HOUR}:00 {SCHEDULER_TIMEZONE_STR}).")
    except Exception as e:
        logger.error(f"Failed to start scheduler: {e}", exc_info=True)

def shutdown_scheduler():
    global scheduler
    if scheduler and scheduler.running:
        try:
            scheduler.shutdown()
            logger.info("Scheduler shut down successfully.")
        except Exception as e:
            logger.error(f"Error shutting down scheduler: {e}", exc_info=True)
    else:
        logger.info("Scheduler not running or not initialized.")