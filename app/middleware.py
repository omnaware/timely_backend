from functools import wraps
from flask import request, jsonify
from app.config import Config
from supabase import create_client

# Initialize Supabase Client (Ensure you have the correct keys)
supabase_url = Config.SUPABASE_URL
supabase_key = Config.SUPABASE_KEY
supabase = create_client(supabase_url, supabase_key)

def require_role(allowed_roles):
    """Decorator to restrict access based on user role."""
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            token = request.headers.get("Authorization")
            print(f"Full Authorization Header: {request.headers.get('Authorization')}")

            if not token or not token.startswith("Bearer "):
                return jsonify({"error": "Unauthorized"}), 401

            token = token.split(" ")[1]  # Extract the actual token
            try:
                user_response = supabase.auth.get_user(token)  # Verify token
                print(user_response)
                # Check if request failed
                # if user_response.error:
                #     return jsonify({"error": "Invalid token"}), 401

                user_data = user_response.user  # Extract user object
                if not user_data or not hasattr(user_data, "user_metadata"):
                    return jsonify({"error": "User metadata missing"}), 401

                user_role = user_data.user_metadata.get("role", None)  # Extract role
                
                if user_role not in allowed_roles:
                    return jsonify({"error": "Access forbidden"}), 403

            except Exception as e:
                print(f"Auth Error: {str(e)}")  # Debugging
                return jsonify({"error": "Invalid token"}), 401

            return f(*args, **kwargs)
        return wrapper
    return decorator
