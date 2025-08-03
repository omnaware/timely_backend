import tempfile
import traceback
from flask import Blueprint, jsonify, request,current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.middleware import require_role
from app.config import Config
from app.supabase_client import supabase
from app.utils.db_helper import get_id_by_value,get_time_slot_id
from app.utils.helper import get_or_create
from app.ai_timetable.generate_timetable import generate_timetable
from app.supabase_client import supabase
from werkzeug.utils import secure_filename
import datetime
import os
import uuid
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from flask import current_app # To use logger if needed
from datetime import datetime
import shutil
import json
from app.pdf_generator import create_single_semester_pdf,create_combined_semester_pdf

timetable_bp = Blueprint('timetable',__name__)
# pdf_generator.py (or wherever you keep utility functions)



# @timetable_bp.route('/generate-timetable',methods = ['POST'])
# def generate_timetable_ai():
#     data = request.get_json()
#     prompt = data.get('prompt'),
#     ltp = data.get('ltp')
#     print("data received prompt and LTP generating....")
#     try: 
#         timetable_json = generate_timetable(prompt,ltp)
#         return jsonify(
#             {
#                 "timetable": timetable_json
#             }
#         ),200
#     except Exception as e:
#         return jsonify({"error": "error occured during generating"}),400 

try:
    from app.supabase_client import supabase # Adjust path as needed
    # Check if the import actually resulted in a client object
    if supabase is None:
         print("WARN: Imported supabase client is None. Supabase uploads will be skipped.")
         SUPABASE_AVAILABLE = False
    else:
         # Optional: Check type if needed (might be useful for type hinting/linters)
         # from supabase import Client
         # if not isinstance(supabase, Client): ... handle error ...
         print("INFO: Successfully imported existing Supabase client.")
         SUPABASE_AVAILABLE = True
except ImportError:
    print("WARN: Could not import supabase client from app.supabase_client. Supabase uploads will be skipped.")
    supabase = None # Ensure supabase is None if import fails
    SUPABASE_AVAILABLE = False

@timetable_bp.route('/generate-timetable', methods=['POST'])
def generate_timetable_ai():
    """
    Receives prompt and LTP data, generates timetable, saves JSON,
    creates individual semester PDFs, uploads PDFs, and returns the generated timetable JSON + PDF details.
    """
    # --- Validate Input ---
    if not request.is_json:
        return jsonify({"error": "Request body must be JSON."}), 415

    data = request.get_json()
    prompt = data.get('prompt')
    ltp_data = data.get('ltp') # Key from your example request

    if not prompt or not isinstance(prompt, str):
        return jsonify({"error": "Missing or invalid 'prompt' (string) in request body."}), 400
    if not ltp_data or not isinstance(ltp_data, dict):
        return jsonify({"error": "Missing or invalid 'ltp' (object) in request body."}), 400

    context_id = f"gen_{str(uuid.uuid4())[:8]}"

    # --- Define Paths ---
    generated_base_folder = current_app.config.get('GENERATED_DATA_FOLDER')
    if not generated_base_folder:
         current_app.logger.error("GENERATED_DATA_FOLDER is not configured.")
         return jsonify({"error": "Server configuration error: Generated data path not set."}), 500

    generation_id = str(uuid.uuid4())
    generation_folder = os.path.join(generated_base_folder, generation_id)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    full_json_filename = f"full_timetable_{generation_id}_{timestamp}.json"
    full_json_save_path = os.path.join(generation_folder, full_json_filename)

    # --- Ensure generation directory exists ---
    try:
        os.makedirs(generation_folder, exist_ok=True)
    except OSError as e:
        current_app.logger.error(f"Failed to create generation directory {generation_folder}: {e}")
        return jsonify({"error": "Server error: Could not create storage for generated data."}), 500

    # --- Status Variables ---
    pdf_results = {}
    generated_timetable_dict = None # Initialize

    try:
        # 1. Generate Timetable (Actual Call)
        current_app.logger.info(f"Starting timetable generation task ID: {generation_id}")
        # --- REPLACE WITH YOUR ACTUAL GENERATION CALL ---
        generated_timetable_dict = generate_timetable(prompt, ltp_data)
        current_app.logger.info(f"Timetable generation logic completed for ID: {generation_id}")

        if not generated_timetable_dict or not isinstance(generated_timetable_dict, dict):
             raise ValueError(f"Timetable generation failed or returned invalid data type: {type(generated_timetable_dict)}")
        if "Error" in generated_timetable_dict:
             raise ValueError(f"Timetable generation returned error: {generated_timetable_dict['Error']}")

        # 2. Save Full Generated Timetable JSON Locally
        try:
            with open(full_json_save_path, 'w', encoding='utf-8') as f:
                json.dump(generated_timetable_dict, f, indent=4)
            current_app.logger.info(f"Full generated timetable JSON saved to: {full_json_save_path}")
        except Exception as e:
            current_app.logger.error(f"Failed to save full generated JSON to {full_json_save_path}: {e}", exc_info=True)
            # Log error but proceed

        # 3. Iterate Through Semesters for PDF Generation and Upload
        # --- Supabase Bucket Clearing Logic ---
