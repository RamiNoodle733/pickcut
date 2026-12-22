# Pickcut

Keep the gameplay on screen and **zoom in on the score** the instant it changes. Make a vertical clip from a screen recording with Codex, Claude Code or a small JSON file.

Give your coding assistant [this guide](START.md) and a local recording. Paste the line below with the file attached or named in your project.

> Use https://github.com/RamiNoodle733/pickcut/blob/main/START.md to cut the closest finish from this recording. Give me a moment to guess who won, then zoom in on the score. Return a vertical MP4.

The assistant chooses the timing and framing. The guide works locally with Python, FFmpeg, ffprobe and an agent that can inspect frames. It produces a silent clip and a frame sheet.

![A counting game and its vertical edit play side by side. Watch the timer turn into a close-up of the correct answer.](example/demo.gif)

**[Download Pickcut](https://github.com/RamiNoodle733/pickcut/releases/latest/download/pickcut-for-agents.zip)** · [See the prompt in action](PLAYBOOK.md) · [Get the finished MP4](example/Answer.mp4)

**New in 0.2.0:** pause on a frame and draw the boxes yourself in a page on your own computer. No AI assistant, CSV or coordinates needed. [Read how](DESKTOP.md) · [Download the desktop ZIP](https://github.com/RamiNoodle733/pickcut/releases/latest/download/pickcut-desktop.zip)

## Try it in ten seconds of footage

1. Extract the ZIP. You'll need Python 3.10+, FFmpeg with `drawtext` and `libx264`, and ffprobe on your PATH. No pip packages required.
2. Open the extracted folder in a coding assistant that can run commands and inspect images.
3. Paste this in. For your own recording, change the filename and tell it which moment matters.

```text
Read pickcut/SKILL.md. Work on "example/Counting recording.mp4".
Find the moment the player learns whether they guessed correctly.
Show me the frame that proves it and explain which number is which.
Make a ten-second vertical clip. Let me guess before you reveal the answer.
Keep the game visible and enlarge the part of the screen that proves the result.
Use the original frame at the same instant for each close-up.
Export a new silent MP4, editable cuts.json and a before/after image
in a fresh folder. Check the exported frames around the reveal.
If you can't read the result, say so. Leave the original alone. Don't post anything.
```

## Recreate the edit without an AI assistant

From the folder containing `example` and `pickcut`, run

```sh
python -B pickcut/scripts/reframe.py render "example/Counting recording.mp4" "example/cuts counting.json" "replay.mp4" --brand "A2-OZOLL"
```

If the renderer can't find a font, set the `PICKCUT_FONT` environment variable to the path of a bold .ttf file. Use a fresh output filename on each run.

## How it works

The [agent instructions](pickcut/SKILL.md) walk through a sheet of sampled frames, a closer look at one interval and a visual check of the export. The agent chooses the moment and the crops. FFmpeg makes both views from the same source frames.

In the [example edit](example/cuts%20counting.json), `focus` keeps the puzzle visible. At 15.167 seconds in the [recording](example/Counting%20recording.mp4), `detail` switches from the timer to the answer. Both rectangles use fractions of the full frame in the order `[left, top, width, height]`. Tweak either box and rerun the command above. [Compare the frames](example/Comparison.jpg).

- The portrait export is a **silent 1080 × 1920 MP4 at 30 fps**. Each edit supports up to 24 shots and 90 seconds.
- A start or an end in `cuts.json` means the nearest frame of the recording, and halfway between two frames means the later one. A shot stops before its end frame.
- The boxes stand still during a shot, and a very small score comes out large but soft. [More limits](DESKTOP.md#limits).
- Sampled frames can miss a quick change. Check the export around the reveal. The scripts make no model calls. Your assistant may send frames to its provider, so choose recordings accordingly.
- For a folder of recordings, `python -B pickcut/scripts/library.py ingest "raw" "library"` caches frame sheets for reuse.

## Tests

```sh
python -B pickcut/scripts/test_pickcut.py
python -B pickcut/scripts/test_frames.py
```

The second one makes numbered recordings and checks which frame every shot opens on. It takes about three minutes.

Made by [Rami Abdelrazzaq](https://github.com/RamiNoodle733) · A2-OZOLL
