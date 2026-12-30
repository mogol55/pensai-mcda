"""Rigenera i riferimenti, usando come oracolo esclusivamente la RC1 Python fornita.
Uso: PYTHONPATH=/path/PENSAI_MCDA_0.2 python3 tests/generate_python_reference.py
Attenzione: sovrascrive python_reference.json nella cartella tests.
"""
import json, random, copy
from pathlib import Path
from pensai_app.scoring import evaluate
root=Path(__file__).resolve().parents[1]
rng=random.Random(20261221)
base=json.loads((root/'examples/acquisto.json').read_text())
cases=[]
def add(i,r):
    cases.append({'id':i,'request':r,'expected':evaluate(r)})
add('acquisto',base)
r=copy.deepcopy(base)
r['policy']['criteria'][0]['label']='Qualità / è 😀'
r['policy']['criteria'][0]['weight']=1e-7
r['policy']['criteria'][1]['weight']=1e16
r['policy']['criteria'][1]['scale'].update(min=-1e308,max=1e308)
add('unicode_exponents',r)
for i in range(32):
    m=rng.randint(1,8); n=rng.randint(2,5)
    criteria=[{'key':f'c{j}','label':f'Criterio {j}','weight':rng.randint(1,100),'direction':rng.choice(('benefit','cost')),'scale':{'type':'measured','min':-20,'max':80,'unit':'u'}} for j in range(m)]
    request={'version':'pensai-mcda-0.2','policy':{'version':'0.2.0','minimum_score':0.2,'criteria':criteria},'alternatives':[{'id':f'a{k}','name':f'A{k}','values':{f'c{j}':rng.randint(-20,80) for j in range(m)}} for k in range(n)]}
    add(f'random_{i:02d}',request)
(root/'tests/python_reference.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2)+'\n')
print('reference fixtures',len(cases))
