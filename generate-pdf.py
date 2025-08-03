from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet

import json

# Replace this with your actual JSON (or load from a file if needed)
with open("timetable_data.json") as f:
    timetable_json = json.load(f)

data = timetable_json["Sixth"]

# Define ordered days and time slots
days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
time_slots = sorted({slot for day in days for slot in data[day].keys()})

# Build the table header
table_data = [["Day/Time"] + time_slots]
styles = getSampleStyleSheet()
styleN = styles["BodyText"]

# Fill in rows for each day
for day in days:
    row = [day]
    for slot in time_slots:
        entry = data[day].get(slot)
        if not entry:
            row.append("")
        elif isinstance(entry, dict) and 'batch' in entry:
            text = f"{entry['subject']}\n{entry['professor']} ({entry['lecture_type']})"
            row.append(Paragraph(text, styleN))
        else:
            parts = []
            for batch in ['Batch1', 'Batch2']:
                val = entry.get(batch)
                if val:
                    parts.append(f"{batch}: {val['subject']}<br/>{val['professor']} ({val['lecture_type']})")
            row.append(Paragraph("<br/><br/>".join(parts), styleN))
    table_data.append(row)

# PDF Setup
doc = SimpleDocTemplate("Clean_Timetable.pdf", pagesize=A4, rightMargin=20, leftMargin=20, topMargin=20, bottomMargin=20)

# Create and style table
table = Table(table_data, repeatRows=1, colWidths=[60] + [70] * len(time_slots))
table.setStyle(TableStyle([
    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#d0e3fa")),
    ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
    ('GRID', (0, 0), (-1, -1), 0.25, colors.black),
    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ('FONTSIZE', (0, 0), (-1, -1), 8),
    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
]))

# Build the document
doc.build([Paragraph("Semester Timetable", styles["Title"]), Spacer(1, 12), table])
print("✅ Generated 'Clean_Timetable.pdf'")
