# The biggest number on screen is wrong

By [Rami Abdelrazzaq](https://github.com/RamiNoodle733) · A2-OZOLL

![The score moves into a close-up while the whole puzzle stays visible.](example/demo.gif)

Watch the last four seconds of the Pickcut demo. The biggest number on the screen is 17. If you crop this recording down the middle for a phone, that's the number your viewer sees.

But 17 is the player's guess. The answer is 14, in a tiny blue box off to the right.

I built a little test for this after editing gameplay. In one of our Roblox games you drag a camel along a ruler to guess its length. First you need to see the other animal for scale. Then you want to see where the player stopped. Then you want to see the score.

That's three places to look in eight seconds.

The most useful change I made to my editing prompt was adding this sentence.

“Before you cut, show me the frame that proves what happened.”

Once the agent can point to that part of the frame, it can put a close-up above the action. The two views need to stay in sync. Show the score a fraction too early and you've given away the ending.

I put the whole setup in a folder called Pickcut. It includes the recording, the finished edit and the tools to make another one.

[Download the ZIP](https://github.com/RamiNoodle733/pickcut/releases/latest/download/pickcut-for-agents.zip) and extract it. Open the folder in Codex or Claude Code with Python 3.10+, FFmpeg and ffprobe available. Use an agent that can see images. Paste this in.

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

Then change the filename and tell it what you're trying to show. For a software demo, try “Keep the app visible and zoom in on the line that changes when the save finishes.”

The agent looks at sampled frames and chooses what to show. FFmpeg does the cutting on your computer. If the result flashes by too quickly, ask for a closer look at that second. You can change the saved cut times and rerender without asking a model to watch the footage again.

Use a recording you're comfortable showing your AI provider. The export is silent.

[See the exact cuts](example/cuts%20counting.json) · [Run it yourself](README.md)
