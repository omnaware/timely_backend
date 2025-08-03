from pathlib import Path
from flask import Blueprint, jsonify, request, current_app
import os
import uuid
import shutil
from werkzeug.utils import secure_filename
import json
from app.ai_timetable.extract import extract_ltp_json
import tempfile


# Define Blueprint
test_bp = Blueprint('test', __name__)

# Define allowed extensions
ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg'}

# --- Helper Functions ---
def allowed_file(filename):
    """Checks if the filename has an allowed extension."""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def load_ltp_data(sem_type: str, data_folder: str) -> tuple[dict | None, str]:
    """Loads LTP data from JSON file based on semester type."""
    if not data_folder or not os.path.isdir(data_folder):
        current_app.logger.error(f"Invalid LTP data folder path provided: {data_folder}")
        return None, "error_invalid_folder_path"

    if sem_type == 'even':
        filename = 'even_ltp.json'
    elif sem_type == 'odd':
        filename = 'odd_ltp.json'
    else:
        current_app.logger.error(f"Invalid semester type passed to load_ltp_data: {sem_type}")
        return None, "error_internal_invalid_sem_type"

    filepath = os.path.join(data_folder, filename)
    print(f"LTP folder: {data_folder}, expecting file: {filepath}")
    print(f"Attempting to load LTP data from: {filepath}")

    if not os.path.exists(filepath):
        print(f"LTP data file not found: {filepath}")
        return None, "error_file_not_found"

    try:
        with open(filepath, 'r', encoding='utf-8-sig') as f:
            data = json.load(f)
        print(f"Successfully loaded LTP data from: {filepath}")
        return data, "success"
    except json.JSONDecodeError as e:
        print(f"Invalid JSON in LTP file {filepath}: {e}")
        return None, "error_invalid_json"
    except IOError as e:
        print(f"Error reading LTP file {filepath}: {e}")
        return None, "error_reading_file"
    except Exception as e:
        print(f"Unexpected error loading LTP file {filepath}: {e}", exc_info=True)
        return None, "error_unexpected"

