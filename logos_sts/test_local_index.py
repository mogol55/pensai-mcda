import hashlib,json,os,tempfile,unittest,zipfile
from pathlib import Path
import local_index as ix
def sha(x):return hashlib.sha256(x).hexdigest()
class LocalIndex(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  self.data=self.root/'04_ARCHIVIO_SEMANTICO'/'normalizzato';self.data.mkdir(parents=True)
  base=self.root/'03_FONTI_LESSICALI';base.mkdir();(base/'baseline').write_bytes(b'baseline')
  self.lex=self.root/'lex.zip'
  with zipfile.ZipFile(self.lex,'w') as z:z.writestr(ix.MEMBER,'{"f":"Albero","k":"x"}\n{"f":"a1","k":"x"}\n')
  self.m={'baselines':[{'file':'baseline','sha256':sha(b'baseline')}],'lexicon':{'sha256':ix.digest(self.lex),'bytes':self.lex.stat().st_size,'records':2,'filtered':1},'semantic':[]}
  for lang,lemma in [('it','albero'),('fr','arbre'),('en','tree')]:
   row={'sense_id':'id-'+lang,'lemma':lemma,'synset_id':'s','source_id':lang,'language':lang,'relations':[],'definition':None,'concept_anchor':None if lang=='en' else 'i123'}
   raw=(json.dumps(row)+'\n').encode()
   if lang=='it':bad=(json.dumps({**row,'lemma':''})+'\n').encode();raw+=bad
   p=self.data/(lang+'.jsonl');p.write_bytes(raw)
   self.m['semantic'].append({'file':p.name,'language':lang,'source_id':lang,'bytes':len(raw),'sha256':sha(raw),'records':2 if lang=='it' else 1,'index_filtered':0,'quarantine':[{'line':2,'sha256':sha(bad)}] if lang=='it' else []})
  self.out=self.root/'index.sqlite3'
 def build(self):return ix.create_index(self.lex,self.root,self.out,self.m,'manifest')
 def test_build_query(self):
  self.assertEqual(self.build(),{'forms':1,'senses':3})
  self.assertEqual(self.out.stat().st_mode&0o777,0o600)
  x=ix.consult(self.out,'it','ALBERO','manifest');self.assertTrue(x['lexical_present']);self.assertEqual(x['related_count'],1);self.assertEqual(x['related'][0]['language'],'fr')
  self.assertFalse(ix.consult(self.out,'it','ignoto','manifest')['lexical_present'])
  self.assertEqual(ix.consult(self.out,'en','tree','manifest')['related_count'],0)
  with self.assertRaises(ValueError):ix.consult(self.out,'it','albero','other')
 def test_no_overwrite(self):
  self.out.write_bytes(b'preserve')
  with self.assertRaises(FileExistsError):self.build()
  self.assertEqual(self.out.read_bytes(),b'preserve')
 def test_tamper(self):
  p=self.data/'fr.jsonl';p.write_bytes(p.read_bytes().replace(b'arbre',b'arb re'))
  with self.assertRaises(ValueError):self.build()
  self.assertFalse(self.out.exists())
 def test_unexpected_invalid(self):
  self.m['semantic'][0]['quarantine']=[]
  with self.assertRaises(ValueError):self.build()
  self.assertFalse(self.out.exists())
 def test_quarantine_hash(self):
  self.m['semantic'][0]['quarantine'][0]['sha256']='0'*64
  with self.assertRaises(ValueError):self.build()
  self.assertFalse(self.out.exists())
 def test_baseline(self):
  (self.root/'03_FONTI_LESSICALI'/'baseline').write_bytes(b'changed')
  with self.assertRaises(ValueError):self.build()
  self.assertFalse(self.out.exists())
 def test_duplicate(self):
  p=self.data/'fr.jsonl';raw=p.read_bytes().replace(b'id-fr',b'id-it');p.write_bytes(raw);self.m['semantic'][1]['sha256']=sha(raw)
  with self.assertRaises(Exception):self.build()
  self.assertFalse(self.out.exists())
if __name__=='__main__':unittest.main()
