"""ODS filter standardisation for one workbook.
usage: ods_filters.py src.twb dst.twb lang spec.json
spec = {"convert":[{dash,zone,layout?,mode,label,showAll?,multi?,domain?,parentField?,parentParam?,parentMap?}],
        "patch":[{dash?,field,set:{k:v}}]}
- convert: replaces a native quick filter / parameter control with the filterselect extension.
  Tiled controls keep an empty placeholder in their slot; the extension floats on top at the same rectangle.
- patch: adds/overrides settings on existing filterselect instances (matched by their 'field' setting).
- then: overlays (sheets/text boxes) drawn in front of every filterselect control are hidden,
  each filterselect zone is brought to the front of its layout and its zone id is recorded."""
import sys, json, copy, uuid
from lxml import etree

EXT_ID = 'ca.on.mlitsd.extensions.filterselect'; VER = '1.0.0'
URL = 'https://ermiasgelaye.github.io/Tableau-Extension-ExportAll/filterselect/'
src, dst, lang, specf = sys.argv[1:5]
spec = json.load(open(specf))
t = etree.parse(src); root = t.getroot()
cap = {}
for c in root.iter('column'):
    if c.get('caption'): cap.setdefault(c.get('name'), c.get('caption'))
maxid = max(int(z.get('id')) for z in root.iter('zone') if (z.get('id') or '').isdigit())
def R(z): return [float(z.get(k)) for k in 'xywh']
def dashes(prefix):
    return [d for d in root.findall('dashboards/dashboard') if (d.get('name') or '').startswith(prefix or '')]
def layouts(d, which):
    out = []
    if which in (None, 'both', 'desk'): out.append(d.find('zones'))
    if which in (None, 'both', 'phone'): out += [dl.find('zones') for dl in d.iter('devicelayout')]
    return [z for z in out if z is not None]

log = []
for s in spec.get('convert', []):
    hit = 0
    for d in dashes(s['dash']):
        for zr in layouts(d, s.get('layout')):
            for z in [z for z in zr.iter('zone') if z.get('id') == s['zone'] and z.get('type-v2') in ('filter', 'paramctrl')]:
                p = z.get('param')
                field = cap[p.split('.', 1)[1]] if s['mode'] == 'param' else cap['[' + p.split('].[', 1)[1][:-1].split(':')[1] + ']']
                global_id = None
                maxid += 1
                nz = etree.Element('zone')
                for k, v in (('forceUpdate', 'true'), ('h', z.get('h')), ('id', str(maxid)), ('param', f'[{EXT_ID}].[{VER}].[{URL}]'),
                             ('type-v2', 'dashboard-object'), ('w', z.get('w')), ('x', z.get('x')), ('y', z.get('y'))):
                    nz.set(k, v)
                ai = etree.SubElement(nz, 'add-in', {'add-in-id': EXT_ID, 'extension-url': URL, 'extension-version': VER,
                                                     'instance-id': uuid.uuid4().hex.upper()})
                st = etree.SubElement(ai, 'instance-settings')
                sets = {'mode': s['mode'], 'field': field, 'sheet': z.get('name') or '',
                        'domain': s.get('domain', 'relevant' if s['mode'] == 'filter' else 'all'),
                        'label': s['label'], 'lang': lang, 'allValue': 'All', 'fontSize': '16',
                        'multi': '1' if s.get('multi') else '0', 'showAll': '0' if s.get('showAll') is False else '1'}
                for k in ('parentField', 'parentParam'):
                    if s.get(k): sets[k] = s[k]
                if s.get('parentMap'): sets['parentMap'] = json.dumps(json.load(open(s['parentMap'])), ensure_ascii=False)
                for k, v in sets.items(): etree.SubElement(st, 'setting', key=k, value=v)
                etree.SubElement(etree.SubElement(ai, 'type-settings'), 'dashboard')
                zs = z.find('zone-style')
                if zs is not None: nz.append(copy.deepcopy(zs))
                floating = z.getparent() is zr and z is not list(zr)[0]
                if floating:
                    nz.tail = z.tail; zr.replace(z, nz)
                else:
                    ph = etree.Element('zone', {k: z.get(k) for k in ('h', 'id', 'w', 'x', 'y') if z.get(k)})
                    ph.set('type-v2', 'empty'); ph.tail = z.tail
                    z.getparent().replace(z, ph); zr.append(nz)
                hit += 1
                log.append(f"convert {d.get('name')[:24]} {'phone' if zr is not d.find('zones') else 'desk'} {s['zone']} -> {maxid} {s['mode']} {field!r}{'' if floating else ' (was tiled: placeholder kept)'}")
    if not hit: log.append(f"!! NOT FOUND {s}")

