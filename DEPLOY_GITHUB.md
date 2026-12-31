# Cloud Deployment Guide — GitHub Actions (\$0/month)

Run the entire **Boldly Compiled** pipeline in the cloud with **zero local disk usage** and **\$0/month** (GitHub Free includes 2,000 Linux runner minutes/month on private repos; 3 long videos + 8 Shorts uses ~50 minutes/month).

---

## Step 1: Make Sure Your YouTube Refresh Token Won't Expire Every 7 Days
1. Open [Google Cloud Console → Google Auth Platform → Audience](https://console.cloud.google.com/auth/audience).
2. Under **Publishing status**, click **Publish App** (switches from *Testing* to *In production* — you do **not** need to submit for Google verification for personal use).
3. Also verify **YouTube Data API v3** is enabled on your project, then run locally once so `credentials/youtube_token.json` has a long-lived token:
   ```powershell
   Remove-Item credentials\youtube_token.json -ErrorAction SilentlyContinue
   .\.venv\Scripts\python.exe main.py auth-youtube
   .\.venv\Scripts\python.exe main.py doctor
   ```

---

## Step 2: Push Your Project to a **Private** GitHub Repository
`.gitignore` already excludes `.env`, `credentials/`, `output/`, `logs/`, `.venv/`, and `node_modules/` so no secrets or large files are ever committed.

```powershell
git init
git add .
git commit -m "Initial Boldly Compiled video pipeline"
```
Create a **Private** repo on https://github.com/new (e.g., `boldly-compiled-automation`), then push:
```powershell
git branch -M main
git remote add origin https://github.com/<YOUR_USERNAME>/boldly-compiled-automation.git
git push -u origin main
```

---

## Step 3: Add GitHub Repository Secrets
Run our helper script — it safely copies each secret to your clipboard one at a time (or uploads them automatically with `-PushWithGh` if you have GitHub CLI installed):

```powershell
.\scripts\export_github_secrets.ps1
```

It sets these secrets under **Repo → Settings → Secrets and variables → Actions**:
- `GEMINI_API_KEY`
- `GEMINI_MODEL` (`gemini-3.5-flash-lite`)
- `ELEVENLABS_API_KEY` *(optional, if using ElevenLabs)*
- `ELEVENLABS_VOICE_ID` *(optional)*
- `UPLOAD_PRIVACY_MODE` (`private`)
- `YOUTUBE_CLIENT_SECRET_JSON` *(contents of `credentials/client_secret.json`)*
- `YOUTUBE_TOKEN_JSON` *(contents of `credentials/youtube_token.json`)*

---

## Step 4: Trigger Videos From Anywhere (Browser or Phone!)
1. Open your GitHub repo → **Actions** tab → **Publish .NET Video (Boldly Compiled)**.
2. Click **Run workflow** and choose:
   - `format`: **`short`** or **`long`**
   - `tts_provider`: **`edge`** (free) or **`elevenlabs`** (your Starter plan)
   - `skip_upload`: check `true` if you want to download & preview the MP4 from GitHub Artifacts first, or leave `false` to upload straight to YouTube!
3. After each run, the workflow automatically commits the updated `data/topics.json` and `data/channel_history.json` back to your repo so duplicate tracking stays in sync.

### Optional: Turn On Automatic Cloud Scheduling Later
Open [.github/workflows/publish.yml](.github/workflows/publish.yml) and uncomment the `schedule:` lines whenever you want hands-free runs (3 Long/month on 1st, 11th, 21st + 2 Shorts/week on Tue & Fri).

---

## Local Auto-Cleanup
When running locally on your PC, `AUTO_CLEANUP_AFTER_UPLOAD=true` in `.env` automatically deletes the rendered `.mp4`, `.png`, `audio/`, and `temp/` files immediately after upload (keeping tiny `script.json` & `Program.cs`).
- To keep files on a specific run: pass `--keep-files`.
- To clean up existing rendered videos right now:
  ```powershell
  .\.venv\Scripts\python.exe main.py cleanup
  ```
