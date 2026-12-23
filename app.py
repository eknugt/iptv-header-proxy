import os
import re
from urllib.parse import urljoin, urlencode, urlparse
import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response

app = FastAPI()
UPSTREAM_URL = os.getenv("UPSTREAM_URL", "").strip()
UA = os.getenv("UPSTREAM_USER_AGENT", "Mozilla/5.0")
REFERER = os.getenv("UPSTREAM_REFERER", "").strip()
TOKEN = os.getenv("ACCESS_TOKEN", "").strip()
ALLOWED = {x.strip().lower() for x in os.getenv("ALLOWED_HOSTS", "").split(",") if x.strip()}

BASE = "https://shd-gcp-live.edgenextcdn.net/live/bitmovin-al-souriya-tv/e3150760fa5fd62776225433b8c3d406"
VIDEO = BASE + "/manifest/video/1080p2400kbps/video.m3u8"
AUDIO = BASE + "/manifest/audio1/192kbps/audio.m3u8"

def authorized(request):
    if TOKEN and request.query_params.get("token") != TOKEN:
        raise HTTPException(401, "Unauthorized")

def permitted(url):
    p = urlparse(url)
    host = (p.hostname or "").lower()
    return p.scheme in ("http", "https") and any(host == h or host.endswith("." + h) for h in ALLOWED)

def wrapped(url, token):
    return "/proxy?" + urlencode({"url": url, "token": token})

@app.get("/")
async def root():
    return {"service": "HLS Header Gateway", "configured": bool(UPSTREAM_URL)}

@app.get("/health")
async def health():
    return {"ok": True}

@app.get("/souriya-1080.m3u8")
async def souriya_master(request: Request):
    authorized(request)
    if not permitted(VIDEO) or not permitted(AUDIO):
        raise HTTPException(403, "Upstream host is not in ALLOWED_HOSTS")
    token = request.query_params.get("token", "")
    audio_uri = wrapped(AUDIO, token)
    video_uri = wrapped(VIDEO, token)
    master = "\n".join([
        "#EXTM3U",
        "#EXT-X-VERSION:5",
        '#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="default-audio",NAME="Arabic",DEFAULT=YES,AUTOSELECT=YES,LANGUAGE="ar",URI="' + audio_uri + '"',
        '#EXT-X-STREAM-INF:BANDWIDTH=3240000,AVERAGE-BANDWIDTH=2980800,CODECS="avc1.640028,mp4a.40.2",RESOLUTION=1920x1080,FRAME-RATE=25.000,AUDIO="default-audio"',
        video_uri,
        ""
    ])
    return Response(master, media_type="application/vnd.apple.mpegurl",
                    headers={"Cache-Control": "no-store"})

@app.get("/playlist.m3u8")
async def playlist(request: Request):
    authorized(request)
    if not UPSTREAM_URL or not permitted(UPSTREAM_URL):
        raise HTTPException(503, "Configure UPSTREAM_URL and ALLOWED_HOSTS")
    return await fetch_rewrite(UPSTREAM_URL, request.query_params.get("token", ""))

@app.get("/proxy")
async def proxy(request: Request, url: str):
    authorized(request)
    if not permitted(url):
        raise HTTPException(403, "Host is not in ALLOWED_HOSTS")
    return await fetch_rewrite(url, request.query_params.get("token", ""))

async def fetch_rewrite(url, token):
    headers = {"User-Agent": UA, "Accept": "*/*"}
    if REFERER:
        headers["Referer"] = REFERER
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=60) as client:
            r = await client.get(url, headers=headers)
    except httpx.HTTPError:
        raise HTTPException(502, "Upstream request failed")
    if r.status_code >= 400:
        raise HTTPException(r.status_code, "Upstream returned an error")
    body = r.content
    if b"#EXTM3U" in body[:512]:
        text = body.decode("utf-8-sig", errors="replace")
        lines = []
        for raw in text.splitlines():
            line = raw.strip()
            if line.startswith("#"):
                def repl(m):
                    target = urljoin(url, m.group(2))
                    return m.group(1) + (wrapped(target, token) if permitted(target) else m.group(2)) + m.group(3)
                line = re.sub(r'(URI=")([^"]+)(")', repl, line)
                lines.append(line)
            elif line:
                target = urljoin(url, line)
                lines.append(wrapped(target, token) if permitted(target) else line)
            else:
                lines.append(raw)
        return Response("\n".join(lines) + "\n", media_type="application/vnd.apple.mpegurl",
                        headers={"Cache-Control": "no-store"})
    return Response(body, media_type=r.headers.get("content-type", "application/octet-stream"),
                    headers={"Cache-Control": "no-store"})
