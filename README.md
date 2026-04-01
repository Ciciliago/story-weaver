# StoryWeaver

StoryWeaver is our COMP5423 group project: an AI-powered text adventure game with dynamic plot generation.  
This repository is the **system integration version** that combines two algorithm implementations into one runnable Gradio app.

## What Is Included

- `app.py`
  - unified web app entry point
- `storyweaver_system/`
  - system integration layer and backend adapters
- `repo_algo_a/`
  - Algorithm A: modular cloud-based fantasy text adventure
- `repo_algo_b/`
  - Algorithm B: FF7-themed interactive narrative backend

## Backends In The Unified App

- `Algorithm A: Modular Cloud Adventure`
  - stronger narrative generation quality
  - requires API configuration
  - slower than Algorithm B

- `Algorithm B: FF7 Local Adventure`
  - faster system interaction path
  - currently uses a hybrid mode in the unified app:
    - lightweight local story progression
    - cloud-generated next-action options

- `Offline Demo Backend`
  - fully local fallback demo mode
  - useful when network or API access is unavailable

## Quick Start

### 1. Clone the project

```bash
git clone <your-github-repo-url>
cd nlp_story
```

### 2. Create a Python environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

On Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

Install unified app dependencies:

```bash
pip install gradio pandas numpy torch transformers sentence-transformers scikit-learn scipy
```

If needed, you can also install from the algorithm repos:

```bash
pip install -r repo_algo_a/requirements.txt
pip install -r repo_algo_b/requirements.txt
```

## API Setup For Algorithm A And Hybrid Algorithm B

Copy the root environment template:

```bash
cp .env.example .env
```

Then edit `.env` and fill in your real values:

```env
STORYWEAVER_API_KEY=your_api_key_here
STORYWEAVER_BASE_URL=https://api.example.com/v1
STORYWEAVER_INTENT_MODEL=o4-mini
STORYWEAVER_STORY_MODEL=o4-mini
STORYWEAVER_FAST_MODE=true
STORYWEAVER_CONSISTENCY_CHECK_INTERVAL=3
```

Notes:

- `Algorithm A` needs valid API settings
- the unified `Algorithm B` hybrid mode also uses the same root `.env` for better next-action generation
- do **not** commit `.env`

## Run The Unified System

```bash
python3 app.py
```

Then open the local URL shown in the terminal.

## How To Use

1. Click `Initialize Backend`
2. Choose one backend
3. If you use `Algorithm B`, select a role first
4. Use either:
   - free-text player input
   - the bottom A/B/C action buttons

## Recommended Demo Strategy

For the class presentation:

1. Use `Algorithm A` as the main showcase
   - better story generation
   - closer to the project requirement of dynamic narrative generation
2. Use `Algorithm B` as the fast backup demo
   - better responsiveness
   - useful if Algorithm A becomes slow
3. Keep `Offline Demo Backend` as the emergency fallback

## Project Notes

- This repository is the **system development / integration version**, not just a raw algorithm dump
- `Algorithm A` and `Algorithm B` are both preserved so teammates can reference their original structures
- The current implementation prioritizes:
  - end-to-end runnability
  - demo stability
  - backend comparison

## Report / Presentation Reference

Please see:

- [Project Summary](/Users/cecilia/Desktop/nlp_story/PROJECT_SUMMARY.md)

That document is intended for teammates writing the report and preparing the presentation.
