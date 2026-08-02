# 🛡️ Lotusy Skills Telegram Bot

A Telegram bot that serves as a gateway to the [Lotusy Audit Group Skills](https://github.com/Lotusy/skills) — AI-powered Solidity security tools.

## Features

- 📚 **Browse skills** — list all available skills (Fizz, Solidity Auditor, X-Ray) with versions and descriptions
- 🔍 **Skill details** — get trigger phrases, install instructions, and overviews for each skill
- 🔐 **Solidity security scanner** — paste Solidity code and get a rule-based vulnerability scan
- 📦 **Installation guide** — step-by-step instructions for using the skills with AI coding assistants
- 🔄 **Version checker** — check the latest version of each skill from the GitHub repo
- 🏢 **About** — information about the Lotusy Audit Group

## Commands

| Command | Description |
|---------|-------------|
| `/start` | Welcome message and command list |
| `/help` | Show help |
| `/skills` | List all available skills with versions |
| `/skill <name>` | Get details about a specific skill (fizz, solidity-auditor, x-ray) |
| `/audit <code>` | Scan Solidity code for common vulnerabilities |
| `/install` | Installation instructions for the skills |
| `/version` | Check latest skill versions |
| `/about` | About the Lotusy Audit Group |

## Project Structure

```
telegram-skill-bot/
├── bot.py                 # The bot itself
├── test_bot.py            # Unit tests for skill store & Solidity scanner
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

Then open your bot in Telegram and try:
- `/skills` — list all available skills
- `/skill fizz` — get details about the Fizz skill
- `/audit function withdraw(uint amount) public { msg.sender.call{value: amount}(""); }` — scan Solidity code

Run the tests:

```bash
python -m unittest test_bot.py
```

## 3. Push to GitHub (free code hosting)

```bash
cd telegram-skill-bot
git init
git add .
git commit -m "Initial commit: Lotusy skills Telegram bot"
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

- The bot fetches skill metadata and versions directly from the [Lotusy/skills](https://github.com/Lotusy/skills) GitHub repository.
- The `/audit` command runs a rule-based heuristic scan for common Solidity vulnerability patterns (reentrancy, tx.origin, delegatecall, selfdestruct, etc.).
- `SkillStore` saves each user's skills to `skills.json` (or the path in `SKILLS_DATA_FILE`).
- On Render, data is stored on a persistent disk mounted at `/data` so skills survive redeploys.
- The bot uses long polling — no public URL or webhook needed.

## Solidity Scanner Patterns

The `/audit` command detects these common vulnerability patterns:

- **HIGH**: Reentrancy, tx.origin Authentication, Delegatecall, Selfdestruct, Uninitialized Storage Pointer, Unprotected Withdrawal
- **MEDIUM**: Unchecked External Call, Integer Overflow/Underflow, Denial of Service (Gas Limit), Unchecked Return Value, Unchecked Array Length
- **LOW**: Timestamp Dependence, Block Number Dependence, Hardcoded Address, Floating Pragma

> ⚠️ This is a heuristic scan and not a substitute for a professional audit. For full audits, use the [Solidity Auditor](https://github.com/Lotusy/skills) skill.

## License

MIT
