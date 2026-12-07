# Balti — Video & Audio Downloader

**Balti** is a full-stack, responsive video and audio inspection & download platform built with **Next.js (React + TypeScript + Tailwind CSS)**, **Python FastAPI**, **FFmpeg**, and **Redis** (with automatic local async queue fallback).

It lets users paste a public link from **YouTube (Videos & Shorts)**, **Facebook (Videos & Reels)**, or **Instagram (Videos & Reels)**, inspect genuinely available video resolutions (`144p` through `4320p 8K`) and audio formats (`MP3`, `M4A`, `AAC`, `WAV`), and save their preferred version directly to desktop, Android, or iPhone devices.

---

## Key Capabilities

- **Supported Platforms**: YouTube Videos & Shorts, Facebook Videos & Reels, Instagram Videos & Reels.
- **Dynamic Format Detection**: Displays only resolutions genuinely present on the source stream (`144p`..`4320p 8K`), highlighting the highest resolution with a **Best Quality** badge.
- **Automatic HD Audio Merging**: Uses FFmpeg to merge separate adaptive HD/4K/8K video and audio streams into universally compatible containers (`+faststart` MP4).
- **Transparent Audio Extraction**: Supports lossless native M4A stream extraction as well as FFmpeg conversion to `MP3`, `M4A`, `AAC` (`64`, `128`, `192`, `256`, `320 kbps`), and uncompressed `16-bit PCM WAV`—clearly distinguishing original source audio quality from converted output settings.
- **Compliance & Security**:
  - Never bypasses DRM, login walls, private accounts, or age-restricted gates.
  - Optional `COMPLIANCE_MODE=strict_api` + official YouTube Data API v3 / Meta Graph oEmbed enrichment.
  - HMAC-SHA256 signed, expiring download links (`/api/v1/downloads/{job_id}?token=...&expires=...`).
  - SSRF-safe thumbnail CDN proxy (`/api/v1/proxy/thumbnail`).
  - Automatic background TTL cleanup of temporary files.

---

## Project Structure

```text
balti/
├── backend/                  # Python FastAPI media analysis & FFmpeg processing API
│   ├── app/
│   │   ├── api/routes.py     # REST + SSE endpoints
│   │   ├── services/         # URL validator, platform adapters, format mapper, Redis/async queue, FFmpeg processor, cleanup
│   │   ├── utils/            # Safe Unicode filename sanitizer & HMAC token signing
│   │   ├── config.py         # Pydantic Settings configuration
│   │   ├── errors.py         # Structured domain error codes & friendly messages
│   │   ├── schemas.py        # Request/Response models
│   │   └── main.py           # FastAPI lifespan & middleware
│   ├── tests/test_backend.py # Pytest functional & real FFmpeg integration suite
│   ├── worker.py             # Standalone Redis queue worker
│   └── Dockerfile
├── frontend/                 # Next.js App Router + React 19 + TypeScript + Tailwind CSS
│   ├── src/
│   │   ├── app/              # Homepage, Privacy, Terms, Copyright, and Contact pages
│   │   ├── components/       # DownloaderWorkspace, Navbar, ThemeProvider, HomeSections, ContactForm
│   │   ├── lib/              # Typed API client, streaming progress helper, URL/byte formatters
│   │   └── __tests__/        # Vitest + React Testing Library suite
│   └── Dockerfile
├── docs/
│   ├── API.md                # Full REST & SSE API integration guide
│   └── DEPLOYMENT.md         # Production Docker, Nginx/Caddy, TLS, and scaling guide
└── docker-compose.yml        # Multi-container stack (frontend, backend, worker, redis)
```

---

## Local Installation & Quick Start

### Prerequisites

- **Node.js** 20+ and **npm**
- **Python** 3.11+
- **FFmpeg** & **FFprobe** installed and available on your `PATH`
- *(Optional)* **Redis** 7+ (if omitted, Balti automatically uses its built-in async in-memory queue)

### 1. Start the Backend (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1   # On macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
Copy-Item .env.example .env    # On macOS/Linux: cp .env.example .env
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Start the Frontend (Next.js)

```powershell
cd frontend
npm install
Copy-Item .env.example .env.local   # On macOS/Linux: cp .env.example .env.local
npm run dev
```

Open **http://localhost:3000** in your browser. Next.js automatically proxies `/api/v1/*` requests to `http://127.0.0.1:8000`.

---

## Docker Compose Quick Start

```bash
cp .env.example .env
docker compose up --build
```

- Web UI: `http://localhost:3000`
- FastAPI Docs (Swagger UI): `http://localhost:8000/docs`

---

## Running Functional Tests

### Backend + FFmpeg Integration Tests

```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```

### Frontend Component & Workflow Tests

```powershell
cd frontend
npm test
```

See [`docs/API.md`](./docs/API.md) for endpoint payloads and [`docs/DEPLOYMENT.md`](./docs/DEPLOYMENT.md) for production hosting instructions.
