#!/usr/bin/env python3
"""
video_splitter.py - split one long video into a numbered, titled playlist of
separate video files on your own computer, each with its own transcript.

Input : a YouTube URL (downloaded with yt-dlp) OR a local video file
Split : (1) your timestamps file   (2) the video's own YouTube chapters
        (3) equal-length parts via --every MINUTES
Output: <out>/
          01 - Title.mp4 / 01 - Title.txt   (video + transcript per part)
          playlist.m3u                      (open in VLC and similar players)
          index.md                          (sequence, titles, times, transcripts)

Requirements: Python 3.8+, ffmpeg (and ffprobe) on PATH, and yt-dlp for URLs
    pip install yt-dlp          # macOS: brew install ffmpeg | Ubuntu: apt install ffmpeg

Examples
    python video_splitter.py "https://youtu.be/XXXXXXXXXXX"
    python video_splitter.py "https://youtu.be/XXXXXXXXXXX" --timestamps chapters.txt
    python video_splitter.py lecture.mp4 --every 10 --subs lecture.en.vtt
    python video_splitter.py "https://youtu.be/XXXXXXXXXXX" --accurate

timestamps file format (one per line; this is what the web tool's
"Copy chapter timestamps" button produces):
    0:00 Introduction
    4:35 Setting up the tools
    1:02:10 Wrap-up
"""
import argparse, glob, json, os, re, shutil, subprocess, sys
from pathlib import Path


def die(msg):
    sys.exit("Error: " + msg)


def need(tool, hint=""):
    if not shutil.which(tool):
        die(f"'{tool}' was not found on PATH. {hint}")


def to_sec(ts):
    parts = [float(p) for p in ts.replace(",", ".").split(":")]
    s = 0.0
    for p in parts:
        s = s * 60 + p
    return s


def to_ts(sec):
    sec = int(round(sec))
    h, m, s = sec // 3600, sec % 3600 // 60, sec % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def safe(name, limit=80):
    name = re.sub(r'[\\/:*?"<>|\r\n\t]+', " ", name)
    name = re.sub(r"\s+", " ", name).strip(" .")
    return (name or "Untitled")[:limit].strip()


def run(cmd, quiet=False, check=True):
    r = subprocess.run(cmd, stdout=subprocess.DEVNULL if quiet else None,
                       stderr=subprocess.DEVNULL if quiet else None)
    if r.returncode and check:
        die("command failed: " + " ".join(map(str, cmd[:4])) + " ...")
    return r.returncode


# ---------- getting the video ----------
def fetch(url, work, lang):
    need("yt-dlp", "Install it with: pip install yt-dlp")
    work.mkdir(parents=True, exist_ok=True)
    print("Downloading video and captions ...")
    run(["yt-dlp",
         "-f", "bv*[vcodec^=avc1]+ba[ext=m4a]/b[ext=mp4]/bv*+ba/b",
         "--merge-output-format", "mp4",
         "--write-subs", "--write-auto-subs", "--sub-langs", f"{lang}.*,{lang}",
         "--sub-format", "vtt", "--convert-subs", "vtt",
         "--write-info-json", "-o", str(work / "source.%(ext)s"), url])
    video = work / "source.mp4"
    if not video.exists():
        found = [p for p in work.glob("source.*")
                 if p.suffix in (".mp4", ".mkv", ".webm")]
        if not found:
            die("download finished but no video file was found")
        video = found[0]
    info = {}
    ij = work / "source.info.json"
    if ij.exists():
        info = json.loads(ij.read_text(encoding="utf-8"))
    subs = sorted(glob.glob(str(work / "source*.vtt")))
    return video, info, (Path(subs[0]) if subs else None)


def duration_of(video):
    need("ffprobe", "It ships with ffmpeg.")
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(video)]).decode().strip()
    return float(out)


# ---------- deciding the parts ----------
def from_timestamps(path, total):
    marks = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*\[?(\d+(?::\d{1,2}){1,2})\]?\s*[-–:]?\s*(.+?)\s*$", line)
        if m:
            marks.append((to_sec(m.group(1)), m.group(2)))
    if not marks:
        die("no 'M:SS Title' lines found in " + str(path))
    marks.sort()
    if marks[0][0] > 1:
        marks.insert(0, (0.0, "Introduction"))
    return finish(marks, total)


def from_chapters(chapters, total):
    return finish([(c["start_time"], c["title"]) for c in chapters], total)


def from_every(minutes, total):
    step, marks, t, i = minutes * 60, [], 0.0, 1
    while t < total - 5:
        marks.append((t, f"Part {i}"))
        t += step
        i += 1
    return finish(marks, total)


def finish(marks, total):
    parts = []
    for i, (start, title) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else total
        parts.append({"start": start, "end": end, "title": title})
    return parts


# ---------- transcripts ----------
def parse_vtt(path):
    cues, start, buf, last = [], None, [], ""
    time_re = re.compile(r"((?:\d+:)?\d+:\d+[.,]\d+)\s*-->\s*((?:\d+:)?\d+:\d+[.,]\d+)")

    def flush():
        nonlocal buf, last
        if start is None:
            return
        for line in buf:
            line = re.sub(r"<[^>]+>", "", line).strip()
            if line and line != last:
                cues.append((start, line))
                last = line
        buf = []

    for line in Path(path).read_text(encoding="utf-8", errors="ignore").splitlines():
        m = time_re.search(line)
        if m:
            flush()
            start = to_sec(m.group(1))
        elif start is not None and line.strip() and not line.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")):
            buf.append(line)
    flush()
    return cues


