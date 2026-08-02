# 🤖 Telegram Skill Bot

A Telegram bot that lets you **add, remove, and list your skills** — perfect for tracking what you know or what you're learning.

## Features

- `/add <skill>` — add a skill (e.g. `/add Python`)
- `/remove <skill>` — remove a skill
- `/skills` — list all your skills
- `/help` — show commands
- Skills are stored **per user** and persist across restarts (JSON file)
- Unit tests included
- CI via GitHub Actions
- Ready to deploy on **free** hosting (Render)

## Project Structure

```
telegram-skill-bot/
├── bot.py                 # The bot itself
├── test_bot.py            # Unit tests for the skill store
├── requirements.txt       # Python dependencies
├── Dockerfile             # Container image (for Render)
├── render.yaml            # One-click Render deployment config
├── .github/workflows/ci.yml  # GitHub Actions CI
└── README.md
```

## 1. Create your bot on Telegram

1. Open Telegram and message [@BotFather](https://t.me/BotFather).
2. Send `/newbot`, choose a name and username.
3. BotFather gives you a **token** like `123456:ABC-DEF...`. Keep it secret — it's your bot's password.

## 2. Run locally

```bash
cd telegram-skill-bot
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

export TELEGRAM_BOT_TOKEN="YOUR_TOKEN_HERE"   # Windows: set TELEGRAM_BOT_TOKEN=...
python bot.py
```

Then open your bot in Telegram and try `/add Python`, `/add Docker`, `/skills`.

Run the tests:

```bash
python -m unittest test_bot.py
```

## 3. Push to GitHub (free code hosting)

```bash
cd telegram-skill-bot
git init
git add .
git commit -m "Initial commit: Telegram skill bot"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/telegram-skill-bot.git
git push -u origin main
```

> ⚠️ **Never commit your token.** It's read from the `TELEGRAM_BOT_TOKEN` environment variable, and `skills.json`/`.env` are gitignored.

## 4. Deploy for free (24/7)

GitHub can't run a bot 24/7 (Actions jobs are short-lived), so the standard free setup is:

**Code on GitHub + free hosting on Render.**

### Option A — Render (recommended, free, 24/7)

1. Sign up at [render.com](https://render.com) (free).
2. Click **New → Blueprint** and connect your GitHub repo.
3. Render reads `render.yaml` automatically and creates the service.
4. When prompted, set the `TELEGRAM_BOT_TOKEN` environment variable to your token.
5. Deploy. Your bot is now live 24/7. 🎉

### Option B — PythonAnywhere (free, simpler, no Docker)

1. Sign up at [pythonanywhere.com](https://www.pythonanywhere.com) (free).
2. Open a **Bash console** and clone your repo:
   ```bash
   git clone https://github.com/YOUR_USERNAME/telegram-skill-bot.git
   cd telegram-skill-bot
   pip install --user -r requirements.txt
   ```
3. Create a file `run.sh`:
   ```bash
   export TELEGRAM_BOT_TOKEN="YOUR_TOKEN_HERE"
   python bot.py
   ```
4. Use the **Always-on task** feature (free tier includes one) to run `run.sh` 24/7.

## How it works

- `SkillStore` saves each user's skills to `skills.json` (or the path in `SKILLS_DATA_FILE`).
- On Render, data is stored on a persistent disk mounted at `/data` so skills survive redeploys.
- The bot uses long polling — no public URL or webhook needed.

## License

MIT