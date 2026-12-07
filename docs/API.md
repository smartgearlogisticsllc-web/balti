# Balti API Integration Guide

All API endpoints are versioned under `/api/v1`. When hosted behind the Next.js frontend, `/api/v1/*` is proxied automatically to the FastAPI backend.

---

## 1. Health Check

`GET /api/v1/health`

Returns service readiness, FFmpeg binary detection, active queue backend (`redis` or `memory`), and supported platform types.

```json
{
  "status": "ok",
  "service": "Balti API",
  "queue_backend": "redis",
  "ffmpeg_available": true,
  "compliance_mode": "standard",
  "supported_platforms": [
    { "id": "youtube", "types": ["video", "short"] },
    { "id": "facebook", "types": ["video", "reel"] },
    { "id": "instagram", "types": ["video", "reel"] }
  ]
}
```

---

## 2. Analyze Video URL

`POST /api/v1/analyze`

Validates the URL, detects platform (`youtube`, `facebook`, `instagram`) and content subtype (`video`, `short`, `reel`), inspects authorized non-DRM streams, and returns genuinely available video resolutions and audio extraction options.

### Request

```json
{
  "url": "https://www.youtube.com/watch?v=aqz-KE-bpKQ"
}
```

### Response (`200 OK`)

```json
{
  "url": "https://www.youtube.com/watch?v=aqz-KE-bpKQ",
  "canonical_url": "https://www.youtube.com/watch?v=aqz-KE-bpKQ",
  "video_id": "aqz-KE-bpKQ",
  "platform": "youtube",
  "platform_label": "YouTube Video",
  "content_type": "video",
  "title": "Big Buck Bunny 60fps 4K - Official Blender Foundation Short Film",
  "creator": "Blender Foundation",
  "duration_seconds": 635.0,
  "thumbnail_url": "https://i.ytimg.com/vi/aqz-KE-bpKQ/maxresdefault.jpg",
  "proxied_thumbnail_url": "/api/v1/proxy/thumbnail?url=...",
  "license_info": "Creative Commons Attribution license (reuse allowed)",
  "video_options": [
    {
      "option_id": "video-2160-315",
      "format_id": "315",
      "resolution_tier": 2160,
      "resolution_label": "2160p 4K",
      "dimensions": "3840×2160",
      "container": "MP4",
      "video_codec": "VP9",
      "fps": 60,
      "filesize_bytes": 620450000,
      "is_estimated_size": false,
      "includes_audio": true,
      "needs_audio_merge": true,
      "is_best_quality": true
    }
  ],
  "source_audio": {
    "has_audio": true,
    "codec": "AAC",
    "container": "M4A",
    "bitrate_kbps": 129,
    "sample_rate_hz": 44100,
    "description": "Original source audio: AAC · ~129 kbps · 44.1 kHz"
  },
  "audio_options": [
    {
      "option_id": "audio-orig-m4a-140",
      "source_format_id": "140",
      "output_format": "m4a",
      "output_format_label": "M4A (Original)",
      "bitrate_kbps": 129,
      "quality_label": "Original (~129 kbps)",
      "is_original_stream": true,
      "exceeds_source_bitrate": false,
      "quality_notice": "Direct source audio stream — extracted without lossy re-encoding.",
      "filesize_bytes": 10250000,
      "is_estimated_size": false
    }
  ]
}
```

---

## 3. Create Download / Conversion Job

`POST /api/v1/jobs`

Queues asynchronous stream retrieval, FFmpeg video+audio muxing (when `needs_audio_merge` is `true`), or FFmpeg audio transcoding (`mp3`, `m4a`, `aac`, `wav`).

### Request (Video)

```json
{
  "url": "https://www.youtube.com/watch?v=aqz-KE-bpKQ",
  "media_kind": "video",
  "format_id": "299",
  "container": "mp4",
  "needs_audio_merge": true,
  "is_original_stream": false,
  "title": "Big Buck Bunny",
  "resolution_label": "1080p Full HD"
}
```

### Request (Audio)

```json
{
  "url": "https://www.youtube.com/watch?v=aqz-KE-bpKQ",
  "media_kind": "audio",
  "format_id": "140",
  "container": "mp3",
  "needs_audio_merge": false,
  "audio_bitrate_kbps": 192,
  "is_original_stream": false,
  "title": "Big Buck Bunny"
}
```

---

## 4. Track Job Progress (SSE or Polling)

- **Server-Sent Events**: `GET /api/v1/jobs/{job_id}/events` (`text/event-stream`)
- **REST Poll**: `GET /api/v1/jobs/{job_id}`

Stages progress through `queued` → `fetching` → `merging` / `converting` → `ready` (or `failed` / `cancelled`). When `stage == "ready"`, `download_url` contains an HMAC-SHA256 signed URL.

---

## 5. Cancel Active Job

`POST /api/v1/jobs/{job_id}/cancel`

Signals cancellation, terminates any active FFmpeg subprocess, and deletes partial temporary files immediately.

---

## 6. Download Prepared File

`GET /api/v1/downloads/{job_id}?token={hmac_hex}&expires={unix_epoch}`

Validates the cryptographic HMAC signature and expiration timestamp in constant time and streams the file with RFC 5987 `Content-Disposition: attachment` and HTTP `Range` support.

---

## 7. Structured Error Format

All errors return a consistent JSON envelope:

```json
{
  "error": {
    "code": "PRIVATE_OR_RESTRICTED",
    "title": "Private or Restricted Video",
    "message": "This Instagram post requires authentication, age verification, or private access permissions.",
    "hint": "Balti only processes publicly accessible Instagram links without bypassing login walls."
  }
}
```

| Error Code | HTTP Status | Meaning |
| --- | --- | --- |
| `INVALID_URL` | `400` | Malformed link, non-HTTP scheme, SSRF IP, or non-video page URL |
| `UNSUPPORTED_PLATFORM` | `400` | Domain is outside YouTube, Facebook, or Instagram |
| `PRIVATE_OR_RESTRICTED` | `403` | Private, login-walled, subscriber-only, or age-restricted post |
| `DRM_PROTECTED` | `403` | Encrypted DRM stream (never bypassed) |
| `VIDEO_UNAVAILABLE` | `404` | Deleted, expired, or non-existent media |
| `SOURCE_DOWNLOAD_UNAVAILABLE` | `422` | Platform did not expose an authorized stream or live broadcast |
| `RATE_LIMITED` | `429` | Upstream platform rate-limited unauthenticated inspection |
| `CONVERSION_FAILED` | `500` | FFmpeg muxing or transcoding failure |
| `NETWORK_ERROR` | `502` | Upstream DNS or connection timeout |
