"""Derive {industry: [sub-industries]} by evaluating two Tableau IF-chain calcs over every NAICS code literal they use."""
import re, sys, json
from lxml import etree
def compile_calc(f):
    f=re.sub(r'//[^\n]*','',f)
    LEN={'NAICS_SectorCode':2,'NAICS_Subsector_Code':3,'NAICS_Industry_Code':4,'NAICS_CAN_Industry_Code':6}
    f=re.sub(r'LEFT\(STR\(\[([^\]]+)\]\),\s*(\d+)\)',lambda m:'c[:%d]'%min(int(m.group(2)),LEN.get(m.group(1),6)),f)
    f=re.sub(r'\bIN\s*\(',' in (',f)
    f=re.sub(r'(?<![<>!=])=(?!=)','==',f)
    f=re.sub(r'\bAND\b',' and ',f); f=re.sub(r'\bOR\b',' or ',f); f=re.sub(r'\bNOT\b',' not ',f)
    toks=re.split(r'\b(IF|ELSEIF|THEN|ELSE|END)\b',f)
    toks=[t for t in toks if t.strip()]
    conds=[];default=None;i=0
    while i<len(toks):
        t=toks[i].strip()
        if t in('IF','ELSEIF'): conds.append((' '.join(toks[i+1].split()),' '.join(toks[i+3].split()))); i+=4
        elif t=='ELSE': default=' '.join(toks[i+1].split()); i+=2
        else: i+=1
    fn=[(compile(c,'c','eval'),eval(v)) for c,v in conds]
    dv=eval(default) if default else None
    def run(code):
        for c,v in fn:
            if eval(c,{},{'c':code}): return v
        return dv
    return run
def build(twb,ind_name,sub_name):
    r=etree.parse(twb).getroot(); F={}
    for col in r.iter('column'):
        if col.get('name') in (ind_name,sub_name) and col.find('calculation') is not None: F[col.get('name')]=col.find('calculation').get('formula')
    ind,sub=compile_calc(F[ind_name]),compile_calc(F[sub_name])
    lits=set(re.findall(r'"(\d{2,6})"',F[ind_name]+F[sub_name]))
    m={}
    for l in sorted(lits):
        code=l.ljust(6,'0'); a,b=ind(code),sub(code)
        if a and b: m.setdefault(a,set()).add(b)
    return {k:sorted(v) for k,v in m.items()}
if __name__=='__main__':
    print(json.dumps(build(sys.argv[1],sys.argv[2],sys.argv[3]),ensure_ascii=False,indent=1))
