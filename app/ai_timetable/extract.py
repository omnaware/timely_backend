import os
import json
import mimetypes
from google import genai
from app.config import Config
from google.genai import types




# ltp extraction key account is eventify official
# and the timetable generation is used the comp.dmce12

# Instantiate the client and model
client = genai.Client(api_key=Config.GOOGLE_API_KEY)
model = "gemini-2.0-flash"

# System instruction as prompt
system_instruction = """ 
You are an advanced AI model capable of parsing curriculum PDFs and images and extracting structured data. Your goal is to extract subject details and categorize them into a JSON format based on their Lecture-Tutorial-Practical (L-T-P) requirements. Ensure accuracy, correct formatting, and completeness. Ignore any irrelevant details such as prefaces, introductory text, and footnotes unless they contain subject-related data.

Extract the subject-wise Lecture-Tutorial-Practical (L-T-P) data from the given curriculum PDF and present it in a structured JSON format.

📌 Follow these instructions carefully:
1️⃣ Identify and extract the semester name from the document.
2️⃣ Extract and list all subjects along with their L-T-P structure.
3️⃣ Categorize each subject by its type:
- "Theory" → For subjects that have only lectures (L) and/or tutorials (T).
- "Lab" → For subjects that include practical (P) hours.
4️⃣ Structure the extracted data in the following JSON format:
{
  "semester": "[Extracted Semester]",
  "subjects": [
    {
      "name": "[Subject Name]",
      "lectures": X,
      "tutorials": X,
      "practicals": X,
      "category": "[Subject Category]",
      "type": "[Theory/Lab]"
    }
  ]
}
5️⃣ Ensure the JSON output is clean, structured, and complete.
6️⃣ Ignore audit courses unless explicitly required in the prompt.
7️⃣ Validate that each extracted subject follows the correct L-T-P format before finalizing the output.
✅ Expected Output Example (JSON)
{
  "sem_4": {
    "semester": "Fourth",
    "subjects": [
      {
        "name": "Discrete Mathematics and Graph Theory",
        "lectures": 3,
        "tutorials": 0,
        "practicals": 0,
        "category": "PCC-CS",
        "type": "Theory"
      },
      {
        "name": "Data Structure and Program Design",
        "lectures": 3,
        "tutorials": 1,
        "practicals": 0,
        "category": "PCC-CS",
        "type": "Theory"
      },
      {
        "name": "Database Managements Systems",
        "lectures": 3,
        "tutorials": 1,
        "practicals": 0,
        "category": "PCC-CS",
        "type": "Theory"
      },
      {
        "name": "Computer Networks",
        "lectures": 3,
        "tutorials": 0,
        "practicals": 0,
        "category": "PCC-CS",
        "type": "Theory"
      },
      {
        "name": "Theory of Computation",
        "lectures": 3,
        "tutorials": 1,
        "practicals": 0,
        "category": "PCC-CS",
        "type": "Theory"
      },
      {
        "name": "System Programming",
        "lectures": 3,
        "tutorials": 0,
        "practicals": 0,
        "category": "PCC-CS",
        "type": "Theory"
      },
      {
        "name": "Data Structure and Program Design-Lab",
        "lectures": 0,
        "tutorials": 0,
        "practicals": 2,
        "category": "PCC-CS",
        "type": "Lab"
      },
      {
        "name": "Database Managements Systems-Lab",
        "lectures": 0,
        "tutorials": 0,
        "practicals": 2,
        "category": "PCC-CS",
        "type": "Lab"
      },
      {
        "name": "Computer Workshop-II (Python)",
        "lectures": 0,
        "tutorials": 0,
        "practicals": 2,
        "category": "PCC-CS",
        "type": "Lab"
      }
    ]
  },
  "sem_6": {
    "semester": "Sixth",
    "subjects": [
      {
        "name": "Compiler Design",
        "lectures": 4,
        "tutorials": 0,
        "practicals": 0,
        "category": "PCC-CS",
        "type": "Theory"
      },
      {
        "name": "Compiler Design -Lab",
        "lectures": 0,
        "tutorials": 0,
        "practicals": 2,
        "category": "PCC-CS",
        "type": "Lab"
      },
      {
        "name": "Elective-II",
        "lectures": 3,
        "tutorials": 0,
        "practicals": 0,
        "category": "PEC-CS",
        "type": "Theory"
      },
      {
        "name": "Elective-III",
        "lectures": 3,
        "tutorials": 0,
        "practicals": 0,
        "category": "PEC-CS",
        "type": "Theory"
      },
      {
        "name": "Open Elective-I",
        "lectures": 3,
        "tutorials": 0,
        "practicals": 0,
        "category": "OEC",
        "type": "Theory"
      },
      {
        "name": "Professional Skills Lab II",
        "lectures": 0,
        "tutorials": 0,
        "practicals": 2,
        "category": "PCC-CS",
        "type": "Lab"
      },
      {
        "name": "Hardware Lab",
        "lectures": 0,
        "tutorials": 0,
        "practicals": 2,
        "category": "ESC",
        "type": "Lab"
      },
      {
        "name": "Mini Project",
        "lectures": 0,
        "tutorials": 0,
        "practicals": 6,
        "category": "PROJ-CS",
        "type": "Lab"
      },
      {
        "name": "Economics of IT Industry",
        "lectures": 2,
        "tutorials": 0,
        "practicals": 0,
        "category": "HSMC",
        "type": "Theory"
      }
    ]
  },
  "sem_8": {
    "semester": "Eighth",
    "subjects": [
      {
        "name": "Industry Project/Project",
        "lectures": 0,
        "tutorials": 0,
        "practicals": 16,
        "category": "Professional Core Course",
        "type": "Lab"
      },
      {
        "name": "Program Elective*-VI/MOOC",
        "lectures": 3,
        "tutorials": 0,
        "practicals": 0,
        "category": "Professional Core Course",
        "type": "Theory"
      },
      {
        "name": "Program Elective*-VII MOOC",
        "lectures": 3,
        "tutorials": 0,
        "practicals": 0,
        "category": "Professional Core Course",
        "type": "Theory"
      }
    ]
  }
}
this will be diffrent depends but see the structure the nameing and all and use it

""" 


