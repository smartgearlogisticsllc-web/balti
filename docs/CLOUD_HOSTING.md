# Hosting Balti Free in the Cloud (Netlify + Cloud Backend)

## Important Architecture Note: Netlify & InfinityFree

**Balti** has two parts that work together:
1. **Frontend (`frontend/`)**: The Next.js React website UI.
2. **Backend (`backend/`)**: Python **FastAPI** + **`FFmpeg`** + **`yt-dlp`**, which inspects video streams, merges 1080p/4K video with audio, and converts MP3/M4A/AAC/WAV files.

### Why InfinityFree Cannot Run Balti
- **InfinityFree** is a traditional shared **PHP + MySQL** web host.
- It **does not support Python (FastAPI), Node.js, background workers, or `FFmpeg` media binaries**, and blocks large video proxy downloads. Uploading Balti's code to InfinityFree FTP will not execute.

### How to Host Balti 100% in the Cloud (Recommended Setup)
- **Host the Website Frontend on Netlify** (Free tier, using the included `netlify.toml`).
- **Host the Python + FFmpeg Backend on Render, Railway, or Hugging Face Spaces** (Free Docker container, using `backend/Dockerfile` and `render.yaml`).

---

## Step 1 — Push Your `balti` Folder to GitHub

Open PowerShell inside `C:\Users\marke\.gemini\antigravity\scratch\balti` and push to a new GitHub repository:

```powershell
cd C:\Users\marke\.gemini\antigravity\scratch\balti
git init
git add .
git commit -m "Initial Balti full-stack release"
git branch -M main
git remote add origin https://github.com/<YOUR_USERNAME>/balti.git
git push -u origin main
```

---

## Step 2 — Deploy the Backend (Python + FFmpeg) for Free on Render

1. Go to **https://dashboard.render.com** and sign in with GitHub.
2. Click **New +** → **Blueprint** (or **Web Service**).
3. Select your `balti` GitHub repository. Render will detect `render.yaml` and `backend/Dockerfile` automatically (which installs Python + **FFmpeg** inside Linux).
4. Click **Deploy**. Once live, copy your backend URL (for example: `https://balti-api.onrender.com`).
5. Test it in your browser: `https://balti-api.onrender.com/api/v1/health` → should show `"status": "ok", "ffmpeg_available": true`.

*(Alternative backends: You can also deploy the exact same `backend/Dockerfile` on **Railway.app** or a free **Hugging Face Docker Space**.)*

---

## Step 3 — Deploy the Frontend Website on Netlify

1. Go to **https://app.netlify.com** → **Add new site** → **Import an existing project** → select your `balti` GitHub repository.
2. Netlify reads `netlify.toml` automatically (`Base directory: frontend`, `Build command: npm run build`).
3. Before clicking Deploy, open **Environment variables** and add:
   - **Key**: `NEXT_PUBLIC_API_BASE_URL`
   - **Value**: `https://balti-api.onrender.com` *(your backend URL from Step 2, with no trailing slash)*
4. Click **Deploy site**.

Your Balti website will go live at `https://<your-site-name>.netlify.app` and communicate directly with your cloud FastAPI + FFmpeg backend!
