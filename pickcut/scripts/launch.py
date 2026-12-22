"""Windows file picker for Pickcut."""
import sys, webbrowser, json
from pathlib import Path
from tkinter import Tk, filedialog as dialog, messagebox as box
from pickcut import board,inspect,render

def boxed(plan):
    """Does a shot have a box drawn in Bridge, and is the renderer that uses it here?"""
    cuts=plan.get('cuts') if isinstance(plan,dict) else None
    return isinstance(cuts,list) and any(isinstance(c,dict) and ('focus' in c or 'detail' in c) for c in cuts) and Path(__file__).with_name('reframe.py').is_file()

def browse():
    source=dialog.askopenfilename(title="Choose your original recording",filetypes=[("Video","*.mp4 *.mov *.mkv *.webm *.m4v *.avi")])
    if not source:return
    if "render" not in sys.argv:
        dest=Path(source).with_suffix(".pickcut")
        sheet=dest/'frames.json'
        if not (dest/'edit.html').exists():
            board(source,dest)
        elif sheet.is_file() and json.loads(sheet.read_text(encoding='utf-8')).get('id')!=inspect(source)[2]:
            raise ValueError("The folder "+dest.name+" was made from another file of this name, for example before the recording was converted. Rename the recording or that folder, then start again.")
        webbrowser.open((dest/'edit.html').as_uri())
        return
    edits=dialog.askopenfilename(title="Choose your cut list",filetypes=[("Cut list","*.json")])
    if not edits:return
    if Path(edits).stat().st_size>100000:raise ValueError("Cut list too large.")
    plan=json.loads(Path(edits).read_text(encoding='utf-8-sig'))
    boxes=boxed(plan)
    portrait=box.askyesnocancel("Pickcut","Make a portrait video with captions?\n\nYes = 9:16 with text"+(" and the boxes you drew" if boxes else "")+". No = original frame without text.\nBoth are silent.")
    if portrait is None:return
    out=dialog.asksaveasfilename(title="Save a new video",initialfile=Path(source).stem+'-clip.mp4',defaultextension='.mp4',filetypes=[("Video","*.mp4")])
    if not out:return
    if portrait and boxes:
        import reframe
        reframe.render(source,plan,out)
    else:render(source,plan,out,'portrait' if portrait else 'source')
    box.showinfo("Pickcut","Saved\n"+out)
if __name__=='__main__':
    root=Tk()
    root.withdraw()
    try:browse()
    except (Exception,SystemExit) as e:box.showerror("Pickcut",str(e))
    finally:root.destroy()
