"""Does every shot start, stop and join on the right frame? Makes recordings whose frames carry their own number.

    python test_frames.py                    tests the copy this file is in
    python test_frames.py "another folder"   tests the pickcut.py and reframe.py in that folder

The rule: a start or an end means the nearest frame of the recording, and halfway means the later one.
At 30 frames a second, frame 10 is at 0.3333 and frame 11 at 0.3667:

    written   0.333   0.334   0.349   0.350   0.351   0.366   0.367
    shows     10      10      10      11      11      11      11
"""
import contextlib, importlib.util, io, json, math, subprocess, sys, tempfile, unittest
from fractions import Fraction
from pathlib import Path
sys.dont_write_bytecode=True

FOLDER=Path(__file__).resolve().parent
BITS,CELL,TALL=12,40,160     # frame number as 12 black or white blocks, with the opposite blocks underneath
SECONDS=130

def picture(n):
    rows=[b''.join((b'\xeb' if (n>>i&1)==on else b'\x10')*CELL for i in range(BITS)) for on in (1,0)]
    return rows[0]*(TALL//2)+rows[1]*(TALL//2)

def record(path,count,rate,*extra):
    ff=subprocess.Popen(['ffmpeg','-v','error','-f','rawvideo','-pix_fmt','gray','-s',f'{BITS*CELL}x{TALL}','-r',rate,'-i','-',*extra,
                         '-c:v','libx264','-preset','veryfast','-crf','12','-pix_fmt','yuv420p',str(path)],stdin=subprocess.PIPE)
    for n in range(count): ff.stdin.write(picture(n))
    ff.stdin.close()
    if ff.wait(): raise RuntimeError('FFmpeg could not make the numbered recording.')
    return path

def numbers(path,box):
    """The number on every frame of a finished clip. None means the picture is not one whole source frame."""
    crop='crop={2}:{3}:{0}:{1},'.format(*box) if box else ''
    raw=subprocess.run(['ffmpeg','-v','error','-i',str(path),'-vf',crop+f'scale={BITS}:2:flags=area,format=gray','-fps_mode','passthrough','-f','rawvideo','-'],
                       capture_output=True,check=True).stdout
    found=[]
    for k in range(0,len(raw),2*BITS):
        top,under=raw[k:k+BITS],raw[k+BITS:k+2*BITS]
        clean=all(abs(x-y)>100 for x,y in zip(top,under))
        found.append(sum((x>y)<<i for i,(x,y) in enumerate(zip(top,under))) if clean else None)
    return found

def frame(t,rate=30):
    """The rule, worked out with exact fractions from the decimals as written in cuts.json."""
    return math.floor(Fraction(str(t))*rate+Fraction(1,2))

def load(name):
    spec=importlib.util.spec_from_file_location(name,FOLDER/(name+'.py'))
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

class Frames(unittest.TestCase):
    maxDiff=None
    @classmethod
    def setUpClass(cls):
        cls.pickcut,cls.reframe=load('pickcut'),load('reframe')
        cls.place=tempfile.TemporaryDirectory()
        cls.tmp=Path(cls.place.name)
        cls.src=record(cls.tmp/'thirty.mp4',SECONDS*30,'30')
    @classmethod
    def tearDownClass(cls):
        cls.place.cleanup()

    def shown(self,src,cuts,how):
        """Render cuts, then read which source frame each output frame shows, one list per shot."""
        plan={'id':self.pickcut.inspect(src)[2],'cuts':[{'start':a,'end':b,'line':''} for a,b in cuts]}
        out=self.tmp/'clip.mp4'
        out.unlink(missing_ok=True)
        high=round(1080*TALL/(BITS*CELL))
        with contextlib.redirect_stdout(io.StringIO()):
            if how=='reframe': self.reframe.render(src,plan,out)
            else: self.pickcut.render(src,plan,out,how)
        return numbers(out,{'source':None,'portrait':(0,846-high//2,1080,high),'reframe':(0,334+(980-high)//2,1080,high)}[how])

    def expect(self,cuts,hows=('source','reframe')):
        """Every output frame, in order: from the start frame up to, not including, the end frame of each shot."""
        want=[n for a,b in cuts for n in range(frame(a),frame(b))]
        for how in hows:
            got=self.shown(self.src,cuts,how)
            if got==want: continue
            at,wrong=0,[]
            for a,b in cuts:     # name the shots that begin wrongly, which says more than two long lists
                if got[at:at+1]!=[frame(a)]: wrong.append(f'{a} shows {got[at:at+1]}, not {frame(a)}')
                at+=frame(b)-frame(a)
            skips=[(x,y) for x,y in zip(got,got[1:]) if x is None or y is None or y!=x+1]
            self.fail(f'{how}: {len(got)} frames, expected {len(want)}. '+('; '.join(wrong) if wrong else f'steps that are not one frame: {skips}'))

    def test_all_30_positions_in_a_second(self):
        starts=[round(2*i+1+i/30,3) for i in range(30)]
        self.assertEqual([frame(t)%30 for t in starts],list(range(30)))
        for part in (starts[:15],starts[15:]):
            self.expect([(t,round(t+.3,3)) for t in part],('source','portrait','reframe'))

    def test_zero(self):
        self.expect([(0,.5)],('source','portrait','reframe'))

    def test_late_seek(self):
        self.expect([(120.067,120.4),(121.033,121.4),(123.967,124.5),(125.667,126),(128.8,129.3)])

    def test_adjacent_cut(self):
        for cuts in ([(.2,.667),(.667,1.2)],[(.2,.543),(.543,.867)],[(.213,.553),(.553,.867)],[(.2,.55),(.55,.867)]):
            with self.subTest(cuts=cuts): self.expect(cuts)

    def test_joins_at_every_phase(self):
        """Shots end to end, 24 to a file. Each join sits a millisecond further between two frames than the one before."""
        joins=[round(1+.3677*k,3) for k in range(37)]
        self.assertEqual(len({round((t*30)%1,2) for t in joins}),37)
        for part in (joins[:25],joins[12:]):
            self.expect(list(zip(part,part[1:])))

    def test_end_of_file(self):
        self.expect([(SECONDS-1.5,SECONDS-1),(SECONDS-.333,SECONDS)],('source','portrait','reframe'))

    def test_start_between_frames(self):
        starts=[round(k+1+.333+k/1000,3) for k in range(35)]
        self.assertEqual([frame(t)%30 for t in starts],[10]*17+[11]*18)
        for part in (starts[:18],starts[18:]):
            self.expect([(t,round(t+.3,3)) for t in part])

    def test_other_frame_rates(self):
        """A time taken from a frame means that frame at any rate, and a join repeats and skips nothing there either."""
        uneven="settb=1/90000,setpts='N*1500+mod(N*N*7919,900)'"
        for name,rate,step,extra in (('sixty.mp4','60',3,()),('ntsc.mp4','30000/1001',1,()),('milliseconds.mkv','60000/1001',3,()),
                                     ('late start.mkv','30',1,('-output_ts_offset','0.4')),('sixty.avi','60',3,('-bf','0')),
                                     ('uneven.mp4','60',4,('-vf',uneven,'-fps_mode','vfr','-enc_time_base','1/90000','-video_track_timescale','90000'))):
            src=record(self.tmp/name,900,rate,*extra)
            raw=json.loads(subprocess.run(['ffprobe','-v','error','-select_streams','v:0','-show_entries','packet=pts_time,dts_time:format=start_time','-of','json',str(src)],capture_output=True,check=True).stdout)
            times=sorted(float(p.get('pts_time') or p['dts_time'])-float(raw['format']['start_time']) for p in raw['packets'])
            picks=[31+73*k for k in range(12)]
            joined=[round(times[n],3) for n in picks]
            counts=[math.floor((times[m]-times[n])*30+.5001) for n,m in zip(picks,picks[1:])]
            for how in ('source','reframe'):
                with self.subTest(recording=name,renderer=how):
                    got=self.shown(src,list(zip(joined,joined[1:])),how)
                    self.assertEqual(len(got),sum(counts))
                    firsts=[got[sum(counts[:k])] for k in range(len(counts))]
                    self.assertEqual(firsts,picks[:-1],f'{name}: wrong first frames in the {how} clip')
                    steps={y-x for x,y in zip(got,got[1:])}
                    self.assertTrue(min(steps)>=1 and max(steps)<=step,f'{name}, {how}: steps between frames {sorted(steps)}')

    def test_picture_that_starts_after_the_sound(self):
        """Some recorders write the picture a moment after the sound. Its last frames can be cut like all the others."""
        plain=record(self.tmp/'plain.mp4',300,'30'); sound=['-f','lavfi','-t','10','-i','anullsrc=r=48000:cl=stereo','-map','0:v','-map','1:a','-c:a','aac']
        for name,before,after in (('delayed.mp4',['-itsoffset','0.05'],['-c:v','copy']),
                                  ('fragments.mp4',[],['-c:v','libx264','-crf','12','-bf','2','-movflags','frag_keyframe+empty_moov+default_base_moof'])):
            src=self.tmp/name
            subprocess.run(['ffmpeg','-v','error',*before,'-i',str(plain),*sound,*after,str(src)],check=True)
            raw=json.loads(subprocess.run(['ffprobe','-v','error','-select_streams','v:0','-show_entries','packet=pts_time:format=start_time','-of','json',str(src)],capture_output=True,check=True).stdout)
            times=sorted(float(p['pts_time'])-float(raw['format']['start_time']) for p in raw['packets'])
            self.assertEqual(len(times),300)
            self.assertGreater(times[0],.03)
            for how in ('source','reframe'):
                with self.subTest(recording=name,renderer=how):
                    self.assertEqual(self.shown(src,[(round(times[0],3),round(times[15],3)),(round(times[270],3),round(times[-1]+1/30-.0005,3))],how),[*range(15),*range(270,300)])

    def test_close_to_the_start(self):
        """FFmpeg cannot search the first moments of some files, such as an AVI with reordered frames. The clip still has to begin there."""
        src=record(self.tmp/'reordered.avi',300,'60','-bf','2')
        for how in ('source','reframe'):
            got=self.shown(src,[(1.017,1.5),(1.5,2)],how)
            self.assertEqual(len(got),30)
            self.assertLess(got[0],62)
            self.assertLessEqual({y-x for x,y in zip(got,got[1:])},{1,2,3})

    def test_slow_recordings(self):
        """Frames lie further apart than one thirtieth of a second there. Between two of them the rule is still the nearest, halfway the later."""
        for rate in (25,24,20,15):
            src=record(self.tmp/f'slow {rate}.mp4',60*rate,str(rate))
            steps=math.ceil(1000/rate)
            starts=[round(k+1+k*steps/11/1000,3) for k in range(12)]
            cuts=[(t,round(t+.4+k%7/1000,3)) for k,t in enumerate(starts)]+[(59.4,60)]
            for how in ('source','reframe'):
                with self.subTest(frames_per_second=rate,renderer=how):
                    got,at=self.shown(src,cuts,how),0
                    for a,b in cuts:
                        first,after=frame(a,rate),frame(b,rate)
                        n=math.floor(Fraction(after-first,rate)*30+Fraction(1,2))
                        self.assertEqual((got[at],got[at+n-1]),(first,after-1),f'{a} to {b}')
                        at+=n
                    self.assertEqual(len(got),at)

if __name__=='__main__':
    if len(sys.argv)>1 and Path(sys.argv[1]).is_dir(): FOLDER=Path(sys.argv.pop(1)).resolve()
    print('Testing',FOLDER)
    unittest.main(verbosity=2)
