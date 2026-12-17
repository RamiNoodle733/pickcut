"""Reframe: a second portrait renderer for Pickcut edits.
Same cuts.json, plus two optional keys per shot, each [x, y, w, h] in fractions of the picture:
  "focus"   the action, cropped to the full width
  "detail"  a small piece of UI, shown larger in a framed inset at the same moment
Needs Python 3.10+, FFmpeg with libx264 and drawtext, and pickcut.py beside this file.
"""
import argparse, contextlib, importlib.util, io, json, math, re, shutil, subprocess, sys, tempfile
from pathlib import Path
sys.dont_write_bytecode=True

def load_pickcut():
    here=Path(__file__).resolve().parent
    p=here/'pickcut.py'
    if p.is_file():
        spec=importlib.util.spec_from_file_location('pickcut',p)
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if not hasattr(module,'clock'): sys.exit('Reframe: this pickcut.py is older than reframe.py. Keep the two from one folder together.')
        return module
    sys.exit('Reframe: put pickcut.py beside reframe.py.')
core=load_pickcut()

W,H=1080,1920
LEFT,WIDTH=66,930           # the column that phone apps leave clear: x 66 to 996
TOP,ROOM=334,980            # pictures live between the progress bar and the captions
GAP,EDGE=28,5               # space between the two views, thickness of the inset's frame
TEXT_MID,TEXT_MAX=1474,74   # middle of the caption block, largest caption size
MIN_FOCUS,MIN_DETAIL=(270,100),(64,24)   # source pixels; below this there is nothing left to enlarge
GREEN,WHITE='0xb8fa61','0xf6f6ee'

# ---------------------------------------------------------------- the recording

def probe(src):
    """Displayed size of the picture."""
    s=json.loads(core.run(['ffprobe','-v','error','-protocol_whitelist','file','-select_streams','v:0','-show_entries',
        'stream=width,height,sample_aspect_ratio:stream_side_data=rotation','-of','json',src]))['streams'][0]
    w,h=s['width'],s['height']
    def ratio(text):
        a,b=re.split('[:/]',text) if re.fullmatch(r'\d+[:/]\d+',text or '') else (0,1)
        return int(a)/int(b) if int(b) else 0
    if not .99<(ratio(s.get('sample_aspect_ratio')) or 1)<1.01:
        raise ValueError('This recording has non-square pixels. Convert it to square pixels first.')
    if any(abs(int(x.get('rotation',0)))%180==90 for x in s.get('side_data_list',[])): w,h=h,w
    return w,h

# ---------------------------------------------------------------- the layout

class Misfit(ValueError):
    pass

def pixels(rect,w,h):
    x,y=round(rect[0]*w),round(rect[1]*h)
    return x,y,min(w,round((rect[0]+rect[2])*w))-x,min(h,round((rect[1]+rect[3])*h))-y

