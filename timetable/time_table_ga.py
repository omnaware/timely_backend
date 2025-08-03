# timetable_ga.py
import random
from utils import initialize_timetable, DAYS, TIME_SLOTS

RECESS_SLOT_INDEX = 3  # 13:30–14:00 slot

class TimetableGA:
    def __init__(self, semester_name, subjects, professor_mapping):
        self.semester_name = semester_name
        self.subjects = subjects
        self.professor_mapping = professor_mapping
        self.population_size = 10
        self.generations = 100
        self.mutation_rate = 0.1
        self.timetables = []

    def create_individual(self):
        timetable = initialize_timetable()
        available_slots = [(day, slot) for day in DAYS for slot in range(len(TIME_SLOTS)) if slot != RECESS_SLOT_INDEX]
        random.shuffle(available_slots)

        used = set()

        for subject in self.subjects:
            count = subject['lectures'] + subject['tutorials'] + subject['practicals']
            if count == 0:
                continue

            label = self._get_subject_label(subject)
            assigned = 0
            trials = 0

            while assigned < count and trials < len(available_slots):
                day, slot = available_slots[trials]
                if (day, slot) in used:
                    trials += 1
                    continue
                if timetable[day][slot] is None:
                    timetable[day][slot] = label
                    used.add((day, slot))
                    assigned += 1
                trials += 1
        return timetable

    def _get_subject_label(self, subject):
        subject_name = subject['name']
        type_short = subject['type'][0]  # 'L' or 'T' or 'P'
        profs = self.professor_mapping.get(subject_name, [])
        prof_label = f" (prof. {profs[0]})" if profs else ""
        return f"{subject_name}-{type_short}{prof_label}"

    def fitness(self, timetable):
        score = 0
        prof_slot_map = {}

        for day in DAYS:
            daily_subjects = set()
            for i, entry in enumerate(timetable[day]):
                if i == RECESS_SLOT_INDEX or entry is None:
                    continue
                if entry in daily_subjects:
                    score -= 5  # Repeated lecture in same day
                daily_subjects.add(entry)

                if "(prof. " in entry:
                    prof = entry.split("(prof. ")[1].split(")")[0]
                    if (day, i) in prof_slot_map.get(prof, set()):
                        score -= 10  # Professor conflict
                    prof_slot_map.setdefault(prof, set()).add((day, i))

        return score

    def crossover(self, parent1, parent2):
        child = initialize_timetable()
        for day in DAYS:
            for slot in range(len(TIME_SLOTS)):
                if slot == RECESS_SLOT_INDEX:
                    child[day][slot] = None
                else:
                    child[day][slot] = random.choice([parent1[day][slot], parent2[day][slot]])
        return child

    def mutate(self, timetable):
        for _ in range(random.randint(1, 5)):
            d1, s1 = random.choice(DAYS), random.randint(0, len(TIME_SLOTS) - 1)
            d2, s2 = random.choice(DAYS), random.randint(0, len(TIME_SLOTS) - 1)
            if s1 != RECESS_SLOT_INDEX and s2 != RECESS_SLOT_INDEX:
                timetable[d1][s1], timetable[d2][s2] = timetable[d2][s2], timetable[d1][s1]
        return timetable

    def evolve(self):
        self.timetables = [self.create_individual() for _ in range(self.population_size)]

        for _ in range(self.generations):
            scored = sorted([(self.fitness(t), t) for t in self.timetables], reverse=True)
            self.timetables = [t for _, t in scored[:self.population_size//2]]

            while len(self.timetables) < self.population_size:
                parent1, parent2 = random.sample(self.timetables, 2)
                child = self.crossover(parent1, parent2)
                if random.random() < self.mutation_rate:
                    child = self.mutate(child)
                self.timetables.append(child)

        best = max(self.timetables, key=self.fitness)
        return best
