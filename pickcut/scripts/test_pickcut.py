"""Synthetic smoke test. No uploads, no fixtures and no credentials."""
from pathlib import Path
import tempfile,unittest,json
import pickcut as p

class Cases(unittest.TestCase):
    def test_bad_input(self):
        for r in ([],[{}],[{'start':0,'end':0.2}],[{'start':False,'end':1}],[{'start':1,'end':8}],
                  [{'start':1,'end':3},{'start':2.5,'end':3}],[{'start':0,'end':1,'line':'X'*56}],
                  [{'start':0,'end':1,'line':'a\nb'}],[{'start':0,'end':float("nan")}]):
            with self.assertRaises(ValueError):p.validate({'id':'ok','cuts':r},4,'ok')
        with self.assertRaises(ValueError):p.validate({'id':'x','cuts':[{'start':0,'end':1}]},4,'ok')
    def test_static_and_short(self):
        for n in [1,3,20,21,200]:
            a=p.choose(bytes(p.SIZE*n))
            self.assertEqual(len(a),min(20,n))
            self.assertEqual(a,sorted(set(a)))
            self.assertEqual(a[0],0)
            self.assertEqual(a[-1],n-1)
    def test_render(self):
        with tempfile.TemporaryDirectory() as t:
            folder=Path(t)
            src=folder/"one's test file.mp4"
            p.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=320x200:rate=30:duration=6','-c:v','libx264',src])
            info=p.board(src,folder/'A')
            self.assertEqual(len(info['times']),20)
            page=(folder/'A'/'edit.html').read_text(encoding='utf8')
            self.assertNotIn('__SHEET__',page)
            self.assertNotIn(str(src),page)
            with self.assertRaises(ValueError):p.board(src,folder/'A')
            plan={'id':info['id'],'cuts':[{'start':.5,'end':1.25,'line':"I'm using 100%: [a]; /?"},{'start':3,'end':4.25,'line':'That worked.'}]}
            for mode,w,h in [('portrait',1080,1920),('source',320,200)]:
                target=folder/(mode+'.mp4')
                p.render(src,plan,target,mode)
                width,dur,height=p.inspect_output(target)
                self.assertEqual((width,height),(w,h))
                self.assertAlmostEqual(dur,2,delta=.08)
                p.run(['ffmpeg','-v','error','-xerror','-i',target,'-f','null','-'])
                with self.assertRaises(ValueError):p.render(src,plan,target,mode)
if __name__=='__main__':unittest.main()