# Place this BEFORE the loop that iterates through semesters (if you have one)
# and before the code snippet you provided.

        clear_bucket_name = current_app.config.get("SUPABASE_BUCKET_TIMETABLES", "timetables")
        clear_status = "skipped_initial" # Status for the clearing operation

        if SUPABASE_AVAILABLE and supabase:
            current_app.logger.info(f"Attempting to clear Supabase bucket: {clear_bucket_name}")
            try:
        # 1. List files in the bucket's root directory
        # The list method returns a list of dictionaries, each with a 'name' key
        # Supabase list method doesn't require a path for the root.
        # It might return None or an empty list if the bucket is empty.
                list_response = supabase.storage.from_(clear_bucket_name).list()

                if list_response and isinstance(list_response, list):
            # Extract just the names (paths) of the files
                    file_names_to_delete = [item['name'] for item in list_response if 'name' in item]

                    if file_names_to_delete:
                        current_app.logger.info(f"Found {len(file_names_to_delete)} files in bucket {clear_bucket_name}. Attempting to delete...")
                # 2. Remove the files by their names (paths)
                        remove_response = supabase.storage.from_(clear_bucket_name).remove(file_names_to_delete)

                # Supabase storage remove returns a list of deleted objects on success
                        if remove_response and isinstance(remove_response, list):
                            current_app.logger.info(f"Successfully removed {len(remove_response)} files from bucket {clear_bucket_name}.")
                     # You might want to check if the count matches file_names_to_delete
                            clear_status = "success"
                        else:
                     # This case might indicate a partial success or an unexpected response
                            current_app.logger.warning(f"Supabase remove completed but response was unexpected for bucket {clear_bucket_name}. Response: {remove_response}")
                            clear_status = "warning_remove_response"


                    else:
                        current_app.logger.info(f"Bucket {clear_bucket_name} is already empty. No files to delete.")
                        clear_status = "success_already_empty" # Successfully "cleared" because it was already empty

                elif list_response is None:
            # Some Supabase clients might return None for an empty list or on certain errors
                    current_app.logger.warning(f"Supabase list returned None for bucket {clear_bucket_name}. Assuming empty or transient issue.")
                    clear_status = "warning_list_none" # Treat as success if assuming empty, or a warning

        # Note: If list_response is not a list or None, it might be an error object or unexpected.
        # The exception handler below will catch most API errors.

            except Exception as clear_e:
                clear_status = "failed"
                current_app.logger.error(f"Failed to clear Supabase bucket {clear_bucket_name}: {clear_e}", exc_info=True)

        elif not SUPABASE_AVAILABLE:
            clear_status = "skipped_library_missing"
            current_app.logger.warning("Skipping Supabase bucket clear: Library not imported.")
        else: # supabase is None
            clear_status = "skipped_client_none"
            current_app.logger.warning("Skipping Supabase bucket clear: Client not initialized or import failed.")

# --- End Supabase Bucket Clearing Logic ---

# NOW, start your loop processing semesters (if any)...
# for semester in semesters:
#     # ... inside this loop, place the original upload code you provided ...
        for semester_name, semester_data in generated_timetable_dict.items():
            current_app.logger.info(f"Processing PDF for semester: {semester_name} (ID: {generation_id})")
            sem_pdf_status = "pending"
            sem_upload_status = "pending"
            sem_pdf_url = None
            sem_pdf_filename = f"timetable_{secure_filename(semester_name)}.pdf"
            sem_pdf_save_path = os.path.join(generation_folder, sem_pdf_filename)

            try:
                #  Generate PDF for this semester
                if not isinstance(semester_data, dict):
                     current_app.logger.warning(f"Skipping PDF for {semester_name}: Invalid data structure.")
                     raise ValueError("Invalid semester data structure")

                # REPLACE WITH YOUR ACTUAL PDF CREATION CALL 
                create_single_semester_pdf(semester_name, semester_data, sem_pdf_save_path)
                sem_pdf_status = "success"
                current_app.logger.info(f"PDF generated for {semester_name}: {sem_pdf_save_path}")

                # 3b. Upload this semester's PDF to Supabase
                # Use the imported supabase client directly, check if it's available
                if  SUPABASE_AVAILABLE and supabase:
                    bucket_name = current_app.config.get("SUPABASE_BUCKET_TIMETABLES", "timetables")
                    storage_path = f"{sem_pdf_filename}"

                    try:
                        with open(sem_pdf_save_path, 'rb') as f:
                            # Use the imported supabase client instance
                            upload_response = supabase.storage.from_(bucket_name).upload(
                                path=storage_path,
                                file=f,
                                file_options={"content-type": "application/pdf", "upsert": "false"}
                            )
                        current_app.logger.info(f"Supabase upload initiated for {storage_path}")

                        # Get Public URL
                        url_response = supabase.storage.from_(bucket_name).get_public_url(storage_path)
                        sem_pdf_url = url_response
                        sem_upload_status = "success"
                        current_app.logger.info(f"Supabase upload successful for {semester_name}. URL: {sem_pdf_url}")

                    except Exception as upload_e:
                        sem_upload_status = "failed"
                        current_app.logger.error(f"Supabase upload failed for {semester_name} ({storage_path}): {upload_e}", exc_info=True)
                elif not SUPABASE_AVAILABLE:
                    sem_upload_status = "skipped_library_missing"
                    current_app.logger.warning("Skipping Supabase upload: Library not imported.")
                else: # supabase is None
                    sem_upload_status = "skipped_client_none"
                    current_app.logger.warning("Skipping Supabase upload: Client not initialized or import failed.")

            except Exception as pdf_e:
                sem_pdf_status = "failed"
                sem_upload_status = "skipped_pdf_failed"
                current_app.logger.error(f"Processing failed for semester {semester_name}: {pdf_e}", exc_info=True)

            pdf_results[semester_name] = {
                "pdf_generation_status": sem_pdf_status,
                "pdf_upload_status": sem_upload_status,
                "pdf_url": sem_pdf_url
            }

        #  Success Response
        return jsonify({
            "message": "Timetable generation process completed.",
            "generation_id": generation_id,
            "generated_timetable": generated_timetable_dict,
            "pdf_details": pdf_results
        }), 200

    except ValueError as ve:
         current_app.logger.error(f"Value error during timetable processing: {ve}", exc_info=True)
         if os.path.exists(generation_folder): shutil.rmtree(generation_folder, ignore_errors=True)
         return jsonify({"error": f"Timetable Processing Error: {ve}"}), 400
    except Exception as e:
        current_app.logger.error(f"Unexpected error during timetable generation process: {e}", exc_info=True)
        if os.path.exists(generation_folder): shutil.rmtree(generation_folder, ignore_errors=True)
        return jsonify({"error": "An unexpected server error occurred during timetable generation."}), 500

