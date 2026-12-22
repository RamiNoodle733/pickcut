# Pickcut without an AI assistant

Draw the boxes yourself, on a page that runs on your own computer. You need Windows, Python 3.10 or newer, FFmpeg and ffprobe on PATH, and a recording that plays in your browser, such as an H.264 MP4. No CSV and no coordinates to type. The files are in [pickcut/scripts](pickcut/scripts). In the [desktop ZIP](https://github.com/RamiNoodle733/pickcut/releases/latest/download/pickcut-desktop.zip) they are in the main folder.

## Make the score readable on a phone

1. Double-click **Start.cmd** and choose the recording. It makes a folder beside it, with the same name and .pickcut at the end. Close the editor that opens, it has no boxes.
2. Open **Bridge.html** in your browser. Skip step 1, the curve there is an example. In step 2 choose frames.json from that folder, then open the recording.
3. Pause on the moment you want and press Mark this frame. The clip runs from 2 seconds before it to 4 seconds after it. Change either number if you like. Close to the start or the end of the recording the page also asks you to press Move the clip. Your frame stays marked.
4. In step 4 drag a box over the action and one over the score. The phone beside the picture shows the result. If an answer appears later in the clip, go to that frame, press the white button and drag a box over the answer alone.
5. Save cuts.json. Run **Render.cmd**, choose the same recording, then that file, and answer Yes to portrait.

For another clip from the same recording, mark the next frame. The boxes stay. If the last clip had an answer, press Remove beside Answer first.

To practise, use `Starter/Counting recording.mp4` with `Starter/Counting recording.pickcut/frames.json`. `Starter/cuts counting.json` is a finished edit of it. The footage is drawn and the numbers in `Starter/retention example.csv` are made up.

## See where new players leave a Roblox game

Open **First Five.html** in your browser. It runs alone and starts with an example curve. In Roblox Creator Hub, open your experience, then Analytics → Engagement → New user first session retention → More options → Download CSV. Use the unmodified total curve with 30-second buckets, in English. The highlighted drop describes a group of players. A recording only helps you look for a possible reason.

Bridge.html takes the same CSV. When you mark a moment, it chooses the part of the curve that holds it. After 5:00 or before the join the curve has no data, and the page says so.

## Which frame a cut opens on

A start or an end means the nearest frame of the recording, and halfway between two frames means the later one. A shot stops before its end frame, so shots that meet repeat nothing and skip nothing. At 30 frames a second, frame 10 is at 0.3333 and frame 11 at 0.3667:

```text
written in cuts.json   0.333   0.334   0.349   0.350   0.351   0.366   0.367
frame that opens       10      10      10      11      11      11      11
```

## Limits

- Tested on one Windows laptop and in Chrome, with drawn footage and made-up numbers. No real Roblox export or game recording has been through these pages.
- The boxes stand still. They do not follow something that moves.
- One answer per clip, and Bridge saves one clip at a time.
- Render.cmd and reframe.py use the boxes. library.py renders without them.
- Boxes need a recording the browser can play, with square pixels. An ordinary H.264 MP4 has both.
- An AVI file with reordered frames can still open a frame or two early. Such a file does not say when its frames are shown.
- A recording whose own clock starts late, which some MKV files have, can end its last clip on a still picture.
- A very small answer gets large but soft, because the recording has few pixels there.
- Above 60 frames a second, step 4 can show the frame after the one you marked. The saved times are those of the marked frame.
- All clips are silent.