def place(w,h,focus,detail):
    """Pixel geometry for one shot. Raises Misfit naming the key that doesn't fit."""
    for key,rect,least in (('focus',focus,MIN_FOCUS),('detail',detail,MIN_DETAIL)):
        if rect and any(size<need for size,need in zip(pixels(rect,w,h)[2:],least)): raise Misfit('small '+key)
    ordinary=min(W/w,970/h)                       # Pickcut's portrait scale
    crop=pixels(focus,w,h) if focus else (0,0,w,h)
    wide,tall=W,round(W*crop[3]/crop[2])
    if tall>ROOM:
        if focus or detail: raise Misfit('tall')
        wide,tall=round(ROOM*w/h),ROOM             # a plain edit of a tall recording: show all of it
    plan={'crop':crop,'view':[(W-wide)//2,TOP+(ROOM-tall)//2,wide,tall],'inset':None}
    if detail:
        cut=pixels(detail,w,h)
        space=ROOM-tall-GAP-2*EDGE
        zoom=min((WIDTH-2*EDGE)/cut[2],space/cut[3])
        if zoom<=ordinary: raise Misfit('big')
        iw,ih=min(WIDTH-2*EDGE,round(cut[2]*zoom)),min(space,round(cut[3]*zoom))
        top=TOP+(ROOM-tall-GAP-2*EDGE-ih)//2
        above=2*cut[1]+cut[3]<2*crop[1]+crop[3]
        plan['view'][1]=top+(ih+2*EDGE+GAP if above else 0)
        plan.update(cut=cut,gain=zoom/ordinary,
                    inset=[LEFT+(WIDTH-iw)//2,top+EDGE+(0 if above else tall+GAP),iw,ih])
    return plan

def layout(row,w,h,name):
    """Check both rectangles, then place them, or say which number to change and to what."""
    rect={k:row[k] for k in ('focus','detail') if k in row}
    for key,r in rect.items():
        if not isinstance(r,(list,tuple)) or len(r)!=4 or any(type(v) not in (int,float) for v in r) or any(v!=v for v in r):
            raise ValueError(f'{name}: "{key}" must be four plain numbers, [x, y, w, h]. Remove the key if the shot doesn\'t need it.')
        for v,label in zip(r,'xywh'):
            if not 0<=v<=1: raise ValueError(f'{name}: "{key}" {label} is {f"{v:.6g}" if abs(v)<1e9 else "far too large"}. Use fractions of the picture, from 0 to 1.')
        for at,size,a,b in ((0,2,'x','w'),(1,3,'y','h')):
            if r[at]+r[size]>1+1e-9:
                raise ValueError(f'{name}: "{key}" runs outside the picture ({a} + {b} = {r[at]+r[size]:.4g}). '
                                 f'With {a} {r[at]:g}, the largest {b} is {math.floor((1-r[at])*1000+1e-6)/1000:g}.')
    focus,detail=rect.get('focus'),rect.get('detail')
    try: return place(w,h,focus,detail)
    except Misfit as e: why=str(e)

    def largest(key,i,other=True):
        """Try the number in steps of 0.001 downward until the whole shot fits."""
        for step in range(int(rect[key][i]*1000),0,-1):
            r=list(rect[key]); r[i]=step/1000
            trial={**(rect if other else {}),key:r}
            with contextlib.suppress(Misfit):
                place(w,h,trial.get('focus'),trial.get('detail'))
                return f'{step/1000:g}'
    if why.startswith('small'):
        key=why.split()[1]
        need,r=(MIN_FOCUS if key=='focus' else MIN_DETAIL),rect[key]
        have=pixels(r,w,h)
        raise ValueError(f'{name}: "{key}" covers {have[2]} x {have[3]} source pixels, too few to enlarge. Use at least '
                         f'{need[0]} x {need[1]}: w {math.ceil((need[0]+1)/w*1000)/1000:g} and h {math.ceil((need[1]+1)/h*1000)/1000:g} or more.')
    if why=='tall':
        if not focus: raise ValueError(f'{name}: the whole picture is too tall to fill the width and leave room for "detail". Add a "focus" around the action.')
        both=largest('focus',3) if detail else None
        value=both or largest('focus',3,False)
        raise ValueError(f'{name}: "focus" is too tall to fill the width. With w {focus[2]:g}, the largest h that fits'
                         f'{" with this detail" if both else ""} is {value} (now {focus[3]:g}).')
    tips=[f'"{k}" {"xywh"[i]} {v} (now {rect[k][i]:g})' for k,i in (('detail',2),('detail',3),('focus',3)) if k in rect and (v:=largest(k,i))]
    raise ValueError(f'{name}: "detail" is too large to come out bigger than in the ordinary portrait render. '
                     +('The largest value that fits, changing one number: '+', or '.join(tips)+'.' if tips else 'Use a smaller "detail" and a flatter "focus".'))

# ---------------------------------------------------------------- text

def widths(tmp,texts):
    """Width of each text at size 100, measured by the same drawtext that will draw it."""
    chain=[]
    for i,text in enumerate(texts):
        (tmp/f'w{i}.txt').write_text(text,encoding='utf8')
        chain.append(f'drawtext=fontfile=type.ttf:textfile=w{i}.txt:expansion=none:fontsize=100:x=print(text_w+{i}*100000\\,16)')
    r=subprocess.run(['ffmpeg','-hide_banner','-nostdin','-v','error','-f','lavfi','-i','color=s=64x64','-frames:v','1','-vf',','.join(chain),'-f','null','-'],
                     cwd=tmp,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    found={int(float(v)//100000):float(v)%100000 for v in re.findall(rb'\] (\d+\.\d+)',r.stderr)}
    if r.returncode or len(found)!=len(texts): raise ValueError('Could not measure the captions: '+r.stderr.decode('utf8','replace')[-400:])
    return [found[i] for i in range(len(texts))]

def titles(tmp,i,rows,brand):
    """Brand row, progress bar and caption, where Pickcut's portrait mode puts them."""
    lines=core.wrap(rows[i].get('line',''))
    size,*spans=[max(1,v) for v in widths(tmp,[brand or '.']+lines)]
    out=[f'drawbox=x=66:y=218:w=28:h=28:color={GREEN}:t=fill',
         core.draw(tmp,'brand',brand,214,min(35,int(72000/size)),'0xf5f5ed',114),
         core.draw(tmp,'idx',f'{i+1:02d} / {len(rows):02d}',214,35,GREEN,'w-text_w-84'),
         f'drawbox=x=66:y=298:w={WIDTH}:h=5:color=0x303838:t=fill',
         f'drawbox=x=66:y=298:w={round(WIDTH*(i+1)/len(rows))}:h=5:color={GREEN}:t=fill']
    if lines:
        size=min([TEXT_MAX]+[int((WIDTH-8)*100/v) for v in spans])   # one size for the whole caption
        pitch,cap=round(size*1.11),round(size*.72)
        base=TEXT_MID+cap-((len(lines)-1)*pitch+cap)//2
        out+=[core.draw(tmp,k,line,f'{base+k*pitch}-ascent',size,GREEN if i==len(rows)-1 else WHITE,f'{LEFT}+({WIDTH}-text_w)/2')
              for k,line in enumerate(lines)]
    return ','.join(out)

# ---------------------------------------------------------------- render

def graph(ticks,plan,text):
    """One resampled stream, split into backdrop, action and inset, so all three share a clock."""
    def view(cut,size): return 'crop={2}:{3}:{0}:{1}:exact=1'.format(*cut)+f',scale={size[2]}:{size[3]}:flags=lanczos,setsar=1'
    g=f'{ticks},scale=iw:ih:out_range=tv,format=yuv444p,split={3 if plan["inset"] else 2}[base][act]'+('[det]' if plan['inset'] else '')
    g+=(';[base]scale=180:320:force_original_aspect_ratio=increase,crop=180:320,boxblur=14:2,eq=brightness=-0.14:saturation=0.72,'
        f'scale={W}:{H},setsar=1,drawbox=color=0x080e14@0.74:t=fill[bg]')
    g+=f';[act]{view(plan["crop"],plan["view"])}[a];[bg][a]overlay={plan["view"][0]}:{plan["view"][1]}:format=yuv444:shortest=1'
    if plan['inset']:
        x,y,w,h=plan['inset']
        g+=(f'[one];[det]{view(plan["cut"],plan["inset"])},pad={w+2*EDGE}:{h+2*EDGE}:{EDGE}:{EDGE}:color={GREEN}[d];'
            f'[one][d]overlay={x-EDGE}:{y-EDGE}:format=yuv444:shortest=1')
    return g+','+text+',format=yuv420p'

def prepare(source,plan):
    src,dur,token=core.inspect(source)
    rows,_=core.validate(plan,dur,token)
    w,h=probe(src)
    return src,rows,[layout(r,w,h,f'Shot {i+1}') for i,r in enumerate(rows)],core.clock(src,rows)

def check_brand(brand):
    if not brand.isascii() or not brand.isprintable() or len(brand)>26: raise ValueError('Use a short plain label.')

def new_file(path,kinds):
    path=Path(path).resolve()
    if path.suffix.lower() not in kinds or path.exists(): raise ValueError(f'Choose a new {kinds[0]} file.')
    return path

def publish(made,output):
    with made.open('rb') as f, output.open('xb') as g: shutil.copyfileobj(f,g)

def render(source,plan,output,brand='PICKCUT'):
    output=new_file(output,('.mp4',))
    check_brand(brand)
    src,rows,plans,clocks=prepare(source,plan)
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as d:
        tmp=Path(d)
        core.font(tmp)
        for i,(p,(seek,n,ticks)) in enumerate(zip(plans,clocks)):
            core.run(core.pre(src,seek)+['-filter_threads','2','-vf',graph(ticks,p,titles(tmp,i,rows,brand)),'-frames:v',n,'-c:v','libx264','-crf','17',
                     '-threads','4','-preset','veryfast','-pix_fmt','yuv420p',f'shot{i:02}.mp4'],tmp)
        (tmp/'list.txt').write_text(''.join(f"file 'shot{i:02}.mp4'\nduration {n/30:.6f}\n" for i,(_,n,_) in enumerate(clocks)),encoding='ascii')
        core.run(['ffmpeg','-nostdin','-v','error','-f','concat','-safe','1','-i','list.txt','-map','0:v:0','-c','copy','-movflags','+faststart','movie.mp4'],tmp)
        total=sum(n for _,n,_ in clocks)
        times=packet_times(tmp/'movie.mp4')
        if len(times)!=total or any(abs(t-k/30)>.001 for k,t in enumerate(times)):
            raise ValueError(f'Expected {total} evenly spaced frames and got {len(times)}. Does a cut run past the last picture?')
        publish(tmp/'movie.mp4',output)
    at=0
    for i,(p,(_,n,_)) in enumerate(zip(plans,clocks)):
        print(f'Shot {i+1}: output frames {at} to {at+n-1}'+(f', detail {p["gain"]:.1f}x its size in the ordinary render' if p['inset'] else ''))
        at+=n
    print(output,f'{total/30:.2f}s',total,'frames, silent')
    return total

def packet_times(path):
    return sorted(float(v) for v in core.run(['ffprobe','-v','error','-select_streams','v:0','-show_entries','packet=pts_time','-of','csv=p=0',path]).decode().replace(',',' ').split())

# ---------------------------------------------------------------- preview sheet

SHEET,PAD,LABEL=2400,36,58
TALL=(700,1244)             # the two portrait renders
SMALL=(351,624)             # first and last frame
WIDE=(872,490)              # the source

def stills(video,frames,tmp,name,size):
    """Save the numbered frames of a video as PNGs, in one pass."""
    pick='+'.join(f'eq(n,{n})' for n in sorted(set(frames)))
    core.run(core.pre(video)+['-filter_threads','2','-vf',f"select='{pick}',scale={size[0]}:{size[1]}:flags=area",'-fps_mode','passthrough',f'{name}%03d.png'],tmp)
    return {n:f'{name}{k+1:03}.png' for k,n in enumerate(sorted(set(frames)))}

def same_moment(src,ordinary,w,h,marks,tmp):
    """Find the frame of the ordinary render that shows the same source frame, by looking at the picture,
    so the comparison never rests on the two renders agreeing about time."""
    scale=min(W/w,970/h)
    fw,fh=(int(v*scale)//2*2 for v in (w,h))
    thumb='scale=160:90:flags=area,format=gray'
    spans=[range(max(0,out-i-2),out+i+3) for i,(_,_,_,out) in enumerate(marks)]
    raw=core.run(core.pre(ordinary)+['-vf',"select='"+'+'.join(f'between(n,{s[0]},{s[-1]})' for s in spans)+f"',crop={fw}:{fh}:{(W-fw)//2}:{846-fh//2},{thumb}",'-fps_mode','passthrough','-f','rawvideo','-'])
    pictures=dict(zip(sorted(set().union(*spans)),(raw[k:k+14400] for k in range(0,len(raw),14400))))
    found=[]
    for (seek,ticks,k,out),span in zip(marks,spans):
        want=core.run(core.pre(src,seek)+['-vf',f'{ticks},select=eq(n\\,{k}),{thumb}','-frames:v','1','-f','rawvideo','-'])
        found.append(min((n for n in span if n in pictures),key=lambda n:(sum(abs(a-b) for a,b in zip(want,pictures[n])),abs(n-out))))
    return found

def preview(source,plan,sheet,brand='PICKCUT',clip=None):
    sheet=new_file(sheet,('.jpg','.jpeg'))
    check_brand(brand)
    src,rows,plans,clocks=prepare(source,plan)
    w,h=probe(src)
    sheet.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=sheet.parent) as d:
        tmp=Path(d)
        core.font(tmp)
        with contextlib.redirect_stdout(io.StringIO()):
            core.render(src,plan,tmp/'ordinary.mp4','portrait',brand)
            if not clip: render(src,plan,tmp/'reframed.mp4',brand)
        clip=Path(clip).resolve(strict=True) if clip else tmp/'reframed.mp4'
        if len(packet_times(clip))!=sum(n for _,n,_ in clocks): raise ValueError('That clip is not a render of this edit.')
        firsts=[sum(n for _,n,_ in clocks[:i]) for i in range(len(rows))]
        marks=[(seek,ticks,n//2,at+n//2) for (seek,n,ticks),at in zip(clocks,firsts)]
        match=same_moment(src,tmp/'ordinary.mp4',w,h,marks,tmp)
        old=stills(tmp/'ordinary.mp4',match,tmp,'old',TALL)
        new=stills(clip,[m[3] for m in marks],tmp,'new',TALL)
        ends=stills(clip,[v for (_,n,_),at in zip(clocks,firsts) for v in (at,at+n-1)],tmp,'end',SMALL)
        fit=min(WIDE[0]/w,WIDE[1]/h)
        sw,sh=round(w*fit),round(h*fit)
        x1,x2,x3=PAD,PAD+WIDE[0]+28,SHEET-PAD-TALL[0]
        y1=200; y2=y1+TALL[1]-SMALL[1]; right=PAD+WIDE[0]-SMALL[0]
        for i,(row,p,(seek,n,_),(_,ticks,k,out)) in enumerate(zip(rows,plans,clocks,marks)):
            boxes=''.join(f',drawbox=x={round(c[0]*fit)}:y={round(c[1]*fit)}:w={round(c[2]*fit)}:h={round(c[3]*fit)}:color={colour}:t=6'
                          for c,colour in ((p['crop'] if 'focus' in row else None,'white'),(p.get('cut'),GREEN)) if c)
            core.run(core.pre(src,seek)+['-vf',f'{ticks},select=eq(n\\,{k}),scale={sw}:{sh}:flags=area,format=gbrp{boxes},format=rgb24','-frames:v','1',f'source{i:03}.png'],tmp)
            at=firsts[i]
            labels=[(f'Cut {i+1}:  {row["start"]:.3f} to {row["end"]:.3f} s',x1,24,64,WHITE),
                    (f'Source  {row["start"]+k/30:.2f} s',x1,y1-LABEL-8,50,WHITE),
                    ('Ordinary portrait',x2,y1-LABEL-8,50,WHITE),('Reframed',x3,y1-LABEL-8,50,GREEN),
                    (f'First  #{at}',x1,y2-LABEL-8,50,WHITE),(f'Last  #{at+n-1}',right,y2-LABEL-8,50,WHITE)]
            labels+=[(text,x,y1+sh+12,36,c) for text,x,c,on in (('white: focus',x1,WHITE,'focus' in row),('green: detail',x1+270,GREEN,p['inset'])) if on]
            g=';'.join(f'[{a}][{b}:v]overlay={x}:{y}:format=gbrp[{o}]' for a,b,x,y,o in
                       (('0:v',1,x1,y1,'a'),('a',2,x2,y1,'b'),('b',3,x3,y1,'c'),('c',4,x1,y2,'d'),('d',5,right,y2,'e')))
            g+=';[e]'+','.join(core.draw(tmp,f'l{j}',*label[:1],label[2],label[3],label[4],label[1]) for j,label in enumerate(labels))
            files=[f'source{i:03}.png',old[match[i]],new[out],ends[at],ends[at+n-1]]
            core.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i',f'color=0x141a1e:s={SHEET}x{y1+TALL[1]+PAD+20},format=gbrp']
                     +[v for f in files for v in ('-i',f)]+['-filter_complex',g,'-frames:v','1',f'row{i:03}.png'],tmp)
        stack=['-vf','format=yuvj444p'] if len(rows)==1 else ['-filter_complex',f'vstack=inputs={len(rows)},format=yuvj444p']
        core.run(['ffmpeg','-nostdin','-v','error']+[v for i in range(len(rows)) for v in ('-i',f'row{i:03}.png')]+stack+['-frames:v','1','-q:v','3','sheet.jpg'],tmp)
        publish(tmp/'sheet.jpg',sheet)
    for i,(m,mark) in enumerate(zip(match,marks)):
        print(f'Cut {i+1}: middle is output frame {mark[3]}; the ordinary render shows that moment in its frame {m}')
    print(sheet,len(rows),'cuts')
    return match

def main():
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    sub=p.add_subparsers(dest='mode',required=True)
    for mode,out,text in (('render','output','write the reframed clip, 1080 x 1920 at 30 fps, silent'),
                          ('preview','sheet','write a JPG comparing source, ordinary render and reframed clip')):
        c=sub.add_parser(mode,help=text)
        c.add_argument('source',type=Path)
        c.add_argument('plan',type=Path)
        c.add_argument(out,type=Path)
        c.add_argument('--brand',default='PICKCUT')
        if mode=='preview': c.add_argument('--clip',type=Path,help='take the frames from this finished render instead of making a temporary one')
    a=p.parse_args()
    if a.plan.stat().st_size>100000: raise ValueError('Edit too big')
    plan=json.loads(a.plan.read_text(encoding='utf-8-sig'))
    if a.mode=='render': render(a.source,plan,a.output,a.brand)
    else: preview(a.source,plan,a.sheet,a.brand,a.clip)

if __name__=='__main__':
    try: main()
    except (ValueError,OSError,KeyError,IndexError,TypeError,OverflowError) as exc:
        sys.exit('Reframe: '+str(exc))