def extract_ltp_json(file_paths: list[str]) -> dict:
    uploaded_files = []

    for path in file_paths:
        try:
            uploaded_file = client.files.upload(file=path)
            print(f"Uploaded: {uploaded_file}")
            uploaded_files.append(uploaded_file)
        except Exception as e:
            print(f"Error uploading {path}: {e}")
            raise

    try:
        response = client.models.generate_content(
            model=model,
            contents=[
                '''Extract subject-wise L-T-P data in structured JSON as per format: neatly and use the subject names neatly not any other things provide as per the system instructions ensure that the subject name only contains subject name and also ensure all the subjects are included 
                 pls extract each and every subject name neatly if should not contain anything wrong use expert pdf extraction''',
                system_instruction,
                *uploaded_files  # pass all uploaded files
            ],
            config=types.GenerateContentConfig(
                response_mime_type='application/json',
                response_schema = {
    "type": "array",
    "items": {
        "type": "object",
        "required": ["semester", "subjects"],
        "properties": {
            "semester": {"type": "string"},
            "subjects": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": [
                        "name",
                        "lectures",
                        "tutorials",
                        "practicals",
                        "category",
                        "type"
                    ],
                    "properties": {
                        "name": {"type": "string"},
                        "lectures": {"type": "integer"},
                        "tutorials": {"type": "integer"},
                        "practicals": {"type": "integer"},
                        "category": {"type": "string"},
                        "type": {"type": "string"}  # Theory or Lab
                    }
                }
            }
        }
    }
}

    )
    )
        return json.loads(response.text)

    except json.JSONDecodeError as e:
        print(f"JSON decode error: {e}\nRaw response: {response.text}")
        raise
    except Exception as e:
        print(f"Gemini model call failed: {e}")
        raise
