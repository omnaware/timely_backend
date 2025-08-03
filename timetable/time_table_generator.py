# timetable_generator.py

from typing import List, Dict
import json

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
SLOTS = [
    "10:30–11:30",
    "11:30–12:30",
    "12:30–13:30",
    "13:30–14:00 (Recess)",
    "14:00–15:00",
    "15:00–16:00",
    "16:00–17:00"
]

# Initialize empty timetable
def create_empty_timetable():
    return {day: [None for _ in SLOTS] for day in DAYS}

# Load data from JSON files
def load_data(ltp_path: str, mapping_path: str):
    with open(ltp_path, 'r') as f:
        ltp_data = json.load(f)
    with open(mapping_path, 'r') as f:
        prof_mapping = json.load(f)
    return ltp_data, prof_mapping

# Assign lectures for a semester
# Skips slot 3 (Recess) and avoids repeating same subject in a day
def assign_lectures(timetable: Dict[str, List[str]], subjects: List[Dict], profs: Dict[str, List[str]]):
    slot_indexes = [i for i in range(len(SLOTS)) if i != 3]  # skip lunch slot
    subject_queue = []
    for subj in subjects:
        total = subj["lectures"] + subj["tutorials"]
        for _ in range(total):
            subject_queue.append(subj["name"])

    idx = 0
    for day in DAYS:
        used_today = set()
        for slot in slot_indexes:
            if idx >= len(subject_queue):
                return  # all lectures done
            subject = subject_queue[idx]
            if subject in used_today:
                continue  # skip duplicate on same day
            prof = profs.get(subject, ["Unknown"])[0]
            timetable[day][slot] = f"{subject}-L ({prof})"
            used_today.add(subject)
            idx += 1
            if idx >= len(subject_queue):
                return

# Example runner
if __name__ == "__main__":
    ltp_data, prof_mapping = load_data("ltp_data.json", "subject_prof_mapping.json")
    timetable = create_empty_timetable()
    semester_name = "Fourth"
    semester_subjects = next(s["subjects"] for s in ltp_data["semesters"] if s["semester"] == semester_name)
    assign_lectures(timetable, semester_subjects, prof_mapping[semester_name])

    # Display output neatly
    print(f"\nTimetable for Semester: {semester_name}\n")
    print("{:<10} {:<70}".format("Day", "Slots"))
    print("-" * 85)
    for day in DAYS:
        print("{:<10} {:<70}".format(day, str(timetable[day])))
