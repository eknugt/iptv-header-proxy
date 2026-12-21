# IPTV Header Gateway

A token-protected HLS gateway for one configured upstream playlist. It adds a configured User-Agent and optional Referer and rewrites HLS playlist/segment URLs.

## Render settings
- Build: `pip install -r requirements.txt`
- Start: `uvicorn app:app --host 0.0.0.0 --port $PORT`
- Health check: `/health`

## Required environment variables
- `UPSTREAM_URL`: authorized HLS playlist URL.
- `UPSTREAM_USER_AGENT`: required User-Agent.
- `UPSTREAM_REFERER`: optional Referer.
- `ALLOWED_HOSTS`: comma-separated hostnames used by the playlist and its segments.
- `ACCESS_TOKEN`: long random secret.

After deployment, playlist endpoint:
`https://YOUR-SERVICE.onrender.com/playlist.m3u8?token=YOUR_ACCESS_TOKEN`

Use only streams you are authorized to access. This does not bypass DRM or paid access controls. HLS segments consume outbound bandwidth; free hosting may sleep or impose limits and is not guaranteed for 24/7 viewing. Do not leave ALLOWED_HOSTS empty.
