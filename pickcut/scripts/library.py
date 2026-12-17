"""Index any number of local recordings. Resume by source fingerprint. No network."""
from pathlib import Path
import argparse, json, os, sys, tempfile, time
from pickcut import board, inspect, render
FORMATS={'.mp4','.mov','.mkv','.webm','.avi','.m4v'}
def save(file,obj):
    tmp=file.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    tmp.replace(file)
def ingest(raw,root):
    root.mkdir(exist_ok=True,parents=True)
    index=root/'library.json'
    catalog=json.loads(index.read_text(encoding='utf8')) if index.exists() else {}
    errors=[]
    for src in sorted(raw.iterdir()):
        if (root/'STOP').exists(): break
        if not src.is_file() or src.is_symlink() or src.suffix.lower() not in FORMATS:continue
        try:
            src,duration,token=inspect(src)
            folder=root/token
            if not folder.exists():
                stat=src.stat()
                with tempfile.TemporaryDirectory(dir=root) as d:
                    tmp=Path(d)/'scratch'
                    board(src,tmp)
                    if (stat.st_size,stat.st_mtime_ns)!=(src.stat().st_size,src.stat().st_mtime_ns):
                        raise ValueError("Recording changed during scan. Retry once complete.")
                    tmp.rename(folder)
            spec=json.loads((folder/'frames.json').read_text(encoding='utf8'))
            if token!=spec['id'] or not (folder/'frames.jpg').is_file() or not (folder/'edit.html').is_file():
                raise ValueError('Incomplete sheet. Move its folder aside before retrying.')
            record={'name':src.name,'seconds':round(duration,3),'frames':len(spec['times']),'mtime':src.stat().st_mtime_ns}
            if catalog.get(token)!=record:
                catalog[token]=record
                save(index,catalog)
        except (OSError,ValueError,IndexError,KeyError) as e:
            errors.append([src.name,str(e)])
    if errors:save(root/'failures.json',errors)
    print(len(catalog),'recordings,',sum(s['frames'] for s in catalog.values()),'sampled frames,',round(sum(s['seconds'] for s in catalog.values()),1),'seconds,',len(errors),'errors')
    return len(errors)
def pending(root):
    data=json.loads((root/'library.json').read_text(encoding='utf8'))
    for token,info in data.items():
        folder=root/token
        if not any((folder/n).exists() for n in ('skip.txt','clip.mp4','hold.txt')):
            yield token,info
def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=["ingest","next","render"])
    cli.add_argument("raw",type=Path)
    cli.add_argument("output",type=Path)
    cli.add_argument("--brand",default="PICKCUT")
    args=cli.parse_args()
    root=args.output.resolve()
    raw=args.raw.resolve()
    if raw==root:cli.error("Select different input and output directories.")
    root.mkdir(exist_ok=True,parents=True)
    if (root/'STOP').exists(): print("Stopped by STOP file.");return
    if args.action=='next':
        for token,info in pending(root): print(token,info['name'],info['seconds'])
        return
    lock=root/'.busy'
    try:
        with lock.open('x') as f:f.write(str(os.getpid()))
    except FileExistsError:cli.error("Another run holds "+str(lock)+". If a previous process crashed, verify its PID is gone before removing that file.")
    try:
        if args.action=="ingest":return int(bool(ingest(raw,root)))
        failed=0
        for token,info in pending(root):
            if (root/'STOP').exists():break
            if len(token)!=16 or any(c not in '0123456789abcdef' for c in token):raise ValueError("Bad recording ID")
            folder=root/token
            edits=folder/'cuts.json'
            if not edits.exists():continue
            src=(raw/info['name']).resolve()
            try:
                if src.parent!=raw or edits.stat().st_size>100000 or folder.is_symlink():raise ValueError('Bad input.')
                plan=json.loads(edits.read_text(encoding='utf-8-sig'))
                if plan.get("id")!=token:raise ValueError('Different recording ID.')
                render(src,plan,folder/'clip.mp4','portrait',args.brand)
            except (ValueError,KeyError,OSError,TypeError) as e:
                failed+=1
                print(token,str(e),file=sys.stderr)
        return int(bool(failed))
    finally:lock.unlink(missing_ok=True)
if __name__=='__main__':sys.exit(main())
