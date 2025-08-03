import json

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
TIME_SLOTS = [
    "10:30–11:30", "11:30–12:30", "12:30–13:30",
    "13:30–14:00 (Recess)",  # Fixed recess
    "14:00–15:00", "15:00–16:00", "16:00–17:00"
]

def load_data(ltp_file_path, mapping_file_path):
    with open(ltp_file_path, 'r') as f:
        ltp_data = json.load(f)
    with open(mapping_file_path, 'r') as f:
        subject_mapping = json.load(f)
    return ltp_data['semesters'], subject_mapping

def initialize_timetable():
    timetable = {}
    for day in DAYS:
        timetable[day] = [None] * len(TIME_SLOTS)
    return timetable

def print_timetable(semester_name, timetable):
    print(f"\n📘 Timetable for Semester: {semester_name}\n")
    print("Day        Slots")
    print("-" * 100)
    for day in DAYS:
        slots = timetable[day]
        formatted_slots = []
        for i, slot in enumerate(slots):
            if TIME_SLOTS[i] == "13:30–14:00 (Recess)":
                formatted_slots.append("Recess 🥪")
            elif slot:
                formatted_slots.append(slot)
            else:
                formatted_slots.append("Free")
        print(f"{day:<10} {formatted_slots}")
