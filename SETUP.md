# Boldly Compiled — Automated Faceless .NET YouTube & Instagram Pipeline

An end-to-end pipeline for:
- **Long-form `.NET` tutorials (1920×1080, 16:9 + Thumbnail + Chapters)** — **3/month** (1st, 11th, 21st)
- **YouTube Shorts & Instagram Reels (1080×1920, 9:16 vertical, ~40–50s)** — **2/week** (Tuesday & Friday)
- **Carousel-to-Reel Batch Uploads** — Upload your existing carousel `.mp4` videos directly to Instagram Reels without re-uploading duplicates.

---

## Duplicate Protection (YouTube + Instagram + Queue)

1. **Sync your existing uploads once (and anytime you post manually):**
   ```powershell
   .\.venv\Scripts\python.exe main.py sync-youtube
   .\.venv\Scripts\python.exe main.py sync-instagram
   ```
   This saves all your existing YouTube Shorts/videos and Instagram posts/carousels/Reels to `data/channel_history.json`.
2. **Fuzzy duplicate blocking:** `generate-topics` and `run` compare both exact titles and reworded keyword overlap against `data/topics.json`, your synced YouTube history, and your synced Instagram history.
3. **Shorts linked to Long videos:** Shorts are allowed to highlight 1–2 quick tips from a Long video (`related_long_id` in `data/topics.json`). Once the parent Long video is uploaded, the Short's description automatically links to the full YouTube tutorial.
4. **Re-run safety:** Already `rendered`/`uploaded` topics cannot be accidentally re-run without passing `--force`.

---

## Instagram Graph API Setup (Direct Local Reel Uploads — No Cloud Hosting Needed)

This pipeline uses Meta's **Resumable Upload API (`rupload.facebook.com`)** so local `.mp4` files upload directly from your PC to Instagram Reels.

### One-Time Setup (~5 minutes)
1. **Switch Instagram to Professional (Free):** On your `@BoldlyCompiled` Instagram app → *Settings → Account type and tools → Switch to professional account* (**Creator** or **Business**).
2. **Link to a Facebook Page:** In Instagram *Settings → Account Center / Business tools*, connect your Instagram account to a Facebook Page you own (create a free Page for Boldly Compiled if you don't have one).
3. **Create a Meta Developer App:**
   - Go to https://developers.facebook.com/apps/ → **Create App** → choose **Other** → **Business**.
   - Add the **Instagram** / **Facebook Login for Business** product.
4. **Generate a Long-Lived Access Token & Find Your IG Account ID:**
   - Open [Graph API Explorer](https://developers.facebook.com/tools/explorer/), select your app, click **Generate Access Token**, and grant:
     - `instagram_basic`
     - `instagram_content_publish`
     - `pages_show_list`
     - `pages_read_engagement`
   - Run `GET /me/accounts?fields=id,name,instagram_business_account` in Graph API Explorer → copy the `instagram_business_account.id` (that's your `INSTAGRAM_ACCOUNT_ID`).
   - Exchange your short-lived token for a **60-day long-lived token** via [Meta Access Token Debugger](https://developers.facebook.com/tools/debug/accesstoken/) → **Extend Access Token**.
5. **Save into `.env`:**
   ```env
   INSTAGRAM_ACCOUNT_ID=your_ig_business_account_id
   INSTAGRAM_ACCESS_TOKEN=your_long_lived_token
   INSTAGRAM_AUTO_UPLOAD=true
   ```
6. **Verify:**
   ```powershell
   .\.venv\Scripts\python.exe main.py doctor
   ```

---

## Uploading Your Existing Carousel Videos to Instagram Reels

1. Copy your carousel `.mp4` files into `d:\Boldly Compiled\uploads\instagram_queue\`.
   - *(Optional)* Add a matching `.txt` file with the same name (e.g. `linq_tips.mp4` + `linq_tips.txt`) for a custom caption.
2. Upload **one** at a time (recommended to space out posts) or all at once:
   ```powershell
   # Upload the next un-uploaded carousel video
   .\.venv\Scripts\python.exe main.py upload-instagram

   # Or upload a specific file with a custom caption
   .\.venv\Scripts\python.exe main.py upload-instagram --file "D:\path\to\carousel.mp4" --caption "My .NET tip #dotnet #csharp"

   # Or upload an already-rendered Short from output/short-001/
   .\.venv\Scripts\python.exe main.py upload-instagram --topic-id short-001
   ```
Every uploaded filename is tracked in `data/channel_history.json` so it will never be uploaded twice.

---

## Daily Manual Commands

```powershell
# Run full diagnostics (LLM, ElevenLabs, YouTube, Instagram, .NET)
.\.venv\Scripts\python.exe main.py doctor

# Check queued topics & duplicate conflicts
.\.venv\Scripts\python.exe main.py topics
.\.venv\Scripts\python.exe main.py check-duplicates

# Generate + render + upload a Short to YouTube AND Instagram Reels
.\.venv\Scripts\python.exe main.py run --format short --also-instagram

# Generate + render + upload a Long tutorial to YouTube (16:9 + Thumbnail + Chapters)
.\.venv\Scripts\python.exe main.py run --format long

# Add --skip-upload anytime to preview locally first
.\.venv\Scripts\python.exe main.py run --format long --skip-upload
```

Every manual command automatically writes full logs & tracebacks to `logs/latest.log`.
