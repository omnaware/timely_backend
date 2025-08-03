from flask import Blueprint,jsonify,request
from app.config import Config
from app.utils.encrypt import hash_password
import uuid


auth_bp = Blueprint('auth',__name__)

@auth_bp.route('/register', methods=['POST'])
def registerUser():
    try:
        data = request.json
        email = data.get("email")
        password = data.get("password")
        role = data.get("role")
        supabase = Config.supabase

        if role not in ["student", "professor"]:
            return jsonify({"error": "Invalid role. Must be 'student' or 'professor'."}), 400

        # Check for duplicates
        student_exists = supabase.table("students").select("id").eq("email", email).execute()
        id_exists = supabase.table("students").select("id").eq("abc_id", data.get("abc_id")).execute()
        rollno_exists = supabase.table("students").select("id").eq("rollno", data.get("rollno")).execute()
        professor_exists = supabase.table("professors").select("id").eq("email", email).execute()
        contact_in_professors = supabase.table("professors").select("id").eq("contact_no", data.get("contact_no")).execute()
        fac_id_result = supabase.rpc("generate_fac_id").execute()
        fac_id = fac_id_result.data
        print(fac_id)
        
        if student_exists.data or professor_exists.data:
            return jsonify({"error": "Email is already registered."}), 400
        if contact_in_professors.data:
            return jsonify({"error": "Contact number is already registered."}), 400
        if id_exists.data:
            return jsonify({"error": "ABC ID is already registered."}), 400
        if rollno_exists.data:
            return jsonify({"error": "Roll no is already registered."}), 400

        # Metadata for Supabase Auth
        user_data = {
            "role": role,
            "abc_id": data.get("abc_id") if role == "student" else None,
            "fac_id": fac_id if role == "professor" else None,
            "sem" : data.get("semester") if role == "student" else None 
        }

        # Register user in Supabase Auth
        response = supabase.auth.sign_up({
            "email": email,
            "password": password,
            "options": {
                "data": user_data
            }
        })
        print(response)

        if "error" in response:
            return jsonify({"error": response["error"]["message"]}), 400

        # Insert into student or professor table
        if role == "student":
            supabase.table("students").insert({
                "id": str(uuid.uuid4()),
                "name": data.get("name"),
                "email": email,
                "password": hash_password(password),
                "rollno": data.get("rollno"),
                "abc_id": data.get("abc_id"),
                "sem": data.get("semester"),
                "department": data.get("department"),
                "profile_pic": data.get("profile_pic")
            }).execute()

        elif role == "professor":
            supabase.table("professors").insert({
                "id": str(uuid.uuid4()),
                "name": data.get("name"),
                "email": email,
                "fac_id": fac_id,
                "password": hash_password(password),
                "department": data.get("department"),
                "contact_no": data.get("contact_no"),
                "exp": data.get("exp"),
                "profile_pic": data.get("profile_pic")
            }).execute()

        return jsonify({"message": "User registered successfully!", "role": role})

    except Exception as e:
        return jsonify({"error": str(e)}), 500
