from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.middleware import require_role
from app.config import Config
from app.supabase_client import supabase
from app.utils.db_helper import get_id_by_value,get_time_slot_id
from app.utils.helper import get_or_create
from flask import Blueprint, render_template, make_response, current_app, url_for, request
import json
import os
import traceback
from weasyprint import HTML, CSS
# from weasyprint.fonts import FontCon

main_bp = Blueprint('main', __name__)

# supabase_url = Config.SUPABASE_URL
# supabase_key = Config.SUPABASE_KEY
# supabase = create_client(supabase_url, supabase_key)



@main_bp.route('/protected', methods=['GET'])
@require_role(['student','admin'])
def protected():
    return jsonify({"message": "Protected route accessed"})


# for manual time-table making this method is to get the professors list 
@main_bp.route("/professors",methods = ['GET'])
def get_teachers():
    """Returns a list of all teachers"""
    response = supabase.table("teachers").select("*").execute()
    return jsonify(response.data), 200

# to get a subject list of a particular sem 
@main_bp.route("/subjects", methods = ['GET'])
def get_subjects_by_sem():
    sem  = request.args.get("sem")

    if not sem:
        return jsonify({
            "error": "Semester (sem) query parameter is required"
        }),400
    
    try:
        result = supabase.table("subjects").select("*").eq("sem",int(sem)).execute()
        data = result.data

        return jsonify({
            "semester" : sem,
            "count" : len(data),
            "subjects" : data
        }),200
    
    except Exception as e:
        return jsonify({
            "error" : str(e)
        }),500
    

# to get the time-slots alreay predefinec
@main_bp.route('/create-timetable', methods=['POST'])
def create_day_timetable():
    data = request.get_json()
    semester_name = data.get('semester')
    day_name = data.get('day')
    slots = data.get('slots', [])

    try:
        semester_id = get_id_by_value('semesters', 'number', semester_name)
        day_id = get_id_by_value('days', 'name', day_name)

        inserts = []
        for slot in slots:
            subject_name = slot.get('subject')
            lecture_type_name = slot.get('lecture_type')
            professor_name = slot.get('professor')
            batch_name = slot.get('batch', None)  # Optional

            subject_id = get_id_by_value('subjects', 'name', subject_name)
            lecture_type_id = get_id_by_value('lecture_types', 'name', lecture_type_name)
            professor_id = get_id_by_value('teachers', 'name', professor_name)
            time_slot_id = get_time_slot_id(slot['start_time'], slot['end_time'])
            batch_id = get_id_by_value('batches', 'name', batch_name) if batch_name else None

            inserts.append({
                "semester_id": semester_id,
                "day_id": day_id,
                "time_slot_id": time_slot_id,
                "subject_id": subject_id,
                "lecture_type_id": lecture_type_id,
                "professor_id": professor_id,
                "batch_id": batch_id
            })

        res = supabase.table("lectures").insert(inserts).execute()
        if hasattr(res, "error") and res.error:
            return jsonify({"error": res.error.message}), 400

        return jsonify({"message": "Timetable inserted successfully"}), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

def insert_entry(day_id, time_slot_id, semester_id, subject_id, professor_id, lecture_type_id, batch_id):
    data = {
        "day_id": day_id,
        "time_slot_id": time_slot_id,
        "semester_id": semester_id,
        "subject_id": subject_id,
        "professor_id": professor_id,
        "lecture_type_id": lecture_type_id,
        "batch_id": batch_id
    }

    try:
        response = supabase.table("timetable").insert(data).execute()
        print(f"Inserted: {data}")
        return response
    except Exception as e:
        print(f"Error inserting {data}: {e}")
        return None

@main_bp.route('/insert-timetable', methods=['POST'])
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

            for day_name, slots_data in days_data.items():
                # Use 'name' column for days table
                day_id = get_or_create("days", "name", day_name)

                for time_range, lecture_info in slots_data.items():
                    # Use 'slot' column for time_slots table
                    time_slot_id = get_or_create("time_slots", "slot", time_range)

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
    