@timetable_bp.route('/insert-timetable', methods=['POST'])
def insert_full_timetable_atomic():

    """
    Receives a full timetable JSON and attempts to insert it into the
    Supabase 'timetable' table. If any error occurs during processing
    (ID lookup/creation failure, invalid data structure), the entire
    operation is halted, and no data is inserted. Also handles
    errors during the final bulk insert operation itself.
    """
    timetable_data = request.get_json()
    if not timetable_data:
        return jsonify({"status": "error", "message": "No JSON data received"}), 400
    # Clear existing timetable data
    print("Deleting existing timetable records...")
    delete_response = supabase.table("timetable").delete().neq("id", -1).execute()
    if hasattr(delete_response, 'error') and delete_response.error:
        return jsonify({"status": "error", "message": f"Failed to clear existing timetable: {delete_response.error.message}"}), 500
    inserts_to_perform = []
    # Collect structural errors found during iteration. Lookup/creation errors
    # will be caught by the main try/except block.
    structural_errors = []

    try:
        # PHASE 1: Process JSON, Collect IDs and Structural Errors
        print("Starting timetable processing...")
        for semester_name, days_data in timetable_data.items():
            # Use 'name' column for semesters table lookup/creation
            # get_or_create will raise Exception on failure, caught by the outer try/except
            semester_id = get_or_create("semesters", "name", semester_name)
            print(semester_id,semester_name)
            for day_name, slots_data in days_data.items():
                # Use 'name' column for days table
                day_id = get_or_create("days", "name", day_name)
                print(day_id,day_name)
                for time_range, lecture_info in slots_data.items():
                    # Use 'slot' column for time_slots table
                    time_slot_id = get_or_create("time_slots", "slot", time_range)
                    print(time_slot_id,time_range)
                    # --- Validate lecture_info structure ---
                    if not isinstance(lecture_info, dict):
                        structural_errors.append(f"Invalid data format for slot {time_range} on {day_name}, {semester_name}: Expected dict, got {type(lecture_info)}")
                        continue # Skip this slot, but continue processing others to find all structural errors

                    # --- Process Single Entry (All Batch) ---
                    if "subject" in lecture_info and "batch" in lecture_info:
                        subject_name = lecture_info.get("subject")
                        prof_name = lecture_info.get("professor")
                        lec_type_name = lecture_info.get("lecture_type")
                        batch_name = lecture_info.get("batch")

                        # get_or_create calls will raise exceptions if they fail
                        subject_id = get_or_create("subjects", "name", subject_name)
                        professor_id = get_or_create("teachers", "name", prof_name)
                        lecture_type_id = get_or_create("lecture_types", "name", lec_type_name)
                        batch_id = get_or_create("batches", "name", batch_name)

                        inserts_to_perform.append({
                            "semester_id": semester_id, "day_id": day_id, "time_slot_id": time_slot_id,
                            "subject_id": subject_id, "professor_id": professor_id,
                            "lecture_type_id": lecture_type_id, "batch_id": batch_id
                        })

                    # --- Process Multi-Batch Entry ---
                    elif any(key.lower().startswith("batch") for key in lecture_info.keys()):
                         for batch_name, details in lecture_info.items():
                            if not isinstance(details, dict) or "subject" not in details:
                                structural_errors.append(f"Invalid structure for batch '{batch_name}' in slot {time_range} on {day_name}, {semester_name}")
                                continue # Skip this batch entry, look for more errors

                            subject_name = details.get("subject")
                            prof_name = details.get("professor")
                            lec_type_name = details.get("lecture_type")

                            subject_id = get_or_create("subjects", "name", subject_name)
                            professor_id = get_or_create("teachers", "name", prof_name)
                            lecture_type_id = get_or_create("lecture_types", "name", lec_type_name)
                            batch_id = get_or_create("batches", "name", batch_name)

                            inserts_to_perform.append({
                                "semester_id": semester_id, "day_id": day_id, "time_slot_id": time_slot_id,
                                "subject_id": subject_id, "professor_id": professor_id,
                                "lecture_type_id": lecture_type_id, "batch_id": batch_id
                            })
                    # --- Handle Unrecognized Structure ---
                    else:
                         structural_errors.append(f"Unrecognized structure for slot {time_range} on {day_name}, {semester_name}: {lecture_info}")
                         continue # Skip this slot, look for more errors

        # --- End of loops ---
        print("Finished initial processing pass.")

        # PHASE 2: Check for Structural Errors found during processing
        if structural_errors:
            print(f"Found {len(structural_errors)} structural errors. Halting operation.")
            return jsonify({
                "status": "error",
                "message": "Invalid data structure found in timetable JSON. No data inserted.",
                "errors": structural_errors
            }), 400 # Bad Request - client sent malformed data

        # PHASE 3: Perform Bulk Insert (only if no exceptions occurred and no structural errors)
        if not inserts_to_perform:
            print("Processing complete. No valid entries found to insert.")
            return jsonify({"status": "success", "message": "No timetable entries found to insert."}), 200

        print(f"Attempting bulk insert of {len(inserts_to_perform)} records...")
        insert_response = supabase.table("timetable").insert(inserts_to_perform).execute()

        # Check for errors during the bulk insert itself
        if hasattr(insert_response, 'error') and insert_response.error:
            # This error is from Supabase/PostgreSQL (e.g., unique constraint violation)
            print(f"!!! Supabase Bulk Insert Error: {insert_response.error}")
            error_details = getattr(insert_response.error, 'details', '')
            error_hint = getattr(insert_response.error, 'hint', '')
            error_code = getattr(insert_response.error, 'code', '') # e.g., '23505' for unique violation
            error_message = f"Database error during bulk insert (Code: {error_code}): {insert_response.error.message}. Details: {error_details}. Hint: {error_hint}"

            # Determine response code based on error type if possible
            status_code = 400 if error_code == '23505' else 500 # 400 for unique constraint, 500 for others
            return jsonify({"status": "error", "message": error_message}), status_code

        # PHASE 4: Success
        inserted_count = len(insert_response.data) if hasattr(insert_response, 'data') else len(inserts_to_perform)
        print(f"Bulk insert successful. {inserted_count} records inserted.")
        return jsonify({
            "status": "success",
            "message": f"Timetable inserted successfully.",
            "inserted_count": inserted_count
        }), 201 # 201 Created

    except Exception as e:
        # Catch failures from get_or_create or other unexpected Python errors during PHASE 1
        print(f"!!! An unexpected error occurred during processing: {e}")
        # print(traceback.format_exc()) # Log the full traceback for debugging
        # Since an error occurred before the insert phase, nothing was inserted.
        return jsonify({
            "status": "error",
            "message": f"Processing failed: {str(e)}. No data inserted."
            }), 500 # Internal Server Error (or potentially 400 if the error context suggests bad input)
    

