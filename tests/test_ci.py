import json, os, runpy, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

SHA='b'*40

class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.c=runpy.run_path('hatcher-ci')['check'].__globals__
        self.p=runpy.run_path('hatcher-ci-status')['publish'].__globals__
        for g in [self.c,self.p]:
            for key in ('CONFIG','STATE','CACHE','OUTBOX'):
                g[key]=self.root/key
                g[key].mkdir(exist_ok=True)
            g['OWNER_FILE']=self.root/'owner'
        self.c['OWNER_FILE'].write_text('Example')
        self.config=self.c['CONFIG']/'docs.json'
        self.config.write_text(json.dumps({'branch':'main','test':'npm test'}))
        self.phases=[]
        def box(phase,script,args,**kw):
            self.phases.append(phase)
            if phase=='poll':
                self.assertEqual(args[0],'https://github.com/Example/docs.git')
                return SHA+'\trefs/heads/main\n'
            if phase=='fetch':
                self.assertEqual(args[-1],SHA)
                kw['output_file'].write(b'fixture')
            if phase=='test':
                self.assertEqual(args[0],SHA)
                return 'private test output'
        self.c['run_box']=box

    def test_exact_commit_skips_then_rechecks(self):
        check=self.c['check']
        self.assertTrue(check('docs',False))
        self.assertTrue(check('docs',False))
        self.assertEqual(self.phases,['poll','fetch','test','poll'])
        self.config.write_text(json.dumps({'branch':'main','test':'node --test'}))
        self.assertTrue(check('docs',False))
        self.assertTrue(check('docs',True))
        self.assertEqual(self.phases.count('test'),3)
        data=json.loads(next(self.p['OUTBOX'].glob('*.json')).read_text())
        self.assertEqual(data,{'project':'docs','sha':SHA,'state':'success'})

    def test_failed_checks_are_retried(self):
        box=self.c['run_box']
        def fail(phase,*a,**kw):
            if phase=='test':
                raise RuntimeError('test exit 2')
            return box(phase,*a,**kw)
        self.c['run_box']=fail
        self.assertFalse(self.c['check']('docs',False))
        self.assertEqual(json.loads(next(self.p['OUTBOX'].glob('*')).read_text())['state'],'failure')
        self.c['run_box']=box
        self.assertTrue(self.c['check']('docs',False))

    def test_invalid_repo_branch_and_owner(self):
        for name in ['../repo','org/repo','--help','repo ','']:
            with self.assertRaises(ValueError):
                self.c['check_name'](name)
        with self.assertRaises(ValueError):
            self.c['validate']({'branch':'a..b','test':'ls'})
        self.c['OWNER_FILE'].write_text('a/b')
        self.assertFalse(self.c['check']('docs',False))
        self.assertEqual(self.phases,[])

    def test_container_limits(self):
        for option in ['--cap-drop=ALL','--read-only','--pids-limit=96','--user=65534:65534','--cpus=1']:
            self.assertIn(option,self.c['FLAGS'])

    def test_offline_publisher_retry_and_deduplication(self):
        sent=[]
        def api(*args):
            if args[0]=='--method':
                self.assertIn('repos/Example/docs/statuses/'+SHA,args)
                sent.append(dict(a.split('=',1) for a in args if '=' in a))
                if len(sent)==1:
                    raise RuntimeError('connection closed after POST')
                return sent[-1]
            return {'sha':SHA,'statuses':sent[-1:]}
        self.p['gh']=api
        # The emitted file belongs to this test's temporary, unprivileged user.
        original=Path.stat
        def stat(p,*a,**kw):
            s=original(p,*a,**kw)
            return os.stat_result((*s[:4],0,*s[5:])) if p.parent==self.p['OUTBOX'] else s
        with patch.object(Path,'stat',stat):
            self.c['emit']('docs',SHA,'pending')
            self.assertEqual(self.p['main'](),1)
            self.assertEqual(self.p['main'](),0)
            self.c['emit']('docs',SHA,'success')
            self.assertEqual(self.p['main'](),0)
            self.assertEqual(self.p['main'](),0)
        self.assertEqual([s['state'] for s in sent],['pending','success'])
        self.assertTrue(all(set(s)=={'context','description','state'} for s in sent))
