import re
import shutil
import tempfile
from pathlib import Path
from urllib.parse import urlparse

from flask import Flask, jsonify, request, send_file, send_from_directory
from yt_dlp import YoutubeDL

app = Flask(__name__)
BASE = Path(__file__).parent

# Hanya situs ini yang diterima, supaya server tidak bisa disuruh membuka alamat sembarangan
ALLOWED = ("youtube.com", "youtu.be", "tiktok.com", "instagram.com",
           "facebook.com", "fb.watch", "twitter.com", "x.com",
           "vimeo.com", "soundcloud.com")
VIDEO_Q = {"2160", "1440", "1080", "720", "480", "360"}
AUDIO_Q = {"320", "256", "192", "128"}


def valid_url(url):
    p = urlparse(url)
    host = (p.hostname or "").lower()
    return p.scheme in ("http", "https") and any(
        host == d or host.endswith("." + d) for d in ALLOWED)


def short_name(text):
    words = re.sub(r"#\S+", "", text)
    return "_".join(re.findall(r"[^\W_]+", words)[:3])[:30] or "klipo"


def custom_name(text):
    return re.sub(r"[^\w-]+", "_", text).strip("_")[:30]


def error(msg, code=400):
    msg = re.sub(r"\x1b\[[0-9;]*m", "", msg)
    if "not a bot" in msg:
        msg = ("YouTube sedang menolak server ini (cek anti-bot). "
               "Coba lagi nanti, atau jalankan Klipo di komputer sendiri.")
    return jsonify(error=msg), code


@app.get("/")
def index():
    return send_from_directory(BASE, "index.html")


@app.post("/api/info")
def info():
    url = (request.get_json(silent=True) or {}).get("url", "").strip()
    if not valid_url(url):
        return error("Link tidak valid atau situsnya belum didukung.")
    try:
        with YoutubeDL({"quiet": True, "noplaylist": True, "js_runtimes": {"node": {}}}) as y:
            d = y.extract_info(url, download=False)
    except Exception as e:
        return error(f"Gagal membaca link: {e}")
    heights = {f.get("height") or 0 for f in d.get("formats", [])
               if f.get("vcodec") != "none"}
    top = max(heights, default=0)
    qualities = [q for q in sorted(VIDEO_Q, key=int, reverse=True) if int(q) <= top]
    return jsonify(title=d.get("title"), thumbnail=d.get("thumbnail"),
                   duration=d.get("duration"), uploader=d.get("uploader"),
                   qualities=qualities)


@app.get("/api/download")
def download():
    url = request.args.get("url", "").strip()
    fmt = request.args.get("format", "mp4")
    q = request.args.get("quality", "best")
    if not valid_url(url):
        return error("Link tidak valid.")
    tmp = tempfile.mkdtemp()
    opts = {"quiet": True, "noplaylist": True, "js_runtimes": {"node": {}},
            "outtmpl": f"{tmp}/%(title).80s.%(ext)s",
            "max_filesize": 1024 ** 3}

    if fmt in ("mp3", "m4a", "wav"):
        rate = q if q in AUDIO_Q else "192"
        pp = {"key": "FFmpegExtractAudio", "preferredcodec": fmt}
        if fmt != "wav":
            pp["preferredquality"] = rate
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [pp, {"key": "FFmpegMetadata"}]
    elif fmt in ("mp4", "mov", "mkv"):
        h = f"[height<={q}]" if q in VIDEO_Q else ""
        opts["format"] = f"bv*{h}+ba/b{h}/b"
        # utamakan H.264 + AAC agar bisa diputar di iPhone
        opts["format_sort"] = ["res", "vcodec:h264", "acodec:aac", "abr"]
        opts["merge_output_format"] = "mkv" if fmt == "mkv" else "mp4"
        if fmt != "mkv":
            opts["postprocessors"] = [{"key": "FFmpegVideoRemuxer", "preferedformat": fmt}]
    else:
        return error("Format tidak didukung.")

    try:
        with YoutubeDL(opts) as y:
            y.download([url])
        files = [f for f in Path(tmp).iterdir() if f.suffix == f".{fmt}"]
        if not files:
            raise RuntimeError("File hasil tidak ada (mungkin lebih dari 1 GB).")
        out = files[0]
        # H.264 belum tentu tersedia di resolusi tinggi: ubah kalau perlu
        if fmt in ("mp4", "mov"):
            out = ensure_ios(out)
        name = custom_name(request.args.get("name", "")) or short_name(files[0].stem)
        res = send_file(out, as_attachment=True, download_name=f"{name}.{fmt}")
        res.call_on_close(lambda: shutil.rmtree(tmp, ignore_errors=True))
        return res
    except Exception as e:
        shutil.rmtree(tmp, ignore_errors=True)
        return error(f"Gagal mengunduh: {e}", 500)


def ensure_ios(path):
    import subprocess

    def codec(stream):
        return subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", stream, "-show_entries",
             "stream=codec_name", "-of", "csv=p=0", str(path)],
            capture_output=True, text=True).stdout.strip()

    v, a = codec("v:0"), codec("a:0")
    if v in ("h264", "hevc") and a in ("aac", ""):
        return path
    out = path.with_name("ios_" + path.name)
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(path),
         "-c:v", "copy" if v in ("h264", "hevc") else "libx264",
         *([] if v in ("h264", "hevc") else ["-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p"]),
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)],
        check=True, capture_output=True)
    return out


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, threaded=True)
