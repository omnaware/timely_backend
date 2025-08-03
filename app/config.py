import os
from dotenv import load_dotenv
from supabase import create_client
load_dotenv()

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "your_secret_key")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///db.sqlite3")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SUPABASE_URL = os.getenv("SUPABASE_URL")
    SUPABASE_KEY = os.getenv("SUPABASE_KEY")
    GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
    supabase = create_client(SUPABASE_URL,SUPABASE_KEY)
    GENERATED_DATA_FOLDER = os.environ.get('GENERATED_DATA_FOLDER') or os.path.join(os.path.abspath(os.path.dirname(__file__)), 'instance', 'generated')
    SUPABASE_URL = os.environ.get("SUPABASE_URL")
    SUPABASE_KEY = os.environ.get("SUPABASE_KEY") # Use Service Key for backend operations typically
    SUPABASE_BUCKET_TIMETABLES = os.environ.get("SUPABASE_BUCKET_TIMETABLES") or "timetables" # Name 
    MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY")