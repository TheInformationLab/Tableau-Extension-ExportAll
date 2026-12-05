"""Post-process: set multi on given filterselect fields, then remove overlays drawn in front of filterselect controls."""
import sys
from lxml import etree
src,dst=sys.argv[1:3]; multi=set(sys.argv[3].split('|')) if len(sys.argv)>3 and sys.argv[3] else set()
t=etree.parse(src); root=t.getroot()
def R(z): return [float(z.get(k)) for k in 'xywh']
for st in root.iter('instance-settings'):
    f=st.find("setting[@key='field']")
    if f is not None and f.get('value') in multi:
        m=st.find("setting[@key='multi']")
        if m is None: m=etree.SubElement(st,'setting',key='multi')
        m.set('value','1')
n=0
for db in root.iter('dashboard'):
    roots=[db.find('zones')]+[dl.find('zones') for dl in db.iter('devicelayout')]
    for zr in roots:
        if zr is None: continue
        seq=list(zr.iter('zone')); order={id(z):i for i,z in enumerate(seq)}
        floating=set(id(z) for z in list(zr)[1:])
        ctrls=[z for z in seq if 'filterselect' in (z.get('param') or '')]
        for c in ctrls:
            x,y,w,h=R(c)
            for o in seq:
                if o is c or o.get('x') is None or (o.get('type-v2') not in (None,'text')) or o.getparent() is None: continue
                if order[id(o)]<=order[id(c)] or id(o) not in floating: continue
                a,b,cc,d=R(o); ix=min(x+w,a+cc)-max(x,a); iy=min(y+h,b+d)-max(y,b)
                if ix>0 and iy>0 and ix*iy>0.3*w*h and cc*d<=2.5*w*h:
                    if o.get('hidden-by-user')=='true': continue
                    print('  hide',db.get('name')[:22],'phone' if zr is not roots[0] else 'desk',o.get('id'),o.get('type-v2') or 'sheet',o.get('name'))
                    o.set('hidden-by-user','true'); n+=1
# bring every filterselect zone to the front of its layout (so its opened list draws over what is below) and record its id
moved=0
for db in root.findall('dashboards/dashboard'):
    for zr in [db.find('zones')]+[dl.find('zones') for dl in db.iter('devicelayout')]:
        if zr is None: continue
        for z in [c for c in list(zr)[1:] if 'filterselect' in (c.get('param') or '')]:
            tail=z.tail; zr.remove(z); zr.append(z); z.tail=tail; moved+=1
        for z in zr.iter('zone'):
            st=z.find('.//instance-settings')
            if st is not None and 'filterselect' in (z.get('param') or ''):
                zi=st.find("setting[@key='zoneId']")
                if zi is None: zi=etree.SubElement(st,'setting',key='zoneId')
                zi.set('value',z.get('id'))
t.write(dst,xml_declaration=True,encoding='utf-8'); print('hidden',n,'front',moved)