# To get the timetable of particualr sem and day
@timetable_bp.route("/get-timetable", methods=['GET'])
def get_timetable():
    semester_name = request.args.get('semester')
    day_name = request.args.get('day')

    if not semester_name:
        return jsonify({"error": "Missing required query parameter: 'semester'"}), 400

    try:
        # Get semester ID
        sem_res = supabase.table("semesters").select("id").eq("name", semester_name).single().execute()
        if not sem_res.data:
            return jsonify({"error": f"Semester '{semester_name}' not found"}), 404
        semester_id = sem_res.data["id"]

        # If day filter is provided, get day ID
        day_id = None
        if day_name:
            day_res = supabase.table("days").select("id").eq("name", day_name).single().execute()
            if not day_res.data:
                return jsonify({"error": f"Day '{day_name}' not found"}), 404
            day_id = day_res.data["id"]

        # Build the select string (similar to SQL LEFT JOINs)
        select_query = """
            id,
            semesters ( name ),
            days ( name ),
            time_slots ( start_time, end_time ),
            subjects ( name, code ),
            teachers ( code ),
            lecture_types ( name ),
            batches ( name )
        """

        # Query the timetable table using flat FK columns
        query = supabase.table("timetable").select(select_query)

        query = query.eq("semester_id", semester_id)
        if day_id:
            query = query.eq("day_id", day_id)

        response = query.order("day_id").execute()

        if hasattr(response, 'error') and response.error:
            return jsonify({"error": f"Supabase error: {response.error.message}"}), 500

        if not response.data:
            return jsonify([]), 200

        formatted_data = []
        for row in response.data:
            semesters = row.get("semesters") or {}
            days = row.get("days") or {}
            ts = row.get("time_slots") or {}
            subjects = row.get("subjects") or {}
            teachers = row.get("teachers") or {}
            lecture_types = row.get("lecture_types") or {}
            batches = row.get("batches") or {}

            formatted_data.append({
                "id": row.get("id"),
                "semester": semesters.get("name", "N/A"),
                "day": days.get("name", "N/A"),
                "time_slot": f"{ts.get('start_time', '')} - {ts.get('end_time', '')}" if ts else "N/A",
                "subject": subjects.get("name", "N/A"),
                "subject_code": subjects.get("code", "N/A"),
                "professor_code": teachers.get("code", "N/A"),
                "lecture_type": lecture_types.get("name", "N/A"),
                "batch": batches.get("name", "N/A"),
            })

        return jsonify(formatted_data), 200

    except Exception as e:
        print(f"Exception while fetching timetable: {e}")
        return jsonify({"error": str(e)}), 500

