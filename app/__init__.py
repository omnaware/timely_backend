from flask import Flask
from flask_jwt_extended import JWTManager
from flask_cors import CORS
from app.config import Config
import firebase_admin
from app.schedular import init_scheduler,shutdown_scheduler
from app.supabase_client import supabase
from firebase_admin import credentials,messaging
import os
import atexit


  # Register Blueprints
from app.auth import auth_bp
from app.routes import main_bp
from app.test import test_bp
from app.upload import upload_bp
from app.timetable import timetable_bp
from app.push_notification import fcm_bp

# added jwt auth for security

jwt = JWTManager()

def create_app():
    
    os.makedirs("uploads", exist_ok=True)
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    STATIC_FOLDER = os.path.join(BASE_DIR, 'static')
    TEMPLATE_FOLDER = os.path.join(BASE_DIR, 'templates')
    app = Flask(__name__,
            static_folder=STATIC_FOLDER,
            template_folder=TEMPLATE_FOLDER)
    os.makedirs("ltp_data", exist_ok=True)
    app.config['UPLOAD_FOLDER'] = 'uploads'
    app.config['LTP_DATA_FOLDER'] = os.path.join(BASE_DIR, 'ltp_data')
    app.config.from_object(Config)
    
    # this has to be updated
    cred = credentials.Certificate("C:/Users/patil/OneDrive/Desktop/timely/backend/timely-8fda3-firebase-adminsdk-fbsvc-9559680574.json")
    firebase_admin.initialize_app(cred)

    jwt.init_app(app)
    CORS(app)  # Allow cross-origin requests
    # Start scheduler
    
    init_scheduler(supabase_client_instance=supabase)

  

    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(main_bp, url_prefix="/api")
    app.register_blueprint(test_bp,url_prefix="/test")
    app.register_blueprint(upload_bp,url_prefix="/upload")
    app.register_blueprint(timetable_bp,url_prefix="/timetable")
    app.register_blueprint(fcm_bp,url_prefix="/notification")

    atexit.register(shutdown_scheduler)
    return app
