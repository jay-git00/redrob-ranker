"""
convert_to_xlsx.py — Convert submission.csv to submission.xlsx
=============================================================
Adds proper formatting for the Redrob Data & AI Challenge submission.
"""

import csv
try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
except ImportError:
    print("Installing openpyxl...")
    import subprocess, sys
    subprocess.check_call([sys.executable, "-m", "pip", "install", "openpyxl"])
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, PatternFill, Border, Side


def convert():
    wb = Workbook()
    ws = wb.active
    ws.title = "Ranked Candidates"

    # Read CSV
    with open("submission.csv", "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        rows = list(reader)

    # Header styling
    header_font = Font(name="Calibri", bold=True, size=11, color="FFFFFF")
    header_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
    header_align = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # Data styling
    data_font = Font(name="Calibri", size=10)
    data_align = Alignment(vertical="center", wrap_text=True)
    thin_border = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin"),
    )

    # Write header row
    for col_idx, header in enumerate(rows[0], 1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_align
        cell.border = thin_border

    # Write data rows
    for row_idx, row in enumerate(rows[1:], 2):
        for col_idx, value in enumerate(row, 1):
            # Try to convert numeric values
            if col_idx == 2:  # rank
                value = int(value)
            elif col_idx == 3:  # score
                value = float(value)

            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.font = data_font
            cell.alignment = data_align
            cell.border = thin_border

    # Set column widths
    ws.column_dimensions["A"].width = 18  # candidate_id
    ws.column_dimensions["B"].width = 8   # rank
    ws.column_dimensions["C"].width = 10  # score
    ws.column_dimensions["D"].width = 100 # reasoning

    # Freeze header row
    ws.freeze_panes = "A2"

    output = "submission.xlsx"
    wb.save(output)
    print(f"Successfully created {output} with {len(rows)-1} candidates")


if __name__ == "__main__":
    convert()
