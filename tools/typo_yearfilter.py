"""Year-filter typography for Collective Agreements Interactive Search (EN/FR).
Headings + From/To labels: Open Sans, 16, #000000, keep bold. Year inputs: Open Sans 16 #000000.
Only typography; gap of nbsp in From/To line trimmed so 'To:' keeps its position after the font swap."""
import sys, re
from lxml import etree
from fontTools.ttLib import TTFont
RAL='/tmp/fonts/fontsource-raleway-5.3.0/package/files/raleway-latin-700-normal.woff'
OPS='/tmp/fonts/fontsource-open-sans-5.3.0/package/files/open-sans-latin-700-normal.woff'
def mk(p):
    f=TTFont(p); c=f.getBestCmap(); h=f['hmtx']; u=f['head'].unitsPerEm
    return lambda s: sum(h[c.get(ord(ch),c[32])][0] for ch in s)/u
wR,wO=mk(RAL),mk(OPS)
DASH='Collective Agreements Interactive Search'
TEXT_IDS={'2244','2245','2246'}
src,dst=sys.argv[1],sys.argv[2]
t=etree.parse(src); n_runs=n_par=0; log=[]
d=[d for d in t.iter('dashboard') if d.get('name')==DASH][0]
params=set()
for z in d.iter('zone'):
    if z.get('type-v2')=='paramctrl' and z.get('mode')=='type_in':
        params.add(z.get('param'))
    if z.get('type-v2')=='text' and z.get('id') in TEXT_IDS:
        for r in z.iter('run'):
            if r.get('fontname') is None: continue   # line-break runs: untouched
            r.set('fontname','Open Sans'); r.set('fontsize','16'); r.set('fontcolor','#000000')
            txt=r.text or ''
            m=re.match(r'^(\s*\S+ ?:? )([\xa0 ]+)(\S.*)$',txt,re.S)
            if m:  # From/To line: keep 2nd label in place
                a,gap,b=m.groups(); target=wR(a+gap)
                best=gap
                while len(best)>1 and abs(wO(a+best[1:])-target)<abs(wO(a+best)-target):
                    best=best[1:]
                r.text=a+best+b
                log.append(f'{txt!r} -> {r.text!r}  shift {16*4/3*(wO(a+best)-target):+.1f}px (was {16*4/3*(wO(a+gap)-target):+.1f}px)')
            n_runs+=1
st=d.find('style')
rule=st.find("style-rule[@element='parameter-ctrl']")
if rule is None:
    rule=etree.SubElement(st,'style-rule',element='parameter-ctrl')
for p in sorted(params):
    for f in rule.findall('format'):
        if f.get('field')==p and f.get('attr') in ('font-size','font-family','color'):
            rule.remove(f)
    for a,v in (('font-family','Open Sans'),('font-size','16'),('color','#000000')):
        etree.SubElement(rule,'format',attr=a,field=p,value=v)
    n_par+=1
t.write(dst,xml_declaration=True,encoding='utf-8')
print(f'{src.split("/")[-1]}: {n_runs} text runs, {n_par} year inputs'); print('\n'.join(log))