# to update a particular slot 
@timetable_bp.route('/update-slot', methods=['PUT'])
def update_slot():
    data = request.get_json()

    try:
        semester_id = supabase.table("semesters").select("id").eq("name", data["semester"]).single().execute().data["id"]
        day_id = supabase.table("days").select("id").eq("name", data["day"]).single().execute().data["id"]
        batch_id = supabase.table("batches").select("id").eq("name", data["batch"]).single().execute().data["id"]

        # Extract start and end time from the time_slot string
        start_time, end_time = map(str.strip, data["time_slot"].split("-"))
        time_slot_id = supabase.table("time_slots").select("id")\
            .eq("start_time", start_time).eq("end_time", end_time).single().execute().data["id"]

        subject_id = supabase.table("subjects").select("id")\
            .eq("name", data["subject"]).eq("code", data["subject_code"]).single().execute().data["id"]

        lecture_type_id = supabase.table("lecture_types").select("id")\
            .eq("name", data["lecture_type"]).single().execute().data["id"]

        professor_id = None
        if data.get("professor_code"):
            professor_id = supabase.table("teachers").select("id").eq("code", data["professor_code"]).single().execute().data["id"]

        # Find timetable record to update
        timetable_row = supabase.table("timetable").select("id")\
            .eq("semester_id", semester_id)\
            .eq("day_id", day_id)\
            .eq("time_slot_id", time_slot_id)\
            .eq("batch_id", batch_id)\
            .single().execute().data

        if not timetable_row:
            return jsonify({"error": "Slot not found"}), 404

        update_data = {
            "subject_id": subject_id,
            "lecture_type_id": lecture_type_id,
            "professor_id": professor_id,
        }

        updated = supabase.table("timetable").update(update_data).eq("id", timetable_row["id"]).execute()
        return jsonify({"message": "Slot updated successfully", "data": updated.data}), 200

    except Exception as e:
        print("Update error:", e)
        return jsonify({"error": str(e)}), 500


@timetable_bp.route('/add-slot', methods=['POST'])
def add_slot():
    data = request.get_json()

    VALID_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    VALID_TIME_SLOTS = [
        ("10:30:00", "11:30:00"),
        ("11:30:00", "12:30:00"),
        ("12:30:00", "13:30:00"),
        ("13:30:00", "14:00:00"),
        ("14:00:00", "15:00:00"),
        ("15:00:00", "16:00:00"),
        ("16:00:00", "17:00:00"),
    ]

    try:
        # Validate day
        if data["day"] not in VALID_DAYS:
            return jsonify({"message": f"Invalid day: { data['day']}","success":False}), 400

        # Extract and validate time slot
        start_time, end_time = map(str.strip, data["time_slot"].split("-"))
        if (start_time, end_time) not in VALID_TIME_SLOTS:
            return jsonify({"message": f"Invalid time slot: {data['time_slot'],"success":False}"}), 400

        # Get all required foreign keys
        semester = supabase.table("semesters").select("id").eq("name", data["semester"]).limit(1).execute()
        if not semester.data:
            return jsonify({"message": f"Semester '{data['semester']}' not found","success":False}), 404
        semester_id = semester.data[0]["id"]
        day = supabase.table("days").select("id").eq("name", data["day"]).limit(1).execute()
        if not day.data:
            return jsonify({"message": f"Day '{data['day']}' not found","success":False}), 404
        day_id = day.data[0]["id"]

        # Time Slot
        start_time, end_time = map(str.strip, data["time_slot"].split("-"))
        ts = supabase.table("time_slots").select("id").eq("start_time", start_time).eq("end_time", end_time).limit(1).execute()
        if not ts.data:
            return jsonify({"message": f"Time slot '{data['time_slot']}' not found","success":False}), 404
        time_slot_id = ts.data[0]["id"]

        # Batch
        batch = supabase.table("batches").select("id").eq("name", data["batch"]).limit(1).execute()
        if not batch.data:
            return jsonify({"message": f"Batch '{data['batch']}' not found","success":False}), 404
        batch_id = batch.data[0]["id"]

        # Subject
        subject = supabase.table("subjects").select("id").eq("name", data["subject"]).eq("code", data["subject_code"]).limit(1).execute()
        if not subject.data:
            return jsonify({"message": "Subject not found","success":False}), 404
        subject_id = subject.data[0]["id"]

        # Lecture Type
        lecture_type = supabase.table("lecture_types").select("id").eq("name", data["lecture_type"]).limit(1).execute()
        if not lecture_type.data:
            return jsonify({"message": f"Lecture type '{data['lecture_type']}' not found","success":False}), 404
        lecture_type_id = lecture_type.data[0]["id"]

        # Professor (optional)
        professor_id = None
        if data.get("professor_code"):
            prof = supabase.table("teachers").select("id").eq("code", data["professor_code"]).limit(1).execute()
            if not prof.data:
                return jsonify({"error": f"Professor with code '{data['professor_code']}' not found"}), 404
            professor_id = prof.data[0]["id"]
