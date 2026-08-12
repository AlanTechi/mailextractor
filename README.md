# Email Extract & Cleaner

Paste messy text → extract emails → clean / dedupe → download.

## Best hosting choice: plain JavaScript (static)

**Use the static HTML/JS app** in `web/`. You do **not** need Next.js or Vue for this.

| Option | Good for this? | Why |
|---|---|---|
| **Static HTML/JS** (`web/`) | ✅ Best | Zero build, free on Vercel, paste stays in browser |
| Next.js / Vue | ❌ Overkill | Extra setup for the same client-side logic |

## Run locally

```bash
cd mailextract
npm run dev
```

Or open `web/index.html` directly in your browser.

## Deploy to Vercel (easiest)

### Option A — Vercel CLI

```bash
cd mailextract
npx vercel
```

When asked for the project settings:
- **Root Directory:** `web`
- Framework: Other / static

### Option B — Vercel Dashboard

1. Import this folder (or repo) on [vercel.com](https://vercel.com)
2. Set **Root Directory** to `web`
3. Deploy — no build command needed

Share the URL with anyone. Everything runs in their browser; nothing is uploaded to a server.

## What gets cleaned / removed

Kept:
- Normal emails (`gmail`, `yahoo`, `outlook`, `.co.uk`, `.k12.nc.us`, etc.)

Removed when “Remove obvious bounces” is on:
- Bounce / no-reply addresses
- SMS gateways (`vtext.com`, `vzwpix.com`, …)
- Tracking / unsub hosts (`beehiiv`, `robly`, `maropost`, `icontact`, …)
- UUID / long hash locals
- Incomplete domains (`info@boyodent.co`)
- Junk TLDs (`.pw`, `.top`, `.xyz`, …)

With **Consumer + .edu only** on, turn on **Include .org & .net** to also keep nonprofit/org addresses.

**Note:** Fake-looking domains like `dareordo.co.uk` can still look “valid.” The tool can’t prove deliverability without sending. For stronger filtering later, add an MX check API.

## CLI (optional)

```bash
python3 extract_and_clean.py --remove-bounces --consumer-only --include-org --input input.txt --output emails_clean.txt
```
# mailextractor
