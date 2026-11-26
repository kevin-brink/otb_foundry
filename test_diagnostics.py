import json, tempfile, unittest, zipfile
from pathlib import Path
from diagnostics import init, collect, write_report
class Tests(unittest.TestCase):
    def test_missing_and_valid_files(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); state=init(root/'diagnostics'); cfg=root/'config.json'; cfg.write_text('{bad')
            report=collect(root,cfg,root/'missing',state)
            checks={x['check']:x['status'] for x in report['checks']}
            self.assertEqual(checks['Configuration syntax'],'FAIL'); self.assertEqual(checks['Foundry installed files'],'FAIL'); self.assertEqual(checks['Archive storage'],'FAIL')
    def test_report_privacy_and_output(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); state=init(root/'diagnostics'); cfg=root/'config.json'; cfg.write_text(json.dumps({'private':'DO_NOT_EXPORT_ME'})); (state/'inbox'/'private.txt').write_text('SECRET_LOCAL_NOTE')
            for f in ('foundry.py','core.py','pads.py','ui.html'): (root/f).write_text('example')
            report=collect(root,cfg,root,state); dest=write_report(state,report)
            with zipfile.ZipFile(dest) as z:
                self.assertEqual(set(z.namelist()),{'report.json','summary.txt','issue-template.txt','engineering_events.json'}); content=''.join(z.read(n).decode() for n in z.namelist()); self.assertNotIn('DO_NOT_EXPORT_ME',content); self.assertNotIn('SECRET_LOCAL_NOTE',content)
            self.assertEqual(report['summary']['FAIL'],0)
if __name__=='__main__': unittest.main()
