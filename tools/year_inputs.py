"""Replace native type-in year boxes on CA Interactive Search with the accessible year-input extension."""
import sys, copy, uuid
from lxml import etree
EXT_ID='ca.on.mlitsd.extensions.yearinput'; VER='1.0.0'
URL='https://ermiasgelaye.github.io/Tableau-Extension-ExportAll/yearinput/'
DASH='Collective Agreements Interactive Search'
ROLE={'2431':('start','from'),'2434':('start','to'),'2437':('expiry','from'),'2441':('expiry','to'),
      '2440':('rat','from'),'2981':('rat','to'),'2442':('rat','to')}
LBL={'en':{'start':'Agreement start year','expiry':'Agreement expiry year','rat':'Ratification year','from':'from','to':'to'},
     'fr':{'start':'Début de la convention (année)','expiry':'Fin de la convention (année)','rat':'Année de ratification','from':'de','to':'à'}}
src,dst,lang=sys.argv[1:4]
t=etree.parse(src); root=t.getroot()
caps={}
for ds in root.iter('datasource'):
    if ds.get('name')=='Parameters':
        for c in ds.findall('column'): caps.setdefault('[Parameters].'+c.get('name'),c.get('caption'))
d=[x for x in root.iter('dashboard') if x.get('name')==DASH][0]
maxid=max(int(z.get('id')) for z in root.iter('zone') if (z.get('id') or '').isdigit())
def R(z): return [float(z.get(k)) for k in 'xywh']
layouts=[(d.find('zones'),1100,6100,False)]+[(dl.find('zones'),375,int(dl.find('size').get('maxheight')),True) for dl in d.iter('devicelayout')]
n=0
for zr,W,H,phone in layouts:
    for z in list(zr.iter('zone')):
        if z.get('mode')!='type_in': continue
        x,y,w,h=R(z); cx,cy=x+w/2,y+h/2
        if not phone:
            box=[b for b in zr.iter('zone') if b.get('type-v2')=='empty'
                 and b.find("zone-style/format[@attr='border-style'][@value='solid']") is not None
                 and b.find("zone-style/format[@attr='border-color'][@value='#000000']") is not None
                 and R(b)[0]<=cx<=R(b)[0]+R(b)[2] and R(b)[1]<=cy<=R(b)[1]+R(b)[3]]
            assert len(box)==1, z.get('id')
            bx,by,bw,bh=R(box[0]); bwid=int(box[0].find("zone-style/format[@attr='border-width']").get('value'))
            ix,iy=bwid*1e5/W,bwid*1e5/H
            x,y,w,h=bx+ix,by+iy,bw-2*ix,bh-2*iy
        grp,end=ROLE[z.get('id')]; L=LBL[lang]
        maxid+=1
        nz=etree.Element('zone')
        for k,v in (('forceUpdate','true'),('h',str(round(h))),('id',str(maxid)),('param',f'[{EXT_ID}].[{VER}].[{URL}]'),
                    ('type-v2','dashboard-object'),('w',str(round(w))),('x',str(round(x))),('y',str(round(y)))):
            nz.set(k,v)
        ai=etree.SubElement(nz,'add-in',{'add-in-id':EXT_ID,'extension-url':URL,'extension-version':VER,'instance-id':uuid.uuid4().hex.upper()})
        st=etree.SubElement(ai,'instance-settings')
        for k,v in (('param',caps[z.get('param')]),('label',f'{L[grp]}, {L[end]}'),('lang',lang),
                    ('border','1' if phone else '0'),('fontSize','16')):
            etree.SubElement(st,'setting',key=k,value=v)
        etree.SubElement(etree.SubElement(ai,'type-settings'),'dashboard')
        zs=etree.SubElement(nz,'zone-style')
        for a,v in (('border-style','none'),('border-width','0'),('margin','0'),('padding','0')):
            etree.SubElement(zs,'format',attr=a,value=v)
        nz.tail=z.tail
        z.getparent().replace(z,nz); n+=1
        print(('phone' if phone else 'desk'),z.get('id'),'->',maxid,repr(caps[z.get('param')]),f'{L[grp]}, {L[end]}',
              f'{w*W/1e5:.0f}x{h*H/1e5:.0f}px')
# manifest
refs=root.find('referenced-extensions')
tmpl=refs.find('referenced-extension')
new=copy.deepcopy(tmpl)
de=new.find('.//dashboard-extension'); de.set('id',EXT_ID); de.set('extension-version',VER)
de.find('description').text='Accessible year input (Open Sans 16px) that sets a Tableau parameter.'
de.find('min-api-version').text='1.4'
de.find('source-location/url').text=URL
cm=de.find('context-menu')
if cm is not None: de.remove(cm)
for tx in new.iter('text'): tx.text='Year input'
refs.append(new)
t.write(dst,xml_declaration=True,encoding='utf-8')
print('replaced',n)

# --- bring each desktop input in front of the white cover blocks that used to hide the native box
def front_fix(path):
    t=etree.parse(path); root=t.getroot()
    d=[x for x in root.iter('dashboard') if x.get('name')==DASH][0]
    zr=d.find('zones'); fl=list(zr)
    for z in [c for c in fl if 'yearinput' in (c.get('param') or '')]:
        fl=list(zr); i=fl.index(z); x,y,w,h=R(z)
        cov=[o for o in fl[i+1:] if o.get('type-v2')=='empty' and o.get('x')
             and R(o)[0]<x+w and R(o)[0]+R(o)[2]>x and R(o)[1]<y+h and R(o)[1]+R(o)[3]>y]
        if cov:
            last=max(cov,key=fl.index); tail=z.tail
            zr.remove(z); last.addnext(z); z.tail=tail
    t.write(path,xml_declaration=True,encoding='utf-8')
front_fix(dst)
