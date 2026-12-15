import csv
from openpyxl import Workbook
from openpyxl.styles import Font

FA = str.maketrans('\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9', '0123456789')

wb = Workbook()
ws = wb.active
ws.title = '\u06a9\u0627\u0631\u0645\u0646\u062f\u0627\u0646'
ws.sheet_view.rightToLeft = True

with open('employees_fa.csv', encoding='utf-8') as f:
    rows = list(csv.reader(f))

for r, row in enumerate(rows, 1):
    for c, val in enumerate(row, 1):
        cell = ws.cell(row=r, column=c)
        if r == 1:
            cell.value = val
            cell.font = Font(bold=True)
        elif c == 3:
            cell.value = int(val.translate(FA))
            cell.number_format = '#,##0'
        else:
            cell.value = val

for col, width in zip('ABC', (18, 12, 14)):
    ws.column_dimensions[col].width = width

wb.save('employees.xlsx')
print('saved')
