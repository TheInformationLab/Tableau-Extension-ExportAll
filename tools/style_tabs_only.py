import sys
from lxml import etree
sys.path.insert(0, __import__('os').path.dirname(__file__))
from style_workbook import style_tabs
t=etree.parse(sys.argv[1]); n=style_tabs(t.getroot()); t.write(sys.argv[2],xml_declaration=True,encoding='utf-8'); print('tabs restyled',n)
