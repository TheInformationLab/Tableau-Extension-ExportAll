"""Replace dropdown industry controls with the accessible filter-select extension (French 'Tous').
usage: filter_selects.py src.twb dst.twb lang spec.json
spec: [{"dashboard":..., "zone":"2457", "mode":"filter|param", "domain":"relevant|all", "label":"Industrie"}]"""
import sys, json, copy, uuid
from lxml import etree
EXT_ID='ca.on.mlitsd.extensions.filterselect'; VER='1.0.0'
URL='https://ermiasgelaye.github.io/Tableau-Extension-ExportAll/filterselect/'
src,dst,lang,spec=sys.argv[1:5]; spec=json.load(open(spec))
if len(sys.argv)>5 and sys.argv[5]=='--multi':
    EXT_ID='ca.on.mlitsd.extensions.filtermulti'; URL='https://ermiasgelaye.github.io/Tableau-Extension-ExportAll/filterselect/multi.html'
t=etree.parse(src); root=t.getroot()
cap={}
for c in root.iter('column'):
    if c.get('caption'): cap.setdefault(c.get('name'),c.get('caption'))
maxid=max(int(z.get('id')) for z in root.iter('zone') if (z.get('id') or '').isdigit())
n=0
for s in spec:
    db=[d for d in root.iter('dashboard') if d.get('name')==s['dashboard']][0]
    for z in [z for z in db.iter('zone') if z.get('id')==s['zone'] and z.get('type-v2') in ('filter','paramctrl')]:
        p=z.get('param')
        if s['mode']=='param': field=cap['['+p.split('].[',1)[1]] if False else cap[p.split('.',1)[1]]
        else: field=cap['['+p.split('].[',1)[1][:-1].split(':')[1]+']']
        maxid+=1
        nz=etree.Element('zone')
        for k in ('forceUpdate','h','id','param','type-v2','w','x','y'):
            v={'forceUpdate':'true','id':str(maxid),'param':f'[{EXT_ID}].[{VER}].[{URL}]','type-v2':'dashboard-object'}.get(k,z.get(k))
            if v is not None: nz.set(k,v)
        ai=etree.SubElement(nz,'add-in',{'add-in-id':EXT_ID,'extension-url':URL,'extension-version':VER,'instance-id':uuid.uuid4().hex.upper()})
        st=etree.SubElement(ai,'instance-settings')
        for k,v in (('mode',s['mode']),('field',field),('sheet',z.get('name') or ''),('domain',s.get('domain', z.get('values') or 'all')),
                    ('label',s['label']),('lang',lang),('allValue','All'),('fontSize','16'),('multi','1' if s.get('multi') else '0'),('showAll','0' if s.get('showAll')==False else '1')):
            etree.SubElement(st,'setting',key=k,value=v)
        etree.SubElement(etree.SubElement(ai,'type-settings'),'dashboard')
        zs=z.find('zone-style')
        if zs is not None: nz.append(copy.deepcopy(zs))
        nz.tail=z.tail; z.getparent().replace(z,nz); n+=1
        ph=any(a.tag=='devicelayout' for a in nz.iterancestors())
        print(s['dashboard'][:24],'phone' if ph else 'desk',s['zone'],'->',maxid,s['mode'],repr(field),'domain',nz.find('.//setting[@key="domain"]').get('value'))
refs=root.find('referenced-extensions')
if refs is None:
    refs=etree.SubElement(root,'referenced-extensions')
tmpl=None
for r in refs.findall('referenced-extension'):
    if r.find('.//dashboard-extension') is not None: tmpl=r
if any(d.get('id')==EXT_ID for d in refs.iter('dashboard-extension')):
    t.write(dst,xml_declaration=True,encoding='utf-8'); print('replaced',n); sys.exit()
new=copy.deepcopy(tmpl); de=new.find('.//dashboard-extension')
de.set('id',EXT_ID); de.set('extension-version',VER)
de.find('description').text='Accessible dropdown with type-ahead that sets a Tableau filter or parameter (French "Tous").'
de.find('min-api-version').text='1.4'; de.find('source-location/url').text=URL
cm=de.find('context-menu')
if cm is not None: de.remove(cm)
for tx in new.iter('text'): tx.text='Filter select' if 'filterselect' in EXT_ID else 'Filter multi-select'
refs.append(new)
t.write(dst,xml_declaration=True,encoding='utf-8'); print('replaced',n)