# --- Upload Route ---
@test_bp.route('/upload', methods=['POST'])
def upload_files():
    upload_dir = None
    job_id = str(uuid.uuid4())

    upload_folder_base = current_app.config.get('UPLOAD_FOLDER')
    ltp_data_folder = current_app.config.get('LTP_DATA_FOLDER')
    print(f"LTP Data Folder from config: {ltp_data_folder}")

    if not upload_folder_base:
        current_app.logger.error("UPLOAD_FOLDER is not configured in the Flask app.")
        return jsonify({"error": "Server configuration error: Upload destination not set."}), 500

    if not ltp_data_folder:
        current_app.logger.error("LTP_DATA_FOLDER is not configured in the Flask app.")
        return jsonify({"error": "Server configuration error: LTP data path not set."}), 500

    try:
        sem = request.form.get("sem")
        if not sem or sem.lower() not in ['even', 'odd']:
            return jsonify({"error": "Invalid or missing 'sem' field ('even' or 'odd').", "field": "sem"}), 400
        sem = sem.lower()

        files = request.files
        required_file_keys = (
            ['sem4_file', 'sem6_file', 'sem8_file'] if sem == 'even'
            else ['sem3_file', 'sem5_file', 'sem7_file']
        )

        missing_files = [key for key in required_file_keys if key not in files]
        if missing_files:
            return jsonify({"error": "Missing required files", "missing": missing_files}), 400

        safe_sem_name = secure_filename(sem)
        upload_dir = os.path.join(upload_folder_base, f"{safe_sem_name}_{job_id}")
        try:
            os.makedirs(upload_dir, exist_ok=True)
        except OSError as e:
            current_app.logger.error(f"Failed to create upload directory {upload_dir}: {e}")
            return jsonify({"error": "Server error: Could not create storage directory."}), 500

        saved_files_summary = {}
        for key in required_file_keys:
            file = files[key]
            if not file or not file.filename:
                return jsonify({"error": f"No file provided for {key}", "field": key}), 400

            original_filename = file.filename
            if not allowed_file(original_filename):
                return jsonify({
                    "error": f"Invalid file type for {key}. Allowed: {', '.join(ALLOWED_EXTENSIONS)}",
                    "field": key,
                    "filename": original_filename
                }), 400

            safe_filename = secure_filename(original_filename)
            if not safe_filename:
                safe_filename = f"{key}_upload_{uuid.uuid4().hex[:8]}.dat"

            file_path = os.path.join(upload_dir, safe_filename)
            try:
                file.save(file_path)
                saved_files_summary[key] = {
                    "original_name": original_filename,
                    "saved_name": safe_filename,
                }
                current_app.logger.info(f"Saved file '{original_filename}' as '{safe_filename}'")
            except Exception as e:
                current_app.logger.error(f"Failed to save file '{safe_filename}': {e}", exc_info=True)
                if upload_dir and os.path.exists(upload_dir):
                    shutil.rmtree(upload_dir, ignore_errors=True)
                return jsonify({"error": f"Could not save file for {key}.", "field": key}), 500

        print(f"Attempting to load LTP data for semester type: {sem}")
        loaded_ltp_data, ltp_load_status = load_ltp_data(sem, ltp_data_folder)

        response_data = {
            "message": "Files uploaded successfully.",
            "job_id": job_id,
            "sem": sem,
            "uploaded_files_summary": saved_files_summary,
            "ltp_load_status": ltp_load_status,
        }

        if ltp_load_status == "success":
            response_data["ltp_data"] = loaded_ltp_data
        else:
            response_data["ltp_error_details"] = f"Could not load LTP data (Reason: {ltp_load_status})"

        return jsonify(response_data), 200

    except Exception as e:
        current_app.logger.error(f"Unexpected error during /upload for job {job_id}: {e}", exc_info=True)
        if upload_dir and os.path.exists(upload_dir):
            try:
                shutil.rmtree(upload_dir)
                current_app.logger.info(f"Cleaned up directory {upload_dir} after error.")
            except Exception as cleanup_e:
                current_app.logger.error(f"Failed cleanup: {cleanup_e}")
        return jsonify({"error": "Unexpected server error occurred during upload process."}), 500

# --- LTP Extraction Route ---
@test_bp.route('/extract_ltp', methods=['POST'])
def extract_ltp():
    try:
        # Get uploaded files from the request
        sem = request.form.get("sem")
        if not sem or sem.lower() not in ['even', 'odd']:
            return jsonify({"error": "Invalid or missing 'sem' field ('even' or 'odd').", "field": "sem"}), 400
        sem = sem.lower()
        files = request.files.getlist('files')

        if not files:
            return jsonify({"error": "No files uploaded."}), 400

        file_paths = []
        for file in files:
            if allowed_file(file.filename):
                # Save files to the server
                filename = secure_filename(file.filename)
                file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
                file.save(file_path)

                # Convert to absolute path
                absolute_file_path = os.path.abspath(file_path)
                file_paths.append(absolute_file_path)
                print(f"Saved file: {filename} at {absolute_file_path}")
            else:
                return jsonify({"error": f"Invalid file type for {file.filename}. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"}), 400

        print(f"Attempting to extract LTP from files: {file_paths}")
        # Call the extract_ltp_json method from gemini_model.py
        clean_paths = [Path(p).as_posix() for p in file_paths]
        print(f"Cleaned file paths: {clean_paths}")
        ltp_data = extract_ltp_json(clean_paths)

        return jsonify({
            "message": "LTP extraction successful.",
            "ltp_load_status": "success",
            "ltp_data": ltp_data
        }), 200

    except Exception as e:
        print(f"Error during LTP extraction: {e}")
        return jsonify({"error": "An error occurred during LTP extraction.",
                        "ltp_load_status": ""}), 500