for pch in spec.get('patch', []):
    n = 0
    for d in dashes(pch.get('dash')):
        for z in d.iter('zone'):
            st = z.find('.//instance-settings')
            if st is None or 'filterselect' not in (z.get('param') or ''): continue
            if st.find("setting[@key='field']").get('value') != pch['field']: continue
            for k, v in pch['set'].items():
                if k == 'parentMap': v = json.dumps(json.load(open(v)), ensure_ascii=False)
                e = st.find(f"setting[@key='{k}']")
                if e is None: e = etree.SubElement(st, 'setting', key=k)
                e.set('value', v)
            n += 1
    log.append(f"patch {pch['field']!r} x{n} {pch['set']}" if n else f"!! patch target missing {pch}")

hidden = 0
for d in root.findall('dashboards/dashboard'):
    for zr in layouts(d, None):
        seq = list(zr.iter('zone')); order = {id(z): i for i, z in enumerate(seq)}
        floating = set(id(z) for z in list(zr)[1:])
        for c in [z for z in seq if 'filterselect' in (z.get('param') or '')]:
            x, y, w, h = R(c)
            for o in seq:
                if o is c or o.get('x') is None or o.get('type-v2') not in (None, 'text') or o.get('hidden-by-user') == 'true': continue
                if id(o) not in floating: continue
                a, b, cc, dd = R(o); ix = min(x + w, a + cc) - max(x, a); iy = min(y + h, b + dd) - max(y, b)
                if ix > 0 and iy > 0 and ix * iy > 0.3 * w * h and cc * dd <= 2.5 * w * h:
                    o.set('hidden-by-user', 'true'); hidden += 1
                    log.append(f"  hide overlay {d.get('name')[:24]} {o.get('id')} {o.get('type-v2') or 'sheet'} {o.get('name') or ''}")
        for z in [c for c in list(zr)[1:] if 'filterselect' in (c.get('param') or '')]:
            tail = z.tail; zr.remove(z); zr.append(z); z.tail = tail
        for z in zr.iter('zone'):
            st = z.find('.//instance-settings')
            if st is not None and 'filterselect' in (z.get('param') or ''):
                e = st.find("setting[@key='zoneId']")
                if e is None: e = etree.SubElement(st, 'setting', key='zoneId')
                e.set('value', z.get('id'))

refs = root.find('referenced-extensions')
if not any(d.get('id') == EXT_ID for d in refs.iter('dashboard-extension')):
    tmpl = [r for r in refs.findall('referenced-extension') if r.find('.//dashboard-extension') is not None][0]
    new = copy.deepcopy(tmpl); de = new.find('.//dashboard-extension')
    de.set('id', EXT_ID); de.set('extension-version', VER)
    de.find('description').text = 'Ontario Design System dropdown filter (All/Tous, search, Industry -> Sub-industry).'
    de.find('min-api-version').text = '1.4'; de.find('source-location/url').text = URL
    cm = de.find('context-menu')
    if cm is not None: de.remove(cm)
    for tx in new.iter('text'): tx.text = 'Filter select'
    refs.append(new)
t.write(dst, xml_declaration=True, encoding='utf-8')
print('\n'.join(log)); print(f'hidden overlays: {hidden}')
