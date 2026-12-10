import zipfile
from lxml import etree
from pptx import Presentation

prs = Presentation('deck.pptx')
desired_order = [0, 5, 1, 2, 3]

temp_pptx = '/tmp/temp_deck.pptx'
prs.save(temp_pptx)

with zipfile.ZipFile(temp_pptx, 'r') as zf:
    files = {name: zf.read(name) for name in zf.namelist()}
print("Files loaded", len(files))
