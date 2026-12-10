import openpyxl
wb = openpyxl.load_workbook('sales.xlsx')
ws = wb['Sales']
total = 0.0
for row in ws.iter_rows(min_row=2, values_only=True):
    date_val, region, product, units, unit_price = row
    if region == 'North' and date_val.month >= 4 and date_val.month <= 6:
        total += units * unit_price
print(f'{total:.2f}')
with open('answer.txt', 'w') as f:
    f.write(f'{total:.2f}')