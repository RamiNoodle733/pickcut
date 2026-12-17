"""Inspect one short interval as twelve consecutive, time-labelled samples."""
import argparse
from pathlib import Path
import tempfile
from pickcut import font, inspect, pre, run


def zoom(source, start, end, output):
    src, duration, token = inspect(source)
    if not (0 <= start < end <= duration and 0.5 <= end - start <= 30):
        raise ValueError(f"Choose 0.5–30 seconds inside 0–{duration:g}.")
    if output.suffix.lower() not in ('.jpg', '.jpeg') or output.exists():
        raise ValueError('Choose a new .jpg path.')
    # Seeking resets local timestamps. Label samples on the source clock.
    # Labels are sampling targets, rounded to source frames by the decoder.
    step = (end-start)/12
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        font(tmp)
        filters = (
            f"fps={1/step:.10f}:start_time=0:round=up,"
            "scale=400:224:force_original_aspect_ratio=decrease,"
            "pad=400:256:(ow-iw)/2:(224-ih)/2:color=0x101114,setsar=1,"
            f"settb=AVTB,setpts=PTS+{start:.8f}/TB,"
            r"drawtext=fontfile=type.ttf:fontsize=17:fontcolor=0xc2ff75:x=9:y=230:text='%{pts\:hms}',"
            "tile=3x4:padding=3:color=0x38383e"
        )
        run([*pre(src, f'{start:.8f}'),'-vf',filters,'-frames:v','1','-q:v','2',tmp/'zoom.jpg'], tmp)
        image = (tmp/'zoom.jpg').read_bytes()
        output.parent.mkdir(parents=True,exist_ok=True)
        with output.open('xb') as f:
            f.write(image)
    print(f'{token} | {start:.3f} to {end:.3f}s | sample spacing {step:.4f}s | {output}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('start',type=float)
    parser.add_argument('end',type=float)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    try:
        zoom(args.source,args.start,args.end,args.output)
    except (ValueError,OSError) as exc:
        parser.error(str(exc))
