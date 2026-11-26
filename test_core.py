import tempfile,unittest,json
from pathlib import Path
from core import *
class TrialTests(unittest.TestCase):
 def test_hybrid(self):
  with tempfile.TemporaryDirectory() as t:
   r=Path(t); initialize(r); (r/'gc/Metroid Prime.rvz').touch(); (r/'gc/Z/The Legend of Zelda.iso').touch(); (r/'gc/F/not_a_game.txt').touch()
   before=set(r.rglob('*')); data=scan(r); self.assertEqual([(g['name'],g['letter']) for g in data['GameCube']],[('Metroid Prime','M'),('The Legend of Zelda','Z')]); self.assertEqual(data['Dreamcast'],[]); self.assertEqual(set(r.rglob('*')),before)
 def test_numeric_and_article(self): self.assertEqual([bucket(n) for n in ['007','The Wind Waker','A Game','Éclair']],['#','W','G','#'])
 def test_multidisc(self):
  with tempfile.TemporaryDirectory() as t:
   r=Path(t); initialize(r); p=r/'psx/F'; (p/'Disc 1.chd').touch();(p/'Disc 2.chd').touch();(p/'Final Fantasy.m3u').write_text('Disc 1.chd\nDisc 2.chd'); self.assertEqual(len(scan(r)['PlayStation 1']),1)
 def test_ps3(self):
  with tempfile.TemporaryDirectory() as t:
   r=Path(t); initialize(r); p=r/'ps3/A/A Game/PS3_GAME/USRDIR';p.mkdir(parents=True);(p/'EBOOT.BIN').touch();self.assertEqual(scan(r)['PlayStation 3'][0]['name'],'A Game')
 def test_history(self):
  with tempfile.TemporaryDirectory() as t:
   r=Path(t); s=Store(r);s.select('VICTORIA');s.record('GameCube','x');s.select('GUEST');s.record('GameCube','y');s=Store(r);self.assertEqual(s.data['recent'],{'VICTORIA':{'GameCube':['x']}})
 def test_offline(self):
  with self.assertRaises(ValueError): scan(Path('/unlikely-foundry-offline'))
 def test_command(self): self.assertEqual(build_command(['dolphin','-e','{game}'],'/a b/test.iso','/x'),['dolphin','-e','/a b/test.iso'])
 def test_events(self):
  with tempfile.TemporaryDirectory() as t:
   e=Events(Path(t));e.add('launch');self.assertEqual(e.export(),[]);e.enabled=True;e.add('launch',True,12);e.add('private note');self.assertEqual(len(e.export()),1);self.assertEqual(e.export()[0]['ms'],12)
if __name__=='__main__':unittest.main()
