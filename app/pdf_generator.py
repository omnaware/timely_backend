# app/pdf_generator.py
import os
import json
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_CENTER,TA_LEFT
from flask import current_app # Import current_app to access logger
import tempfile
from werkzeug.utils import secure_filename #
from datetime import datetime

def create_single_semester_pdf(semester_name: str, semester_data: dict, output_pdf_path: str):
    """Generates a PDF timetable for a single semester using ReportLab."""
    log = current_app.logger # Use Flask's logger

    try:
        log.info(f"Generating PDF for semester: {semester_name} -> {output_pdf_path}")

        # --- Prepare Data for ReportLab Table ---
        days_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        present_days = [day for day in days_order if day in semester_data]
        if not present_days:
             raise ValueError(f"No valid days found for semester {semester_name}")

        all_slots = set()
        for day in present_days:
            if isinstance(semester_data.get(day), dict):
                all_slots.update(semester_data[day].keys())
            else:
                log.warning(f"Data for day '{day}' in semester '{semester_name}' is not a dictionary. Skipping day.")

        # Add custom sorting logic for time slots if needed (e.g., '9:00' before '10:00')
        time_slots = sorted(list(all_slots))
        if not time_slots:
             raise ValueError(f"No valid time slots found for semester {semester_name}")

        table_data = [["Day/Time"] + time_slots]
        styles = getSampleStyleSheet()
        styleN = styles["BodyText"]
        styleN.fontSize = 7
        styleN.leading = 8
        styleN.alignment = TA_CENTER # Center text within cells

        for day in present_days:
            row = [Paragraph(day, styleN)]
            day_data = semester_data.get(day, {})

            for slot in time_slots:
                entry = day_data.get(slot)
                cell_content = ""

                if entry and isinstance(entry, dict):
                    if 'batch' in entry and entry['batch'] == 'All':
                        subject_val = entry.get('subject')
                        prof_val = entry.get('professor')
                        lec_type_val = entry.get('lecture_type')

                        subject = str(subject_val)[:30] if subject_val is not None else ''
                        prof = str(prof_val)[:25] if prof_val is not None else ''
                        lec_type = str(lec_type_val) if lec_type_val is not None else ''
                        # Add room if available
                        room_val = entry.get('room')
                        room = f"<br/>Room: {str(room_val)}" if room_val is not None else ''

                        cell_content = f"{subject}<br/>{prof}<br/><i>({lec_type})</i>{room}"
                    else: # Practical with batches
                        parts = []
                        # Sort batches for consistent order (Batch1 before Batch2)
                        # Filter for keys that actually represent batches if necessary
                        batch_keys = [k for k in entry.keys() if isinstance(entry.get(k), dict)] # Ensure batch values are dicts
                        for batch_key in sorted(batch_keys): # Iterate over actual batch data
                             batch_entry = entry.get(batch_key) # This should now always be a dict due to the filter above
                             # No need for `if isinstance(batch_entry, dict):` again if filtered correctly

                             subject_val_batch = batch_entry.get('subject')
                             prof_val_batch = batch_entry.get('professor')
                             lec_type_val_batch = batch_entry.get('lecture_type')

                             subject_b = str(subject_val_batch)[:30] if subject_val_batch is not None else ''
                             prof_b = str(prof_val_batch)[:25] if prof_val_batch is not None else ''
                             lec_type_b = str(lec_type_val_batch) if lec_type_val_batch is not None else ''
                             # Add room if available for batch
                             room_val_batch = batch_entry.get('room')
                             room_b = f"<br/>Room: {str(room_val_batch)}" if room_val_batch is not None else ''

                             parts.append(f"<b>{batch_key}:</b> {subject_b}<br/>{prof_b}<br/><i>({lec_type_b})</i>{room_b}")
                        cell_content = "<br/><br/>".join(parts) # Add more spacing between batches if needed

                row.append(Paragraph(cell_content, styleN) if cell_content else Paragraph("---", styleN)) # Add placeholder for empty slots

            table_data.append(row)

        # --- PDF Document Setup ---
        doc = SimpleDocTemplate(output_pdf_path, pagesize=landscape(A4),
                                rightMargin=0.4*inch, leftMargin=0.4*inch,
                                topMargin=0.5*inch, bottomMargin=0.4*inch)

        num_time_slots = len(time_slots)
        available_width = landscape(A4)[0] - doc.leftMargin - doc.rightMargin
        day_col_width = 0.8 * inch # Adjusted width
        slot_col_width = (available_width - day_col_width) / num_time_slots if num_time_slots > 0 else available_width
        col_widths = [day_col_width] + [slot_col_width] * num_time_slots

        table = Table(table_data, repeatRows=1, colWidths=col_widths, hAlign='CENTER')

        table_style = TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#DEEBF7")), # Lighter blue header
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 8),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 7),
            ('TOPPADDING', (0, 1), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 1), (-1, -1), 4),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.darkgrey), # Darker grid
        ])
        table.setStyle(table_style)

        # --- Build the PDF Story ---
        story = []
        title_style = styles["h2"]
        title_style.alignment = TA_CENTER
        story.append(Paragraph(f"Timetable - {semester_name}", title_style))
        story.append(Spacer(1, 0.15*inch))
        story.append(table)

        doc.build(story)
        log.info(f"Successfully created PDF: {output_pdf_path}")

    except Exception as e:
        log.error(f"Error generating PDF for semester {semester_name}: {e}", exc_info=True)
        raise Exception(f"PDF generation failed for {semester_name}") from e
    