def transcript_for(cues, a, b):
    return " ".join(t for s, t in cues if a <= s < b)


# ---------- cutting ----------
def cut(video, start, end, out, accurate):
    base = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{start:.3f}", "-i", str(video), "-t", f"{end - start:.3f}"]
    enc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart"]
    if accurate:
        run(base + enc + [str(out)])
        return
    # fast stream copy; if the source codecs don't fit in MP4, re-encode to MP4
    if run(base + ["-c", "copy", "-avoid_negative_ts", "make_zero", str(out)], check=False):
        print("   (re-encoding this part to make a valid MP4)")
        run(base + enc + [str(out)])


def main():
    for stream in (sys.stdout, sys.stderr):  # avoid Windows console encoding crashes
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description="Split a video into a playlist of files.")
    ap.add_argument("source", help="YouTube URL or path to a local video file")
    ap.add_argument("-o", "--out", help="output folder name (default: named after the video)")
    ap.add_argument("-t", "--timestamps", help="text file with 'M:SS Title' lines")
    ap.add_argument("--every", type=float, help="split into equal parts of N minutes")
    ap.add_argument("--subs", help="existing .vtt captions (for local files)")
    ap.add_argument("--lang", default="en", help="caption language for YouTube (default en)")
    ap.add_argument("--accurate", action="store_true",
                    help="re-encode for frame-accurate cuts (slower; default is fast stream copy "
                         "which cuts at the nearest keyframe)")
    ap.add_argument("--keep-source", action="store_true", help="keep the full downloaded video")
    a = ap.parse_args()

    need("ffmpeg", "Install ffmpeg from https://ffmpeg.org")
    if a.out:
        name = a.out
    elif Path(a.source).is_file():
        name = Path(a.source).stem
    else:
        need("yt-dlp", "Install it with: pip install yt-dlp")
        raw = subprocess.run(
            ["yt-dlp", "--no-playlist", "--encoding", "utf-8", "--print", "title", a.source],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"}).stdout
        name = raw.decode("utf-8", errors="replace").strip().splitlines()[0] if raw.strip() else "video"
    out = Path(safe(name) or "playlist_output")
    out.mkdir(parents=True, exist_ok=True)
    print("Output folder:", out.resolve())

    info, subs = {}, Path(a.subs) if a.subs else None
    if Path(a.source).is_file():
        video, downloaded = Path(a.source), False
    else:
        video, info, auto_subs = fetch(a.source, out / "_source", a.lang)
        subs = subs or auto_subs
        downloaded = True

    total = float(info.get("duration") or duration_of(video))

    if a.timestamps:
        parts = from_timestamps(a.timestamps, total)
    elif a.every:
        parts = from_every(a.every, total)
    elif info.get("chapters"):
        parts = from_chapters(info["chapters"], total)
    else:
        die("no split rule: give --timestamps FILE, or --every MINUTES "
            "(this video has no YouTube chapters)")

    cues = parse_vtt(subs) if subs and Path(subs).exists() else []
    if not cues:
        print("Note: no captions found, transcripts will be skipped.")

    ext = ".mp4"  # parts are always saved as .mp4
    width = max(2, len(str(len(parts))))
    m3u, md = ["#EXTM3U"], [f"# Playlist ({len(parts)} parts)\n"]
    if info.get("webpage_url"):
        md.append(f"Source: {info['webpage_url']}\n")

    for i, p in enumerate(parts, 1):
        stem = f"{i:0{width}d} - {safe(p['title'])}"
        vfile = out / (stem + ext)
        print(f"[{i}/{len(parts)}] {stem}  ({to_ts(p['start'])} - {to_ts(p['end'])})")
        cut(video, p["start"], p["end"], vfile, a.accurate)

        text = transcript_for(cues, p["start"], p["end"]) if cues else ""
        if text:
            (out / (stem + ".txt")).write_text(
                f"{i}. {p['title']}\n{to_ts(p['start'])} - {to_ts(p['end'])}\n\n{text}\n",
                encoding="utf-8")

        m3u += [f"#EXTINF:{int(p['end'] - p['start'])},{i}. {p['title']}", vfile.name]
        md.append(f"## {i}. {p['title']}\n*{to_ts(p['start'])} - {to_ts(p['end'])}*"
                  f" · `{vfile.name}`\n\n{text}\n")

    (out / "playlist.m3u").write_text("\n".join(m3u) + "\n", encoding="utf-8")
    (out / "index.md").write_text("\n".join(md), encoding="utf-8")

    if downloaded and not a.keep_source:
        shutil.rmtree(out / "_source", ignore_errors=True)

    print(f"\nDone. {len(parts)} files saved in: {out.resolve()}")
    print("Open playlist.m3u in VLC (or any player) to play them in order.")


if __name__ == "__main__":
    main()
