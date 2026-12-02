import json, os, shutil, sys, tempfile, unittest
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));sys.path.insert(0,ROOT)

def temp_root():
    r=tempfile.mkdtemp(prefix='s10v2_')
    for d in ['config','logs','tasks','learning','research','sandbox','backups','tests','tools','skills','memory','workspaces/default']:
        os.makedirs(os.path.join(r,d),exist_ok=True)
    with open(os.path.join(ROOT,'config','s10_config.json'),encoding='utf-8') as f:c=json.load(f)
    with open(os.path.join(r,'config','s10_config.json'),'w',encoding='utf-8') as f:json.dump(c,f)
    return r

class TestPythonPolicyV2(unittest.TestCase):
    def test_safe_math_allowed(self):
        from tools.python_tool import run_python
        r=temp_root();out=run_python('import math\nprint(math.sqrt(81))',os.path.join(r,'sandbox'));self.assertTrue(out['ok']);self.assertEqual(out['stdout'].strip(),'9.0');shutil.rmtree(r)
    def test_dynamic_import_blocked(self):
        from tools.python_tool import run_python
        r=temp_root();out=run_python("x=__import__('os')\nprint(x)",os.path.join(r,'sandbox'));self.assertFalse(out['ok']);shutil.rmtree(r)
    def test_dunder_attribute_blocked(self):
        from tools.python_tool import run_python
        r=temp_root();out=run_python("print((1).__class__)",os.path.join(r,'sandbox'));self.assertFalse(out['ok']);shutil.rmtree(r)

class TestTaskQueueV2(unittest.TestCase):
    def test_persistent_queue(self):
        from core.task_queue import TaskQueue
        r=temp_root();q=TaskQueue(r);a=q.add('hello');b=q.claim_next();self.assertEqual(a['id'],b['id']);q.finish(a['id'],{'ok':1});self.assertEqual(q.list()[-1]['status'],'done');shutil.rmtree(r)

class TestGrowthV2(unittest.TestCase):
    def test_growth_profile(self):
        from learning.growth import GrowthEngine
        r=temp_root();g=GrowthEngine(r);g.record('translation',True,1.0);g.record('translation',False,2.0,'placeholder mismatch');p=g.profile()['translation'];self.assertEqual(p['uses'],2);self.assertEqual(p['success_rate'],0.5);self.assertTrue(g.data['recommendations']);shutil.rmtree(r)

class TestSearchV2(unittest.TestCase):
    def test_private_url_blocked(self):
        from tools.search_tool import S10Search
        s=S10Search();out=s.fetch_text('http://localhost:1234/secret');self.assertFalse(out['ok']);self.assertIn('local',out['error'])
    def test_reliability(self):
        from tools.search_tool import S10Search
        s=S10Search();self.assertEqual(s._reliability('https://github.com/a/b'),'high');self.assertEqual(s._reliability('https://quora.com/x'),'low')

class TestTerminalV2(unittest.TestCase):
    def test_blocks_shell_chaining(self):
        from tools.terminal_tool import run_terminal, TerminalBlocked
        r=temp_root()
        with self.assertRaises(TerminalBlocked):run_terminal('git status & whoami',r)
        shutil.rmtree(r)

class TestDeliberationV2(unittest.TestCase):
    def test_sequential_roles(self):
        from agents.deliberation import CouncilDeliberator
        class Fake:
            available=True
            def chat(self,*a,**k):return 'PROPOSAL: x\nEVIDENCE_NEEDED: y\nRISK: low\nNEXT: z'
        r=temp_root();d=CouncilDeliberator(r,Fake());o=d.deliberate('task',['Planner','Judge']);self.assertEqual(len(o['messages']),2);self.assertTrue(os.listdir(os.path.join(r,'logs','council')));shutil.rmtree(r)

class TestModelAdapterV2(unittest.TestCase):
    def test_auto_model_choice(self):
        from core.llm import LMStudioAdapter
        x=LMStudioAdapter.__new__(LMStudioAdapter);x.models=['other','Qwen3-27B'];self.assertEqual(x._choose('qwen'),'Qwen3-27B');self.assertEqual(x._choose('auto'),'other')

class TestPermissionsV2(unittest.TestCase):
    def test_approval_is_logged(self):
        from core.permissions import PermissionManager, ApprovalRequired
        from core.events import TraceLog
        r=temp_root();t=TraceLog(r);pm=PermissionManager(5)
        with self.assertRaises(ApprovalRequired):pm.require(4,'install tool',t)
        a=t._read_json(t.approvals_path,{'pending':[]});self.assertEqual(len(a['pending']),1);shutil.rmtree(r)

class TestResourceV2(unittest.TestCase):
    def test_snapshot_shape(self):
        from core.resource_monitor import snapshot
        s=snapshot();self.assertIn('cpu_percent',s);self.assertIn('gpus',s);self.assertIsInstance(s['gpus'],list)

class TestSelfImproveV2(unittest.TestCase):
    def test_shadow_validation_before_install(self):
        from self_improve import SelfImprovement
        r=temp_root();os.makedirs(os.path.join(r,'core'),exist_ok=True)
        with open(os.path.join(r,'core','sample.py'),'w') as f:f.write('VALUE=1\n')
        with open(os.path.join(r,'tests','test_shadow.py'),'w') as f:f.write("import unittest\nfrom core import sample\nclass T(unittest.TestCase):\n def test_v(self): self.assertEqual(sample.VALUE,2)\n")
        open(os.path.join(r,'core','__init__.py'),'w').close()
        si=SelfImprovement(r);p=si.propose('core/sample.py','VALUE=2\n','upgrade');v=si.validate(p['id']);self.assertTrue(v['ok']);shutil.rmtree(r)

if __name__=='__main__':unittest.main(verbosity=2)