# thi 
        professor_id = None
        if data.get("professor_code"):
            professor_id = supabase.table("teachers").select("id").eq("code", data["professor_code"]).single().execute().data["id"]

        # Check if the slot already exists (based on unique constraint)
        existing = supabase.table("timetable").select("id")\
            .eq("semester_id", semester_id)\
            .eq("day_id", day_id)\
            .eq("time_slot_id", time_slot_id)\
            .eq("batch_id", batch_id)\
            .execute().data

        if existing:
            return jsonify({"message": "Slot already exists for this semester, day, time, and batch","success":False}), 409

        # Insert new slot
        new_slot = {
            "semester_id": semester_id,
            "day_id": day_id,
            "time_slot_id": time_slot_id,
            "batch_id": batch_id,
            "subject_id": subject_id,
            "lecture_type_id": lecture_type_id,
            "professor_id": professor_id
        }

        result = supabase.table("timetable").insert(new_slot).execute()
        return jsonify({"message": "Slot added successfully","success":True}), 201

    except Exception as e:
        print("Add error:", e)
        return jsonify({"message": str(e),"success":False}), 500


# delete
@timetable_bp.route('/delete-slot', methods=['POST'])
def delete_slot():
    data = request.get_json()

    try:
        semester_id = supabase.table("semesters").select("id").eq("name", data["semester"]).single().execute().data["id"]
        day_id = supabase.table("days").select("id").eq("name", data["day"]).single().execute().data["id"]

        # Extract start and end time
        start_time, end_time = map(str.strip, data["time_slot"].split("-"))
        time_slot_id = supabase.table("time_slots").select("id")\
            .eq("start_time", start_time).eq("end_time", end_time).single().execute().data["id"]

        # Optional: batch, default to "All"
        batch_name = data.get("batch", "All")
        batch_id = supabase.table("batches").select("id").eq("name", batch_name).single().execute().data["id"]

        # Find timetable row
        timetable_row = supabase.table("timetable").select("id")\
            .eq("semester_id", semester_id)\
            .eq("day_id", day_id)\
            .eq("time_slot_id", time_slot_id)\
            .eq("batch_id", batch_id)\
            .single().execute().data

        if not timetable_row:
            return jsonify({"error": "Slot not found","success":False}), 404

        # Delete it
        supabase.table("timetable").delete().eq("id", timetable_row["id"]).execute()
        return jsonify({"message": "Slot deleted successfully","success":True}), 200

    except Exception as e:
        print("Delete error:", e)
        return jsonify({"error": str(e)}), 500

@timetable_bp.route("/add_weekly_timetable", methods=["POST"])
def add_weekly_timetable():
    data = request.get_json()

    # Get semester ID
    semester = supabase.table("semesters").select("id").eq("name", data["semester"]).limit(1).execute()
    if not semester.data:
        return jsonify({"error": f"Semester '{data['semester']}' not found"}), 404
    semester_id = semester.data[0]["id"]

    # Loop over each day and insert slots
    for day_name, slots in data["timetable"].items():
        day = supabase.table("days").select("id").eq("name", day_name).limit(1).execute()
        if not day.data:
            return jsonify({"error": f"Day '{day_name}' not found"}), 404
        day_id = day.data[0]["id"]

        for slot in slots:
            # Parse time slot
            start_time, end_time = map(str.strip, slot["time_slot"].split("-"))
            time_slot = supabase.table("time_slots").select("id").eq("start_time", start_time).eq("end_time", end_time).limit(1).execute()
            if not time_slot.data:
                return jsonify({"error": f"Time slot '{slot['time_slot']}' not found"}), 404
            time_slot_id = time_slot.data[0]["id"]

            # Subject
            subject = supabase.table("subjects").select("id").eq("name", slot["subject"]).eq("code", slot["subject_code"]).limit(1).execute()
            if not subject.data:
                return jsonify({"error": f"Subject '{slot['subject']}' not found"}), 404
            subject_id = subject.data[0]["id"]

            # Professor (optional)
            professor_id = None
            if slot.get("professor_code"):
                prof = supabase.table("teachers").select("id").eq("code", slot["professor_code"]).limit(1).execute()
                if not prof.data:
                    return jsonify({"error": f"Professor '{slot['professor_code']}' not found"}), 404
                professor_id = prof.data[0]["id"]

            # Lecture type
            lt = supabase.table("lecture_types").select("id").eq("name", slot["lecture_type"]).limit(1).execute()
            if not lt.data:
                return jsonify({"error": f"Lecture type '{slot['lecture_type']}' not found"}), 404
            lecture_type_id = lt.data[0]["id"]

            # Batch
            batch = supabase.table("batches").select("id").eq("name", slot["batch"]).limit(1).execute()
            if not batch.data:
                return jsonify({"error": f"Batch '{slot['batch']}' not found"}), 404
            batch_id = batch.data[0]["id"]

            # Check if entry already exists
            existing = supabase.table("timetable").select("id")\
                .eq("semester_id", semester_id)\
                .eq("day_id", day_id)\
                .eq("time_slot_id", time_slot_id)\
                .eq("batch_id", batch_id)\
                .execute()

            if existing.data:
                continue  # Skip inserting if already exists

            # Insert into timetable
            supabase.table("timetable").insert({
                "semester_id": semester_id,
                "day_id": day_id,
                "time_slot_id": time_slot_id,
                "subject_id": subject_id,
                "professor_id": professor_id,
                "lecture_type_id": lecture_type_id,
                "batch_id": batch_id
            }).execute()

    return jsonify({"message": "Weekly timetable added successfully"}), 200

