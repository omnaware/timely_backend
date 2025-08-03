import json

def parse_json_response(json_string):
    try:
        # Load JSON string into a Python dictionary
        data = json.loads(json_string)
        
        # Extract semester information
        semester = data.get("semester", "Unknown Semester")
        subjects = data.get("subjects", [])
        
        # Parse subjects list
        parsed_subjects = []
        for subject in subjects:
            parsed_subjects.append({
                "name": subject.get("name", "Unknown Subject"),
                "lectures": subject.get("lectures", 0),
                "tutorials": subject.get("tutorials", 0),
                "practicals": subject.get("practicals", 0),
                "category": subject.get("category", "Unknown Category"),
                "type": subject.get("type", "Unknown Type")
            })
        
        # Return structured data
        return {
            "semester": semester,
            "subjects": parsed_subjects
        }
    except json.JSONDecodeError as e:
        print(f"Error decoding JSON: {e}")
        return None

# Example usage
json_string = '''{
  "semester": "Sixth",
  "subjects": [
    { "name": "Compiler Design", "lectures": 4, "tutorials": 0, "practicals": 0, "category": "PCC-CS", "type": "Theory" },
    { "name": "Compiler Design -Lab", "lectures": 0, "tutorials": 0, "practicals": 2, "category": "PCC-CS", "type": "Lab" }
  ]
}'''

parsed_data = parse_json_response(json_string)
print(json.dumps(parsed_data, indent=2))