def _prepare_semester_table_data(semester_name: str, semester_day_data: dict, styles, log):
    """
    Prepares ReportLab table data (header and rows) and column widths for a single semester's data.
    Returns (table_data: list[list], col_widths: list[float], time_slots: list[str]).
    """
    days_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    present_days = [day for day in days_order if day in semester_day_data]
    # Note: Handle case where present_days might be empty - the caller should check this or the loop won't run.

    all_slots = set()
    for day in present_days:
        day_data = semester_day_data.get(day)
        if isinstance(day_data, dict):
            all_slots.update(day_data.keys())
        else:
            # Log already happens in the main function, but good to be aware
            pass # log.warning(f"Data for day '{day}' in semester '{semester_name}' is not a dictionary. Skipping day for table data preparation.")


    # Add custom sorting logic for time slots if needed (e.g., '9:00' before '10:00')
    # A more robust sort converts times to sortable objects:
    try:
        # Use the imported datetime object
        time_slots = sorted(list(all_slots), key=lambda t: datetime.strptime(t.split(' - ')[0], '%H:%M').time())
    except (ValueError, IndexError) as e:
        log.warning(f"Time slot sorting failed for semester {semester_name} ({e}), falling back to string sort.")
        time_slots = sorted(list(all_slots))


    table_data = [["Day/Time"] + time_slots]

    styleN = styles["BodyText"]
    styleN.fontSize = 7
    styleN.leading = 8
    styleN.alignment = TA_CENTER

    for day in present_days:
        # Use a standard style for day names, perhaps 'BodyText' or 'Normal'
        row = [Paragraph(day, styles["BodyText"])]
        day_data = semester_day_data.get(day, {})

        for slot in time_slots:
            entry = day_data.get(slot)
            cell_content = ""

            if entry and isinstance(entry, dict):
                 lec_type_val = entry.get('lecture_type')
                 # Assume structure: { "All": {...} } for Theory, or { "Batch1": {...}, "Batch2": {...} } for Practical
                 # Check if the structure holds before accessing nested keys
                 if lec_type_val and lec_type_val.lower() == 'theory' and 'All' in entry and isinstance(entry['All'], dict):
                     theory_entry = entry['All']
                     subject_val = theory_entry.get('subject')
                     prof_val = theory_entry.get('professor')
                     room_val = theory_entry.get('room')

                     subject = str(subject_val)[:30] if subject_val is not None else ''
                     prof = str(prof_val)[:25] if prof_val is not None else ''
                     room = f"<br/>Room: {str(room_val)}" if room_val is not None else ''

                     cell_content = f"{subject}<br/>{prof}<br/><i>(Theory)</i>{room}"

                 elif lec_type_val and lec_type_val.lower() == 'practical':
                     parts = []
                     # Collect batch keys that are actually dicts containing batch data
                     batch_keys = [k for k in entry.keys() if isinstance(entry.get(k), dict)]

                     for batch_key in sorted(batch_keys): # Sort batches for consistent order (Batch1 before Batch2)
                          batch_entry = entry.get(batch_key)
                          subject_val_batch = batch_entry.get('subject')
                          prof_val_batch = batch_entry.get('professor')
                          room_val_batch = batch_entry.get('room')

                          subject_b = str(subject_val_batch)[:30] if subject_val_batch is not None else ''
                          prof_b = str(prof_val_batch)[:25] if prof_b is not None else '' # Ensure prof is not None before slicing
                          room_b = f"<br/>Room: {str(room_val_batch)}" if room_val_batch is not None else ''

                          # Format batch info
                          parts.append(f"<b>{batch_key}:</b> {subject_b}<br/>{prof_b}{room_b}")

                     cell_content = "<br/><br/>".join(parts) # Add spacing between batches

                 # Add a check for Recess (assuming Recess is sent with lecture_type "Recess")
                 elif lec_type_val and lec_type_val.lower() == 'recess':
                     cell_content = "<b>RECESS</b>" # Simple Recess indicator

                 else:
                     log.warning(f"Unhandled or malformed entry for {semester_name}/{day}/{slot}. Data: {entry}")
                     cell_content = "---" # Indicate unknown data structure


            row.append(Paragraph(cell_content, styleN) if cell_content else Paragraph("---", styleN)) # Add placeholder for empty slots

        table_data.append(row)

    # Calculate column widths
    num_time_slots = len(time_slots)
    # Use a fixed page size like landscape A4 for consistency
    available_width = landscape(A4)[0] - (0.4*inch * 2) # Total width minus margins (left and right margin)
    day_col_width = 0.8 * inch # Fixed width for the Day column
    # Distribute remaining width among time slot columns
    slot_col_width = (available_width - day_col_width) / num_time_slots if num_time_slots > 0 else available_width
    col_widths = [day_col_width] + [slot_col_width] * num_time_slots


    return table_data, col_widths, time_slots # Return necessary info for table creation