# drag time slots backend funcion to update the time slots
@timetable_bp.route("/swap-time-slots", methods=["POST"])
def swap_time_slots():
    data = request.get_json()
    id1 = data.get("id1")
    id2 = data.get("id2")

    if not id1 or not id2:
        return jsonify({"error": "Missing id1 or id2"}), 400

    try:
        response = supabase.rpc("swap_timetable_entries_by_id", {"entry_id1": id1, "entry_id2": id2}).execute()

        return jsonify({"message": "Time slots swapped successfully"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500




@timetable_bp.route('/generate_combined_timetable', methods=['POST'])
def generate_and_upload_individual_timetables_from_data():
    """
    Receives timetable data for multiple semesters in the request body,
    generates individual PDFs for each semester, and uploads them to Supabase
    using the global Anon Key client. Clears the bucket first.
    Relies on Supabase RLS policies allowing these operations for the Anon Key.
    """
    log = current_app.logger

    # --- Input Validation ---
    if not request.is_json:
        log.warning("Received non-JSON or empty request body for individual PDFs generation.")
        return jsonify({"error": "Request body must be JSON."}), 415

    request_data = request.get_json()
    # Expected structure: {"semester_data": {"Sem 1": {...}, "Sem 2": {...}, "Sem 3": {...}}}
    semesters_data = request_data.get('semester_data')

    if not isinstance(semesters_data, dict) or not semesters_data:
        log.warning("Missing or invalid 'semester_data' (dictionary mapping semester names to data) in request body.")
        return jsonify({"error": "Invalid request body: Missing or invalid 'semester_data'."}), 400


    # --- Supabase Bucket Clearing Logic (Using Global Anon Key Client) ---
    # Place this BEFORE processing semesters
    clear_bucket_name = current_app.config.get("SUPABASE_BUCKET_TIMETABLES", "timetables")
    clear_status = "skipped_initial" # Status for the clearing operation

    if SUPABASE_AVAILABLE and supabase: # Check if global client is available
        current_app.logger.info(f"Attempting to clear Supabase bucket: {clear_bucket_name} using Anon Key client.")
        try:
            # Use the global 'supabase' client for listing
            list_response = supabase.storage.from_(clear_bucket_name).list()

            if list_response and isinstance(list_response, list):
                # Extract just the names (paths) of the files
                file_names_to_delete = [item['name'] for item in list_response if 'name' in item]

                if file_names_to_delete:
                    current_app.logger.info(f"Found {len(file_names_to_delete)} files in bucket {clear_bucket_name}. Attempting to delete using Anon Key client...")
                    # Use the global 'supabase' client for removing
                    remove_response = supabase.storage.from_(clear_bucket_name).remove(file_names_to_delete)

                    # Supabase storage remove returns a list of deleted objects on success
                    if remove_response and isinstance(remove_response, list):
                         current_app.logger.info(f"Successfully removed {len(remove_response)} files from bucket {clear_bucket_name}.")
                         clear_status = "success" # Indicates remove was called and returned a list
                         # Note: This doesn't guarantee *all* were removed if RLS prevented some.
                         # Check if len(remove_response) matches len(file_names_to_delete) for full confirmation if needed.
                    else:
                         # This case might indicate a partial success or an unexpected response
                         current_app.logger.warning(f"Supabase remove completed but response was unexpected for bucket {clear_bucket_name} using Anon Key client. Response: {remove_response}")
                         clear_status = "warning_remove_response"

                else:
                    current_app.logger.info(f"Bucket {clear_bucket_name} is already empty. No files to delete.")
                    clear_status = "success_already_empty" # Successfully "cleared" because it was already empty

            elif list_response is None:
                 # Some Supabase clients might return None for an empty list or on certain errors
                 current_app.logger.warning(f"Supabase list returned None for bucket {clear_bucket_name} using Anon Key client. Assuming empty or transient issue.")
                 clear_status = "warning_list_none" # Treat as success if assuming empty, or a warning

            # Note: If list_response is not a list or None, it might be an error object or unexpected.
            # The exception handler below will catch most API errors.

        except Exception as clear_e:
            clear_status = "failed"
            current_app.logger.error(f"Failed to clear Supabase bucket {clear_bucket_name} using Anon Key client: {clear_e}", exc_info=True)

    elif not SUPABASE_AVAILABLE:
        clear_status = "skipped_library_missing"
        current_app.logger.warning("Skipping Supabase bucket clear: Supabase library not imported.")
    else: # supabase is None
        clear_status = "skipped_client_none"
        current_app.logger.warning("Skipping Supabase bucket clear: Global Supabase client not initialized.")
    # --- End Supabase Bucket Clearing Logic ---


    # --- Process each semester ---
    pdf_results = {} # Dictionary to store results for each PDF

    # Iterate through the received semester data
    for semester_name, semester_data in semesters_data.items():
        log.info(f"Processing individual PDF for semester: {semester_name} from request data.")
        sem_pdf_status = "pending"
        sem_upload_status = "pending"
        sem_pdf_url = None
        # Use the same filename pattern as generate-timetable
        sem_pdf_filename = f"timetable_{secure_filename(semester_name)}.pdf"
        temp_file_path = None # Temporary file path for THIS specific PDF

        try:
            # --- Create a temporary file for this specific PDF ---
            # Using tempfile.NamedTemporaryFile ensures unique names and handles cleanup better
            with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp_file:
                 temp_file_path = tmp_file.name # Get the full path


            # --- Generate PDF for this semester (using your single PDF function) ---
            if not isinstance(semester_data, dict):
                log.warning(f"Skipping PDF generation for {semester_name}: Invalid data structure in request.")
                # Add a result entry even for skipped generation
                sem_pdf_status = "skipped_invalid_data"
                sem_upload_status = "skipped_pdf_failed"
                # Skip to the finally block for cleanup
                continue # Use continue to go to the next item in the loop


            # Make sure create_single_semester_pdf is correctly imported and available
            create_single_semester_pdf(semester_name, semester_data, temp_file_path)
            sem_pdf_status = "success"
            log.info(f"PDF generated for {semester_name} at: {temp_file_path}")


            # --- Upload this semester's PDF to Supabase (Using Global Anon Key Client) ---
            # Use the global 'supabase' client directly
            if SUPABASE_AVAILABLE and supabase: # Check if global client is available
                bucket_name = current_app.config.get("SUPABASE_BUCKET_TIMETABLES", "timetables")
                storage_path = sem_pdf_filename # Destination path in Supabase Storage

                log.info(f"Attempting Supabase upload for {semester_name} to bucket '{bucket_name}' path '{storage_path}' from temp path '{temp_file_path}' using Anon Key client.")

                try:
                    with open(temp_file_path, 'rb') as f:
                        # Use the global 'supabase' client instance for the upload
                        # Use upsert=true to overwrite existing file with the same name
                        # This is important as you're potentially generating for the same semester multiple times
                        upload_response = supabase.storage.from_(bucket_name).upload(
                            path=storage_path, # Destination path in Supabase Storage
                            file=f,            # The file object from the temporary path
                            file_options={"content-type": "application/pdf", "upsert": "true"} # <<< Use upsert=true
                        )
                    log.info(f"Supabase upload initiated using Anon Key client for {storage_path}")

                    # Get Public URL (using the global 'supabase' client)
                    url_response = supabase.storage.from_(bucket_name).get_public_url(storage_path)
                    sem_pdf_url = url_response
                    sem_upload_status = "success"
                    log.info(f"Supabase upload successful for {semester_name}. URL: {sem_pdf_url}")

                except Exception as upload_e:
                    sem_upload_status = "failed"
                    # Log the specific upload error, indicating Anon Key client was used
                    log.error(f"Supabase upload failed for {semester_name} ({storage_path}) using Anon Key client: {upload_e}", exc_info=True)
                    # DO NOT re-raise here, we want to continue processing other semesters

            elif not SUPABASE_AVAILABLE:
                sem_upload_status = "skipped_library_missing"
                log.warning(f"Skipping Supabase upload for {semester_name}: Supabase library not imported.")
            else: # supabase is None
                sem_upload_status = "skipped_client_none"
                log.warning(f"Skipping Supabase upload for {semester_name}: Global Supabase client not initialized.")


        except Exception as pdf_e:
             # Catch errors during PDF generation for this specific semester (e.g., from create_single_semester_pdf)
            sem_pdf_status = "failed"
            sem_upload_status = "skipped_pdf_failed" # Upload skipped because PDF generation failed
            log.error(f"Processing failed for semester {semester_name}: {pdf_e}", exc_info=True)

        finally:
            # --- Clean up the temporary file for THIS semester ---
            # This runs regardless of whether an exception occurred during generation or upload
            if temp_file_path and os.path.exists(temp_file_path):
                try:
                    os.unlink(temp_file_path) # Use os.unlink for robustness
                    log.info(f"Cleaned up temporary file for {semester_name}: {temp_file_path}")
                except Exception as cleanup_e:
                    # Log cleanup errors but don't block the primary response/error
                    log.error(f"Failed to clean up temporary file for {semester_name} {temp_file_path}: {cleanup_e}", exc_info=True)


        # --- Store results for this semester ---
        pdf_results[semester_name] = {
            "pdf_generation_status": sem_pdf_status,
            "pdf_upload_status": sem_upload_status,
            "pdf_url": sem_pdf_url
        }


    # --- Final Response ---
    # Check if any semesters were processed and return summary
    if not pdf_results:
         # This case might happen if semesters_data was empty after validation,
         # or if the loop somehow didn't run.
         log.warning("No semesters were processed from the request data.")
         return jsonify({
             "status": "warning",
             "message": "No valid semester data provided for processing."
         }), 200


    # If we processed at least one semester, return the results for all
    # Determine overall status based on individual upload statuses
    overall_status = "success"
    message = "Individual timetable PDF generation and upload process completed."
    if any(res['pdf_upload_status'] != 'success' for res in pdf_results.values()):
        overall_status = "partial_success_or_failure"
        message = "Individual timetable PDF generation and upload process completed with some errors or skips."

    return jsonify({
        "status": overall_status,
        "message": message,
        "pdf_details": pdf_results # Return PDF status and URLs for each semester
    }), 200 # Return 200 OK with status field indicating partial failure if any