@main_bp.route('/generate-timetable-pdf', methods=['GET'])
def generate_timetable_pdf_route():
    current_app.logger.info("PDF generation request received (for new target image).")

    # 1. Setup paths
    try:
        app_folder_path = os.path.abspath(current_app.root_path)
        project_root = os.path.dirname(app_folder_path)
        json_data_file = os.path.join(project_root, 'data', 'timetable_data.json')
        css_file_path = os.path.join(current_app.static_folder, 'css', 'timetable_style.css')
        pdf_output_dir = os.path.join(project_root, 'generated_pdfs')
        os.makedirs(pdf_output_dir, exist_ok=True)
        output_pdf_filename = os.path.join(pdf_output_dir, 'timetable_new_target.pdf')
        current_app.logger.debug(f"JSON Path: {json_data_file}, CSS Path: {css_file_path}, PDF Output: {output_pdf_filename}")
    except Exception as e:
        current_app.logger.error(f"Error constructing paths: {e}", exc_info=True)
        return "Internal Server Error: Failed to construct paths.", 500

    # 2. Load JSON Data
    try:
        with open(json_data_file, 'r', encoding='utf-8') as f:
            timetable_data = json.load(f)
    except FileNotFoundError:
        current_app.logger.error(f"Timetable data source not found: {json_data_file}")
        return f"Error: Timetable data source not found. Expected at: {json_data_file}", 500
    except json.JSONDecodeError as e:
        current_app.logger.error(f"Invalid JSON format: {e}")
        return f"Error: Invalid JSON format in data source. {e}", 500
    except Exception as e:
        current_app.logger.error(f"Could not load timetable data: {e}", exc_info=True)
        return "Error: Could not load timetable data.", 500

    # 3. Prepare Data for Template
    try:
        SEMESTERS_ORDER = ["8TH", "6TH", "4TH"] # Using text as in image for semester display
        DAYS_ORDER = ["MON", "TUE", "WED", "THU", "FRI", "SAT"] # Using text as in image

        # Find the actual key for recess from your data if it's explicitly "Recess"
        # This assumes your JSON has entries like: "13:30-14:00": {"subject": "Recess", ...}
        recess_timeslot_key_from_data = None
        for sem_key_loop in timetable_data: # Iterate through actual semester keys in JSON
            for day_key_loop in timetable_data[sem_key_loop]:
                for slot_key_loop, details in timetable_data[sem_key_loop][day_key_loop].items():
                    if isinstance(details, dict) and details.get("subject", "").strip().lower() == "recess":
                        recess_timeslot_key_from_data = slot_key_loop
                        break
                if recess_timeslot_key_from_data: break
            if recess_timeslot_key_from_data: break
        
        # Define the order of time slots as they appear in the image header
        TIME_SLOTS_ORDER_DISPLAY = [
            "10:30to11:30", "11:30to12:30", "12:30to13:30",
            "13:30to14:00", # This is the recess slot display name
            "14:00to15:00", "15:00to16:00", "16:00to17:00"
        ]

        # Map display slot names to actual keys from your JSON data
        # This requires your JSON keys to match the times (e.g., "10:30-11:30")
        TIME_SLOTS_KEYS_FROM_JSON = [
            "10:30-11:30", "11:30-12:30", "12:30-13:30",
            recess_timeslot_key_from_data if recess_timeslot_key_from_data else "13:30-14:00", # Use found recess key or default
            "14:00-15:00", "15:00-16:00", "16:00-17:00"
        ]
        # Ensure no duplicates if recess_timeslot_key_from_data was one of the standard ones
        temp_keys = []
        for k in TIME_SLOTS_KEYS_FROM_JSON:
            if k not in temp_keys:
                temp_keys.append(k)
        TIME_SLOTS_KEYS_FROM_JSON = temp_keys

        current_app.logger.debug(f"Time slot display order: {TIME_SLOTS_ORDER_DISPLAY}")
        current_app.logger.debug(f"Time slot keys from JSON: {TIME_SLOTS_KEYS_FROM_JSON}")


        # --- Colspan Pre-processing (Simplified: NO special recess subject injection) ---
                # --- Colspan Pre-processing (Revised Logic) ---
        processed_timetable = {}
        sem_display_to_json_key = {"8TH": "Eighth", "6TH": "Sixth", "4TH": "Fourth"}
        day_display_to_json_key = {
            "MON": "Monday", "TUE": "Tuesday", "WED": "Wednesday",
            "THU": "Thursday", "FRI": "Friday", "SAT": "Saturday"
        }

        for sem_display in SEMESTERS_ORDER:
            json_sem_key = sem_display_to_json_key.get(sem_display, sem_display)
            processed_timetable[sem_display] = {}
            days_data = timetable_data.get(json_sem_key, {})

            for day_display in DAYS_ORDER:
                json_day_key = day_display_to_json_key.get(day_display, day_display)
                # Initialize all slots for the current row with None or a marker
                # This helps in iterating and applying spans correctly.
                current_row_slots_temp = {slot_key: None for slot_key in TIME_SLOTS_KEYS_FROM_JSON}
                slots_data = days_data.get(json_day_key, {})

                # First pass: Populate with actual entries and mark for spanning
                active_span_data = None
                active_span_count = 0
                active_span_start_slot_key = None

                for i, slot_json_key in enumerate(TIME_SLOTS_KEYS_FROM_JSON):
                    current_entry_from_json = slots_data.get(slot_json_key)
                    current_entry_key_for_comparison = json.dumps(current_entry_from_json, sort_keys=True) \
                                                       if isinstance(current_entry_from_json, dict) else str(current_entry_from_json)
                    
                    expected_active_span_key = json.dumps(active_span_data, sort_keys=True) \
                                               if isinstance(active_span_data, dict) else str(active_span_data)


                    if current_entry_from_json and current_entry_key_for_comparison == expected_active_span_key:
                        # This entry continues the current span
                        active_span_count += 1
                        current_row_slots_temp[slot_json_key] = {'spanned': True, 'original_entry_for_debug': current_entry_from_json}
                    else:
                        # Current entry is different or None, so the previous span (if any) ends here
                        if active_span_count > 0 and active_span_start_slot_key:
                            # Apply the determined span to the starting cell of that span
                            if isinstance(current_row_slots_temp[active_span_start_slot_key], dict):
                                current_row_slots_temp[active_span_start_slot_key]['colspan'] = active_span_count
                            else: # Should not happen if logic is correct, implies start was None
                                current_app.logger.warning(f"Colspan: Tried to set colspan on a non-dict/None for {active_span_start_slot_key}")


                        # Now, start a new potential span with the current_entry
                        if isinstance(current_entry_from_json, dict):
                            active_span_data = current_entry_from_json # The actual data that might span
                            active_span_count = 1
                            active_span_start_slot_key = slot_json_key
                            # Put the actual entry (or a copy) into the temp structure
                            # It will get its colspan updated if it spans further
                            current_row_slots_temp[slot_json_key] = current_entry_from_json.copy()
                            # Ensure it has a default colspan if it's a new, non-null entry
                            if 'colspan' not in current_row_slots_temp[slot_json_key]:
                                current_row_slots_temp[slot_json_key]['colspan'] = 1
                        else: # current_entry is None (empty slot)
                            active_span_data = None # No active span
                            active_span_count = 0
                            active_span_start_slot_key = None
                            current_row_slots_temp[slot_json_key] = None # Mark as empty

                # After iterating through all slots in the row, finalize the last active span (if any)
                if active_span_count > 0 and active_span_start_slot_key:
                    if isinstance(current_row_slots_temp[active_span_start_slot_key], dict):
                        current_row_slots_temp[active_span_start_slot_key]['colspan'] = active_span_count
                    else:
                        current_app.logger.warning(f"Colspan: Tried to set final colspan on a non-dict/None for {active_span_start_slot_key}")
                
                processed_timetable[sem_display][day_display] = current_row_slots_temp
        current_app.logger.debug("Colspan pre-processing complete.")

        # --- Dynamic Faculty List Generation (Your existing logic should be fine) ---
        faculty_mapping = {}
        for sem_orig, days_data_orig in timetable_data.items(): # Iterate original data
             for day_orig, slots_data_orig in days_data_orig.items():
                 for slot_orig, entry_orig in slots_data_orig.items():
                     prof_list_to_check = []
                     if isinstance(entry_orig, dict):
                         # Extract professor initials if provided in format "Subject (XYZ)" or "Professor Name (XYZ)"
                         def get_initials(text):
                             if text and '(' in text and ')' in text:
                                 return text.split('(')[-1].split(')')[0].strip().upper()
                             return None

                         prof_name_full = None
                         initials = None

                         if entry_orig.get("batch") == "All":
                             prof_name_full = entry_orig.get("professor")
                             initials = get_initials(entry_orig.get("subject","")) or get_initials(prof_name_full or "")
                         elif entry_orig.get("batch1"):
                             prof_name_full = entry_orig["batch1"].get("professor")
                             initials = get_initials(entry_orig["batch1"].get("subject","")) or get_initials(prof_name_full or "")
                         # Add similar for batch2 if needed for faculty list

                         if prof_name_full and initials and prof_name_full.strip().lower() not in ["recess", "tbd", ""]:
                             if initials not in faculty_mapping:
                                 faculty_mapping[initials] = prof_name_full.replace('Prof.', '').replace('prof.','').strip().split('(')[0].strip()
                     # Fallback if initials not in subject/prof string:
                     # Your previous logic for parsing initials from full name can go here
                     # ...

        # If faculty_mapping is still empty, try your previous parsing method:
        if not faculty_mapping:
            for sem_orig, days_data_orig in timetable_data.items():
                for day_orig, slots_data_orig in days_data_orig.items():
                    for slot_orig, entry_orig in slots_data_orig.items():
                        prof_list_to_check = []
                        if isinstance(entry_orig, dict):
                            if entry_orig.get("batch") == "All" and entry_orig.get("professor"): prof_list_to_check.append(entry_orig["professor"])
                            if entry_orig.get("batch1") and entry_orig["batch1"].get("professor"): prof_list_to_check.append(entry_orig["batch1"]["professor"])
                            if entry_orig.get("batch2") and entry_orig["batch2"].get("professor"): prof_list_to_check.append(entry_orig["batch2"]["professor"])
                        for prof_name in prof_list_to_check:
                            if prof_name and prof_name.strip().lower() not in ["recess", "tbd", ""]:
                                parts = prof_name.replace('Prof.', '').replace('prof.','').strip().split('(')[0].strip().split()
                                if parts:
                                    initials_guess = "".join(p[0] for p in parts[:-1]) + parts[-1][:1] if len(parts)>1 else parts[0][:3]
                                    initials_guess = initials_guess.upper()
                                    full_name_cleaned = " ".join(parts)
                                    if initials_guess not in faculty_mapping:
                                        faculty_mapping[initials_guess] = full_name_cleaned
        
        sorted_faculty = sorted(faculty_mapping.items())
        # Format: (AGH) - Prof. Ashmita Ghongade
        faculty_list_parts = [f"({initials}) - Prof. {name}" for initials, name in sorted_faculty]
        dynamic_faculty_list_text = ", ".join(faculty_list_parts) or "Faculty list not available."
        current_app.logger.debug(f"Dynamic faculty list: {dynamic_faculty_list_text}")


        header_info = {
            "college": "Shri. Shankarprasad Agnihotri College of Engineering, Ramnagar, Wardha",
            "department": "Department of Computer Science and Engineering",
            "session": "Time Table - (Session-2024-25) Summer-2025",
            "wef": "w.e.f: 15/12/2024" # As in image
        }
        footer_info = {
            "faculty_list_text": f"Name of Faculty: {dynamic_faculty_list_text}",
            "incharge": "TIME TABLE INCHARGE",
            "hod": "HOD"
        }

        context = {
            "header": header_info, "footer": footer_info,
            "semesters_order_display": SEMESTERS_ORDER, # For display in table
            "days_order_display": DAYS_ORDER,         # For display in table
            "time_slots_display": TIME_SLOTS_ORDER_DISPLAY, # For table headers
            "time_slots_keys": TIME_SLOTS_KEYS_FROM_JSON, # For data lookup
            "timetable_processed": processed_timetable,
            "num_semesters": len(SEMESTERS_ORDER)
        }

    except Exception as e:
        current_app.logger.error(f"Error preparing template data: {e}", exc_info=True)
        current_app.logger.error(traceback.format_exc())
        return "Error: Could not process timetable data.", 500

    # 4. Render HTML
    try:
        html_string = render_template('timetable_template.html', **context) # USE NEW TEMPLATE NAME
    except Exception as e:
        current_app.logger.error(f"Template rendering error: {e}", exc_info=True)
        current_app.logger.error(traceback.format_exc())
        return "Error: Failed to render timetable HTML.", 500

    # 5. Generate PDF
    try:
        if not os.path.exists(css_file_path): # Ensure CSS path is correct
            current_app.logger.error(f"CSS file not found: {css_file_path}")
            return f"Error: CSS file missing. Expected at {css_file_path}", 500

        html = HTML(string=html_string, base_url=project_root)
        css = CSS(filename=css_file_path) # Make sure this CSS file is updated

        html.write_pdf(target=output_pdf_filename, stylesheets=[css])
        pdf_bytes = html.write_pdf(stylesheets=[css])

        response = make_response(pdf_bytes)
        response.headers['Content-Type'] = 'application/pdf'
        response.headers['Content-Disposition'] = 'inline; filename=timetable_new_target.pdf'
        return response

    except Exception as e:
        current_app.logger.error(f"PDF generation error: {e}", exc_info=True)
        current_app.logger.error(traceback.format_exc())
        return f"PDF generation error: {e}", 500