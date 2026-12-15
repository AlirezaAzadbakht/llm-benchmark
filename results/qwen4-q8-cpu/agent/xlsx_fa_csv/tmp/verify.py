from openpyxl import load_workbook
wb = load_workbook('employees.xlsx')
ws = wb.active
print('sheet:', ws.title, '| RTL:', ws.sheet_view.rightToLeft)
print('header bold:', [ws.cell(1, c).font.bold for c in (1, 2, 3)])
for r in range(2, 6):
    c3 = ws.cell(r, 3)
    print(ws.cell(r, 1).value, ws.cell(r, 2).value, repr(c3.value), type(c3.value).__name__, c3.number_format)
