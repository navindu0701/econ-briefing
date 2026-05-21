# Econ Briefing Agent

Automated daily economic briefing covering **UK, USA, and India**.
Runs every morning via GitHub Actions, stores structured JSON + HTML to Firebase.

## Architecture

```
GitHub Actions (cron 7am UTC)
        │
        ▼
agent/main.py
  ├── NewsAgent (Claude Sonnet + Tavily web search)
  │     └── Agentic loop: search → analyse → JSON output
  ├── html_renderer.py → styled HTML newsletter
  └── FirebaseClient
        ├── Firestore: structured briefing JSON
        └── Storage:   rendered HTML file (.html)
```

## Project structure

```
econ-briefing/
├── .github/
│   └── workflows/
│       └── daily_briefing.yml    ← GitHub Actions cron job
├── agent/
│   ├── main.py                   ← Entry point
│   ├── news_agent.py             ← Agentic loop (Claude + Tavily)
│   ├── html_renderer.py          ← HTML newsletter renderer
│   ├── firebase_client.py        ← Firestore + Storage operations
│   └── prompts.py                ← System prompts
├── requirements.txt
├── .env.example
└── README.md
```

---

## Setup

### 1. Clone and create a GitHub repository

```bash
git clone <this-repo>
cd econ-briefing
```

Or create a new repo on GitHub and push these files into it.

### 2. Get your API keys

| Service | Where to get it |
|---|---|
| Anthropic | https://console.anthropic.com → API Keys |
| Tavily | https://app.tavily.com → API Keys (free tier: 1,000 searches/month) |
| Firebase | See step 3 below |

### 3. Set up Firebase

1. Go to https://console.firebase.google.com
2. Create a new project (e.g. `econ-briefing`)
3. Enable **Firestore Database** (start in production mode)
4. Enable **Storage** (start in production mode)
5. Go to **Project Settings → Service Accounts**
6. Click **Generate new private key** — this downloads a JSON file
7. Open the JSON file and copy its entire contents (it's a single JSON object)

### 4. Add GitHub Secrets

In your GitHub repo → **Settings → Secrets and variables → Actions → New repository secret**:

| Secret name | Value |
|---|---|
| `ANTHROPIC_API_KEY` | Your Anthropic API key |
| `TAVILY_API_KEY` | Your Tavily API key |
| `FIREBASE_SERVICE_ACCOUNT` | The entire contents of the service account JSON file |
| `FIREBASE_STORAGE_BUCKET` | Your Firebase Storage bucket URL, e.g. `your-project-id.appspot.com` |

### 5. Set Firebase Storage rules (public read)

In the Firebase Console → Storage → Rules, set:

```
rules_version = '2';
service firebase.storage {
  match /b/{bucket}/o {
    match /briefings/{allPaths=**} {
      allow read: if true;   // public HTML files
      allow write: if false; // only service account can write
    }
  }
}
```

### 6. Set Firestore rules

In Firebase Console → Firestore → Rules:

```
rules_version = '2';
service cloud.firestore {
  match /databases/{database}/documents {
    match /briefings/{briefingId} {
      allow read: if true;    // website can read
      allow write: if false;  // only service account can write
    }
  }
}
```

---

## Running locally

```bash
# Copy env template and fill in your keys
cp .env.example .env

# Install dependencies
pip install -r requirements.txt

# Run for today
python -m agent.main

# Run for a specific date
python -m agent.main --date 2026-05-20

# Re-run even if briefing exists
python -m agent.main --force
```

---

## Triggering manually on GitHub

Go to **Actions → Daily Economic Briefing → Run workflow**.
You can optionally enter a specific date (for backfilling) or tick "force" to re-run.

---

## Firestore document structure

Each briefing is stored as a document in the `briefings` collection,
with the document ID set to the ISO date (e.g. `2026-05-20`).

```json
{
  "date": "2026-05-20",
  "title": "Economic Digest — Wednesday, 20 May 2026",
  "at_a_glance": ["🇬🇧 ...", "🇺🇸 ...", "🇮🇳 ...", "🌍 ..."],
  "sections": {
    "uk":     [{ "headline": "...", "what_happened": "...", ... }],
    "us":     [...],
    "india":  [...],
    "global": [...]
  },
  "correspondents_note": "...",
  "html_url": "https://storage.googleapis.com/...",
  "audio_url": null,
  "created_at": "2026-05-20T07:03:22Z"
}
```

`audio_url` is `null` until the TTS podcast pipeline runs (next phase).

---

## Cost estimate

| Service | Usage | Cost |
|---|---|---|
| Anthropic API (Sonnet 4.6) | ~1 briefing/day, ~20k tokens | ~$0.15/day |
| Tavily | ~10 searches/briefing × 30 = 300/month | Free (1,000/month limit) |
| Firebase Firestore | 1 write + ~100 reads/day | Free tier |
| Firebase Storage | ~30 HTML files/month (~1MB total) | Free tier |
| GitHub Actions | ~15min/day | Free (2,000 min/month included) |
| **Total** | | **~$4–5/month** |
