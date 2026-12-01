# Video Splitter

Split one long YouTube video (or a local video file) into a **numbered playlist of separate MP4 files**, each with its own title and transcript. Everything is saved in a new folder on your computer.

```
My Video Title/
├── 01 - Introduction.mp4
├── 01 - Introduction.txt      <- transcript for part 1
├── 02 - Setting up.mp4
├── 02 - Setting up.txt
├── playlist.m3u               <- opens all parts in order (VLC etc.)
└── index.md                   <- sequence, titles, times, transcripts
```

---

## 1. Setup (one time)

You need three things: **Python**, **ffmpeg**, and **yt-dlp**.

### Windows

1. **Python 3.11 or newer**: download from https://www.python.org/downloads/.
   During install, tick **"Add python.exe to PATH"**.
2. Open **Command Prompt** and run:
   ```
   winget install Gyan.FFmpeg
   winget install DenoLand.Deno
   pip install yt-dlp
   ```
   - `ffmpeg` cuts the video.
   - `Deno` is the JavaScript runtime that yt-dlp needs for reliable YouTube downloads.
   - `yt-dlp` downloads the video and captions.
3. **Close Command Prompt and open a new one** (so Windows sees the new programs).
4. Check everything is installed:
   ```
   python --version
   ffmpeg -version
   yt-dlp --version
   ```
   Each command should print a version number.

> No winget? Download ffmpeg from https://www.gyan.dev/ffmpeg/builds/ (*release-essentials.zip*), extract to `C:\ffmpeg`, then add `C:\ffmpeg\bin` to your PATH (Start menu → "Edit the system environment variables" → Environment Variables → Path → Edit → New).

### macOS

```
brew install python ffmpeg deno
pip3 install yt-dlp
```

### Ubuntu / Debian Linux

```
sudo apt update
sudo apt install python3 python3-pip ffmpeg
pip3 install yt-dlp
```
(Install Deno from https://deno.com if yt-dlp warns about a JavaScript runtime.)

---

## 2. Set up your folder

1. Create a working folder, for example `F:\tutorials\Youtube Video`.
2. Save `video_splitter.py` inside it.
3. Open a terminal **in that folder**:
   - Windows: open the folder in File Explorer, click the address bar, type `cmd`, press Enter.
   - macOS: right-click the folder → *New Terminal at Folder*.

> On macOS/Linux use `python3` instead of `python` in the commands below.

---

## 3. Run it

### Option A: Use the video's own YouTube chapters (simplest)

```
python video_splitter.py "https://www.youtube.com/watch?v=VIDEO_ID"
```

This works only if the video has chapters on YouTube. If it doesn't, the script stops and tells you to choose Option B or C.

### Option B: Use your own titles and timestamps

1. Create a text file called `chapters.txt` in the same folder, one part per line:
   ```
   0:00 Introduction
   4:35 Setting up the tools
   12:10 First example
   1:02:10 Wrap-up
   ```
   (Tip: the companion web page's **Copy chapter timestamps** button produces exactly this format.)
2. Run:
   ```
   python video_splitter.py "https://www.youtube.com/watch?v=VIDEO_ID" --timestamps chapters.txt
   ```

### Option C: Equal-length parts

```
python video_splitter.py "https://www.youtube.com/watch?v=VIDEO_ID" --every 10
```
Creates 10-minute parts named "Part 1", "Part 2", and so on.

### A video file you already have

```
python video_splitter.py lecture.mp4 --timestamps chapters.txt
python video_splitter.py lecture.mp4 --every 15 --subs lecture.en.vtt
```
Add `--subs` with a `.vtt` caption file if you want transcripts.

You can remove `&t=98s` and similar extras from YouTube links; they aren't needed.

---

## 4. Options

| Option | What it does |
|---|---|
| `-t, --timestamps FILE` | Split using your `M:SS Title` file |
| `--every N` | Split into equal parts of N minutes |
| `-o, --out NAME` | Output folder name (default: the video's title) |
| `--accurate` | Frame-exact cuts (re-encodes; slower) |
| `--lang CODE` | Caption language, e.g. `hi`, `es` (default `en`) |
| `--subs FILE` | Use an existing `.vtt` caption file (local videos) |
| `--keep-source` | Keep the full downloaded video (deleted by default) |

**Split priority:** `--timestamps` → `--every` → the video's YouTube chapters.

---

## 5. About the output

- **Format:** always `.mp4` (H.264 video, AAC audio), playable on Windows, phones, TVs and VLC.
- **Speed vs accuracy:** by default the script copies the video without re-encoding, which is fast but cuts at the nearest keyframe, so a part may start a few seconds early or late. Use `--accurate` for exact cut points.
- If the downloaded video isn't in an MP4-compatible format, the script automatically re-encodes the parts to MP4 (slower, but you still get MP4).
- **Transcripts:** come from the video's captions (manual if available, otherwise YouTube's auto-generated). Videos without captions get no `.txt` files.
- **Playing the playlist:** double-click `playlist.m3u` or open it in VLC.

---

## 6. Troubleshooting

| Message | Fix |
|---|---|
| `'ffmpeg' was not found on PATH` | Install ffmpeg (step 1), then **open a new terminal window**. |
| `'yt-dlp' was not found` | Run `pip install yt-dlp`. |
| `No supported JavaScript runtime could be found` | Run `winget install DenoLand.Deno`, then open a new terminal. |
| `no split rule: give --timestamps FILE, or --every MINUTES` | The video has no YouTube chapters. Use Option B or C. |
| `no 'M:SS Title' lines found` | Check each line of `chapters.txt` starts with a time like `4:35`, followed by a title. |
| Download is low quality or fails | Update yt-dlp: `pip install -U yt-dlp`, and make sure Deno is installed. |
| Python 3.10 "deprecated" warning | Harmless, but you can upgrade to Python 3.11+. |
| No transcript `.txt` files | The video has no captions in that language. Try `--lang`, or accept video-only output. |

---

## Notes

Only download and split videos you own or have permission to use. Respect YouTube's Terms of Service and the creator's copyright.
