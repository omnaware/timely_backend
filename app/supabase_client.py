from supabase import create_client
from app.config import Config



supabase_url = Config.SUPABASE_URL
supabase_key = Config.SUPABASE_KEY


if not supabase_url or not supabase_key:
    raise ValueError("Supabase credentials not found. Make sure .env is set.")

supabase = create_client(supabase_url, supabase_key)
