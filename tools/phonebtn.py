import glob,sys
from lxml import etree
def R(z): return [float(z.get(k)) for k in 'xywh']
tot=ok=0
for f in sorted(glob.glob('out12/*/*.twb')):
  t=etree.parse(f); ch=False
  for d in t.findall('dashboards/dashboard'):
    for dl in d.iter('devicelayout'):
      zr=dl.find('zones'); H=int(dl.find('size').get('maxheight')); W=375
      for z in zr.iter('zone'):
        if 'exportall' not in (z.get('param') or '') or z.get('hidden-by-user')=='true': continue
        x,y,w,h=R(z); wpx=w*W/1e5
        if wpx>=300 and abs(h*H/1e5-48)<1: continue
        tot+=1
        nx,nw=8*1e5/W,359*1e5/W; nh=48*1e5/H
        # keep bottom edge if growing in height would collide; try top-anchored first
        cand=[(nx,y,nw,nh),(nx,y+h-nh,nw,nh)]
        others=[o for o in zr.iter('zone') if o is not z and o.get('x') and o.get('hidden-by-user')!='true'
                and not (o.get('type-v2') or '').startswith('layout') and o.get('type-v2')!='empty' and z not in o.iterdescendants()]
        g=8*1e5/H
        done=False
        for c in cand:
          clash=[o.get('id') for o in others if R(o)[0]<c[0]+c[2] and R(o)[0]+R(o)[2]>c[0] and R(o)[1]<c[1]+c[3]+g and R(o)[1]+R(o)[3]>c[1]-g
                 and not (R(o)[0]<=x+1 and R(o)[1]<=y+1 and R(o)[0]+R(o)[2]>=x+w-1 and R(o)[1]+R(o)[3]>=y+h-1)]
          if not clash:
            z.set('x',str(round(c[0]))); z.set('y',str(round(c[1]))); z.set('w',str(round(c[2]))); z.set('h',str(round(c[3]))); ok+=1; ch=True; done=True; break
        if not done: print('  kept',f.split('/')[1],d.get('name')[:20],z.get('id'),round(wpx),'px; would touch',clash[:4])
  if ch: t.write(f,xml_declaration=True,encoding='utf-8')
print('phone buttons widened',ok,'of',tot)
