from app.supabase_client import supabase

# Generic helper for ID fetch
def get_id_by_value(table, column, value):
    try:
        response = supabase.table(table).select("id").eq(column, value).execute()
        if response.data and len(response.data) > 0:
            return response.data[0]['id']
        else:
            return None  # Not found
    except Exception as e:
        print(f"Error fetching ID from {table}: {e}")
        return None

# Time slot-specific helper
def get_time_slot_id(start_time, end_time):
    try:
        response = supabase.table("time_slots").select("id").eq("start_time", start_time).eq("end_time", end_time).execute()
        if response.data and len(response.data) > 0:
            return response.data[0]["id"]
        else:
            return None  # Not found
    except Exception as e:
        print(f"Error fetching time slot: {e}")
        return None
