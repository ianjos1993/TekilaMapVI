import re,math,collections
def load_catalog(CAT):
    txt=open(CAT,encoding='utf-8').read()
    ks=txt.split('#ifdef TEKILA_KINDS')[1].split('#endif')[0]
    kinds=re.findall(r'^\{"([a-z0-9-]+)", "((?:[^"\\]|\\.)*)", (\d), \{([^}]*)\}, (\d+)\},$',ks,re.M)
    sec=txt.split('#ifdef TEKILA_POINTS')[1].split('#endif')[0]
    rx=re.compile(r'^\{"([^"]+)", "((?:[^"\\]|\\.)*)", (\d+), "((?:[^"\\]|\\.)*)", "((?:[^"\\]|\\.)*)", "((?:[^"\\]|\\.)*)", (-?[\d.]+)f, (-?[\d.]+)f, (\d+)\},$',re.M)
    P=[dict(id=m[0],name=m[1],kind=int(m[2]),type=m[3],area=m[4],desc=m[5],x=float(m[6]),y=float(m[7]),pin=int(m[8])) for m in rx.findall(sec)]
    return txt,kinds,P
