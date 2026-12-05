import unittest,tempfile,json,csv
from pathlib import Path
from doctor import metrics,analyze,compare,run
class Tests(unittest.TestCase):
    def test_even(self):self.assertAlmostEqual(metrics([1000/60]*600,60)['fps'],60)
    def test_uneven_same_fps(self):
        m=metrics([8,25.333333]*300,60); self.assertAlmostEqual(m['fps'],60);self.assertGreater(m['jitter'],17)
    def test_late(self):self.assertEqual(metrics([16,60],60)['spikes50'],1)
    def test_empty(self):self.assertIsNone(metrics([0,None],60))
    def test_demo(self):
        with tempfile.TemporaryDirectory() as d:
            r,c=run(Path('demo/manifest.json'),Path(d));self.assertEqual(len(r),4);self.assertEqual(c[1]['verdict'],'Promising; repeat A/B/A');self.assertEqual(c[0]['verdict'],'Inconclusive');self.assertTrue((Path(d)/'report.html').exists())
    def test_multifactor(self):
        r,c=run(Path('demo/manifest.json'),Path(tempfile.mkdtemp()));r[1]['settings']['vsync']=False;self.assertEqual(compare(r[0],r[1])['verdict'],'Inconclusive')
    def test_no_display(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'a.csv').write_text('MsBetweenPresents,Dropped\n16,0\n17,1\n');r=analyze({'name':'x','presentmon':'a.csv'},p);self.assertIsNone(r['display']);self.assertEqual(r['dropped'],1)
    def test_multiple_chains(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'a.csv').write_text('SwapChainAddress,MsBetweenPresents\n1,16\n2,17\n');self.assertRaises(ValueError,analyze,{'name':'x','presentmon':'a.csv'},p)
    def test_engine(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'a.csv').write_text('MsBetweenPresents\n16\n17\n');(p/'e.csv').write_text('simulation_id,spu_critical_wait_ms\n1,3\n1,4\n2,5\n');r=analyze({'name':'x','presentmon':'a.csv','engine':'e.csv'},p);self.assertEqual(r['engine']['adjacent_repeats'],1);self.assertEqual(r['engine']['spu_wait']['mean'],4)
    def test_dropped_display(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'a.csv').write_text('MsBetweenPresents,MsBetweenDisplayChange,Dropped\n16,16,0\n17,100,1\n');r=analyze({'name':'x','presentmon':'a.csv'},p);self.assertEqual(r['display']['n'],1)
if __name__=='__main__':unittest.main()
