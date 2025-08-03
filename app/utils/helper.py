from app.supabase_client import supabase

def get_or_create(table, field_name, value):
    result = supabase.from_(table).select("*").eq(field_name, value).execute().data
    if result:
        return result[0]["id"]
    else:
        insert = supabase.from_(table).insert({field_name: value}).execute().data
        return insert[0]["id"]

# Add this function alongside get_or_create or in a helpers file

def get_id_by_value(table_name, column_name, value, required=True):
    """
    Gets the ID of an existing record by value from a reference table.
    Returns the ID or None. If required=True, raises an error if not found.
    """
    if value is None:
        # Handle case where None is explicitly searched for (e.g., NULL batch_id)
        # This implementation assumes we are looking for non-null values primarily.
        # Adjust if you need to specifically find rows where a column IS NULL based on input.
        if required:
            raise ValueError(f"Required value for {table_name}.{column_name} cannot be None.")
        return None

    try:
        res = supabase.table(table_name).select('id').eq(column_name, value).limit(1).execute()

        if hasattr(res, 'error') and res.error:
            print(f"Supabase Error finding ID for '{value}' in {table_name}.{column_name}: {res.error}")
            raise Exception(f"Database error finding ID for '{value}' in {table_name}: {res.error.message}")

        if res.data:
            found_id = res.data[0]['id']
            # print(f"Found ID for {table_name}.{column_name}='{value}' -> ID: {found_id}")
            return found_id
        else:
            # Value not found
            if required:
                print(f"Error: Required value '{value}' not found in table '{table_name}', column '{column_name}'.")
                raise ValueError(f"Value '{value}' not found in {table_name}. Cannot proceed.")
            else:
                # print(f"Value '{value}' not found in {table_name}.{column_name}, returning None.")
                return None

    except Exception as e:
        print(f"!!! Exception in get_id_by_value({table_name}, {column_name}, '{value}'): {e}")
        raise e # Re-raise to be caught by the route handler