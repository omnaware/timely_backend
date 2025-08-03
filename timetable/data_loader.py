import json

def load_ltp_data(path="ltp_data.json"):
    with open(path, "r") as f:
        return json.load(f)

def load_prof_mapping(path="subject_prof_mapping.json"):
    with open(path, "r") as f:
        return json.load(f)


ltp = load_ltp_data()
prof_map = load_prof_mapping()

print("LTP Loaded:", ltp)
print("Prof Mapping Loaded:", prof_map)