# --- New function to create combined PDF ---
def create_combined_semester_pdf(semesters_data: dict, output_pdf_path: str):
    """
    Generates a single PDF timetable for multiple semesters using ReportLab.

    Args:
        semesters_data: A dictionary where keys are semester names (e.g., "Sem 1")
                        and values are the dictionary representing the timetable data
                        for that semester (Day -> Time Slot -> Entry).
        output_pdf_path: The full path where the generated PDF should be saved.

    Raises:
        ValueError: If no valid semester data is provided.
        Exception: If PDF generation fails for any other reason.
    """
    log = current_app.logger
    styles = getSampleStyleSheet()

    # --- PDF Document Setup (Use landscape A4 for combined view) ---
    doc = SimpleDocTemplate(output_pdf_path, pagesize=landscape(A4),
                            rightMargin=0.4*inch, leftMargin=0.4*inch,
                            topMargin=0.5*inch, bottomMargin=0.4*inch)

    story = []
    title_style = styles["h1"] # Use h1 for the main title
    title_style.alignment = TA_CENTER
    semester_title_style = styles["h3"] # Use h3 for individual semester titles
    semester_title_style.alignment = TA_LEFT # Align semester titles left

    log.info(f"Starting combined PDF generation to: {output_pdf_path}")

    # Sort semesters by name if you want a consistent order (e.g., Sem 1, Sem 2, Sem 3)
    # This simple sort works for "Sem X" format
    sorted_semester_names = sorted(semesters_data.keys())

    if not sorted_semester_names:
        raise ValueError("No valid semester data provided for combined PDF generation.")

    first_semester = True
    for semester_name in sorted_semester_names:
        semester_day_data = semesters_data.get(semester_name)

        if not isinstance(semester_day_data, dict) or not semester_day_data: # Also check if data is empty
             log.warning(f"Data for semester '{semester_name}' is missing or not a dictionary. Skipping this semester.")
             # Optionally add a message to the PDF saying this semester was skipped/had no data
             story.append(Paragraph(f"<i>No data received for {semester_name}</i>", styles["Italic"]))
             story.append(Spacer(1, 0.1*inch))
             continue # Skip to the next semester


        # Add space before the current semester table, except for the first one
        if not first_semester:
            story.append(Spacer(1, 0.3*inch)) # Add space between tables
        first_semester = False


        # --- Add Semester Title ---
        story.append(Paragraph(f"Timetable - {semester_name}", semester_title_style))
        story.append(Spacer(1, 0.1*inch)) # Small space between title and table

        # --- Prepare Table Data for This Semester ---
        try:
            table_data, col_widths, time_slots = _prepare_semester_table_data(semester_name, semester_day_data, styles, log)
        except Exception as e:
             log.error(f"Error preparing table data for semester {semester_name}: {e}", exc_info=True)
             # Add an error message to the PDF for this specific semester
             story.append(Paragraph(f"<i>Error loading data for {semester_name}: {e}</i>", styles["Italic"])) # <--- USE "Italic" style
             story.append(Spacer(1, 0.1*inch))
             continue # Skip adding the table for this semester but continue with others

        if not table_data or len(table_data) <= 1 or not time_slots: # Check if any actual data rows were generated (header row exists)
             log.warning(f"No sufficient data generated for table for semester {semester_name}. Skipping table.")
             # Add a message to the PDF
             story.append(Paragraph(f"<i>No timetable data available for {semester_name}</i>", styles["Italic"])) # <--- USE "Italic" style
             story.append(Spacer(1, 0.1*inch))
             continue # Skip adding the table for this semester


        # --- Create and Style the Table for This Semester ---
        # Ensure table_data has data rows before creating the table
        if len(table_data) > 1:
            table = Table(table_data, repeatRows=1, colWidths=col_widths, hAlign='LEFT') # Align table left

            table_style = TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#DEEBF7")), # Lighter blue header
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'), # Align cell content center
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 8),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 7),
                ('TOPPADDING', (0, 1), (-1, -1), 4),
                ('BOTTOMPADDING', (0, 1), (-1, -1), 4),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.darkgrey), # Darker grid
            ])
            table.setStyle(table_style)

            # Add the table to the story
            story.append(table)
        else:
            # This case should be covered by the check above, but as a safeguard
             log.warning(f"Table data somehow insufficient after preparation for {semester_name}. Skipping table.")
             story.append(Paragraph(f"<i>Could not create table for {semester_name}</i>", styles["Italic"])) # <--- USE "Italic" style
             story.append(Spacer(1, 0.1*inch))


    if not story:
        # If no semesters had valid data and nothing was added to the story
        # Or if _prepare_semester_table_data failed critically for all
        raise ValueError("No data could be processed to generate the combined PDF.")
        # Optionally, you could add a page here saying "No data available"


    # --- Build the PDF Document ---
    try:
        doc.build(story)
        log.info(f"Successfully created combined PDF: {output_pdf_path}")
    except Exception as e:
        log.error(f"Error building combined PDF: {e}", exc_info=True)
        raise Exception("Failed to build combined timetable PDF") from e