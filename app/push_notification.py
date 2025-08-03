from flask import Blueprint,jsonify,request
from firebase_admin import messaging
from app.supabase_client import supabase

fcm_bp = Blueprint('fcm',__name__)

def send_notification(device_token,title = "demo",msg= "demo msg"):
    message = messaging.Message(
        notification = messaging.Notification(
            title = title,
            body = msg
        ),
        token = device_token
    )

    try: 
        response = messaging.send(message)
        return response
    except Exception as e:
        return "Error occured while sending"

@fcm_bp.route("/send-notification", methods=["POST"])
def send_notification():
    data = request.get_json()

    topic = data.get("topic")
    title = data.get("title")
    body = data.get("body")
    professor_name = data.get("professor_name")
    # code = data.get("code")

    if not all([topic, title, body, professor_name]):
        return jsonify({"error": "Missing required fields"}), 400

    try:
        # Send the FCM notification
        message = messaging.Message(
            notification=messaging.Notification(
                title=title,
                body=body
            ),
            topic=topic
        )
        fcm_response = messaging.send(message)

        # Insert into Supabase
        insert_data = {
            "professor_name": professor_name,
            "title": title,
            "body": body,
            "topic": topic
        }

        response = supabase.table("notifications").insert(insert_data).execute()
        return jsonify({"success": True, "message_id": fcm_response}), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    
    # mapping of topics
def map_display_to_subject(subject_display):
    display_map = {
        "Sem 3": "semester_3",
        "Sem 4": "semester_4",
        "Sem 5": "semester_5",
        "Sem 6": "semester_6",
        "Sem 7": "semester_7",
        "Sem 8": "semester_8",
    }
    return display_map.get(subject_display, "common")  # Default to "common" if no match

@fcm_bp.route('/<string:notification_id>', methods=['DELETE'])
def delete_notification_by_id(notification_id):
    try:
        response = supabase.table("notifications").delete().eq("id", notification_id).execute()

        if not response.data:
            return jsonify({"message": "Notification not found"}), 404

        return jsonify({"message": "Notification deleted successfully"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@fcm_bp.route('/delete-notification', methods=['POST'])
def delete_notification():
    data = request.json
    title = data.get('title')
    topic = data.get('topic')  # Use the topic directly
    body = data.get('body')
    professor_name = data.get('professor_name')  # Correct field name

    print("Delete condition:", {
        "title": title,
        "topic": topic,
        "body": body,
        "professor_name": professor_name
    })

    try:
        response = supabase.table("notifications").delete().match({
            "title": title,
            "topic": topic,
            "body": body,
            "professor_name": professor_name
        }).execute()

        if not response.data:
            return jsonify({"message": "No matching records found to delete"}), 404

        return jsonify({"message": "Deleted successfully", "data": response.data}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@fcm_bp.route("/notifications", methods=["GET"])
def get_notifications():
    try:
        response = supabase.table("notifications").select("*").order("created_at", desc=True).execute()
        return jsonify(response.data), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    