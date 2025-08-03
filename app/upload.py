from flask import Flask,Blueprint,request,jsonify
import os
from app.config import Config
from google import genai

import re 
from app.ai_timetable import extract


upload_bp = Blueprint("upload",__name__)
app = Flask(__name__)


@upload_bp.route('/upload',methods=['POST'])
def upload_LTP():
    UPLOAD_FOLDER = os.path.join(os.getcwd(), "uploads")  # Ensure absolute path
    app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)

    if "file" not in request.files:
        return jsonify({"error": "No file in request"}),400
    
    file  = request.files["file"]

    if file.filename == "":
        return jsonify({"error": "No selected files"}),400
    
    if file and allowed_files(file.filename):
        file_path = os.path.join(UPLOAD_FOLDER,file.filename)
        file.save(file_path)
        return jsonify({ "message": "File uploaded successfully","file_path":  file_path}),200
    else:
        return jsonify({"error": "Invalid file type"}),4000

@upload_bp.route("/process", methods=["POST"])
def upload_and_process_file():
    UPLOAD_FOLDER = os.path.join(os.getcwd(), "uploads")
    if "file" not in request.files:
        return jsonify({"error": "No file part in the request"}), 400
    
    file = request.files["file"]
    
    if file.filename == "":
        return jsonify({"error": "No selected file"}), 400
    
    if file and allowed_files(file.filename):
        file_path = os.path.join(UPLOAD_FOLDER,file.filename)
        file.save(file_path)
        resposne  = extract.generate(file_path=file_path)
        return jsonify({"response":resposne})
        
def allowed_files(filename):
    ALLOWED_EXTENSION = ["png","jpg","pdf","jpeg"]
    return '.' in filename and filename.rsplit('.',1)[1].lower() in ALLOWED_EXTENSION
