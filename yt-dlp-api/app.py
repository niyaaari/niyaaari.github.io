import os
import re
import time
import uuid
import shutil
import threading
from pathlib import Path
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor

import yt_dlp
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

APP_ORIGIN = os.getenv("FRONTEND_ORIGIN", "https://niyaaari.github.io").rstrip("/")
TMP_ROOT = Path(os.getenv("TMPDIR", "/tmp")) / "yt-dlp-kun"
TMP_ROOT.mkdir(parents=True, exist_ok=True)
MAX_DURATION = 30 * 60
MAX_SIZE = 500 * 1024 * 1024
JOBS = {}
LOCK = threading.Lock()
POOL = ThreadPoolExecutor(max_workers=1)
REQUESTS = {}
HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be"}

app = FastAPI(title="yt-dlpくん API", docs_url=None, redoc_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[APP_ORIGIN],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

class VideoRequest(BaseModel):
    url: str = Field(min_length=8, max_length=2048)
    mode: str = Field(pattern="^(mp4|mp3)$")
    quality: str = Field(default="720", pattern="^(360|720|1080)$")

def validate_url(value: str) -> str:
    try:
        parsed = urlparse(value.strip())
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "https" or host not in HOSTS or parsed.username or parsed.password:
            raise ValueError()
        if host == "youtu.be" and not parsed.path.strip("/"):
            raise ValueError()
        if host != "youtu.be" and not (parsed.path.startswith("/watch") or re.fullmatch(r"/(shorts|live|embed)/[A-Za-z0-9_-]+/?", parsed.path)):
            raise ValueError()
        return value.strip()
    except Exception:
        raise HTTPException(400, "YouTubeの動画URLを入力してください。")

def ydl_options(extra=None):
    options = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": 20,
        "retries": 1,
        "fragment_retries": 1,
        "max_filesize": MAX_SIZE,
        "match_filter": yt_dlp.utils.match_filter_func("duration <= 1800"),
        "js_runtimes": {"node": {}},
        "remote_components": {"ejs:github"},
    }
    if extra:
        options.update(extra)
    return options

def check_rate(request: Request):
    ip = request.client.host if request.client else "unknown"
    now = time.time()
    with LOCK:
        recent = [t for t in REQUESTS.get(ip, []) if now - t < 60]
        if len(recent) >= 8:
            raise HTTPException(429, "アクセスが集中しています。少し待ってから再度お試しください。")
        recent.append(now)
        REQUESTS[ip] = recent

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/api/info")
def info(body: VideoRequest, request: Request):
    check_rate(request)
    url = validate_url(body.url)
    try:
        with yt_dlp.YoutubeDL(ydl_options({"skip_download": True})) as ydl:
            data = ydl.extract_info(url, download=False)
        if data.get("_type") == "playlist":
            raise HTTPException(400, "プレイリストではなく、動画1本のURLを入力してください。")
        duration = data.get("duration")
        if duration and duration > MAX_DURATION:
            raise HTTPException(400, "30分を超える動画には対応していません。")
        return {
            "title": data.get("title") or "タイトル不明",
            "duration": duration,
            "thumbnail": data.get("thumbnail"),
            "uploader": data.get("uploader"),
        }
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422, "動画情報を取得できませんでした。URLや公開状態を確認してください。")

def run_job(job_id: str, body: VideoRequest, url: str):
    folder = TMP_ROOT / job_id
    folder.mkdir(parents=True, exist_ok=True)
    def hook(data):
        with LOCK:
            job = JOBS.get(job_id)
            if not job:
                return
            if data.get("status") == "downloading":
                total = data.get("total_bytes") or data.get("total_bytes_estimate")
                job["progress"] = min(99, int(data.get("downloaded_bytes", 0) / total * 100)) if total else None
                job["status"] = "downloading"
            elif data.get("status") == "finished":
                job["progress"] = 99
                job["status"] = "processing"
    if body.mode == "mp3":
        opts = {"format": "bestaudio/best", "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}], "outtmpl": str(folder / "%(title).120B.%(ext)s")}
    else:
        opts = {"format": f"bestvideo[height<={body.quality}]+bestaudio/best[height<={body.quality}]/best[height<={body.quality}]", "merge_output_format": "mp4", "outtmpl": str(folder / "%(title).120B.%(ext)s")}
    try:
        with yt_dlp.YoutubeDL(ydl_options({**opts, "progress_hooks": [hook]})) as ydl:
            ydl.download([url])
        files = [p for p in folder.iterdir() if p.is_file()]
        if not files:
            raise RuntimeError("出力ファイルがありません")
        result = max(files, key=lambda p: p.stat().st_mtime)
        if result.stat().st_size > MAX_SIZE:
            raise RuntimeError("ファイルサイズが上限を超えました")
        with LOCK:
            JOBS[job_id].update(status="completed", progress=100, filename=result.name, path=str(result), size=result.stat().st_size)
    except Exception as exc:
        with LOCK:
            JOBS[job_id].update(status="failed", error="ダウンロードに失敗しました。動画の公開状態や対応状況を確認してください。")
        shutil.rmtree(folder, ignore_errors=True)

@app.post("/api/jobs")
def create_job(body: VideoRequest, request: Request):
    check_rate(request)
    url = validate_url(body.url)
    job_id = uuid.uuid4().hex
    with LOCK:
        JOBS[job_id] = {"status": "queued", "progress": 0, "created": time.time()}
    POOL.submit(run_job, job_id, body, url)
    return {"id": job_id}

@app.get("/api/jobs/{job_id}")
def job_status(job_id: str):
    with LOCK:
        job = JOBS.get(job_id)
        if not job:
            raise HTTPException(404, "ジョブが見つかりません。")
        return {k: job.get(k) for k in ("status", "progress", "error", "filename", "size")}

@app.get("/api/jobs/{job_id}/file")
def job_file(job_id: str):
    with LOCK:
        job = JOBS.get(job_id)
        if not job or job.get("status") != "completed":
            raise HTTPException(404, "ダウンロードファイルが準備できていません。")
        path = job.get("path")
        filename = job.get("filename", "download")
    if not path or not Path(path).is_file():
        raise HTTPException(404, "一時ファイルの有効期限が切れました。")
    return FileResponse(path, filename=filename, background=None)

def cleanup_loop():
    while True:
        time.sleep(300)
        cutoff = time.time() - 2 * 60 * 60
        with LOCK:
            expired = [key for key, value in JOBS.items() if value.get("created", 0) < cutoff]
            for key in expired:
                JOBS.pop(key, None)
        for key in expired:
            shutil.rmtree(TMP_ROOT / key, ignore_errors=True)

threading.Thread(target=cleanup_loop, daemon=True).start()
