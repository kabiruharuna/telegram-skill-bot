import json
import logging
import os
from pathlib import Path

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
DATA_FILE = Path(os.environ.get("SKILLS_DATA_FILE", "skills.json"))

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Skill storage (persistent JSON file)
# ---------------------------------------------------------------------------
class SkillStore:
    """Simple JSON-file-backed store for skills."""

    def __init__(self, path: Path):
        self.path = path
        self._data = self._load()

    def _load(self) -> dict:
        if self.path.exists():
            try:
                with self.path.open("r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, OSError) as exc:
                logger.warning("Could not read %s: %s. Starting fresh.", self.path, exc)
        return {}

    def _save(self) -> None:
        with self.path.open("w", encoding="utf-8") as f:
            json.dump(self._data, f, indent=2, ensure_ascii=False)

    def add(self, user_id: int, skill: str) -> bool:
        """Add a skill for a user. Returns False if it already exists."""
        key = str(user_id)
        skills = self._data.setdefault(key, [])
        if skill in skills:
            return False
        skills.append(skill)
        self._save()
        return True

    def remove(self, user_id: int, skill: str) -> bool:
        """Remove a skill for a user. Returns False if not found."""
        key = str(user_id)
        skills = self._data.get(key, [])
        if skill not in skills:
            return False
        skills.remove(skill)
        if not skills:
            del self._data[key]
        self._save()
        return True

    def list(self, user_id: int) -> list:
        return self._data.get(str(user_id), [])


store = SkillStore(DATA_FILE)

# ---------------------------------------------------------------------------
# Command handlers
# ---------------------------------------------------------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Hi! I'm your Skill Bot 🤖\n\n"
        "Commands:\n"
        "/add <skill>  - add a skill\n"
        "/remove <skill> - remove a skill\n"
        "/skills       - list your skills\n"
        "/help         - show this help"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await start(update, context)


async def add_skill(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    skill = " ".join(context.args).strip()

    if not skill:
        await update.message.reply_text("Usage: /add <skill>  e.g. /add Python")
        return

    if store.add(user_id, skill):
        await update.message.reply_text(f"✅ Added skill: {skill}")
    else:
        await update.message.reply_text(f"⚠️ You already have '{skill}'.")


async def remove_skill(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    skill = " ".join(context.args).strip()

    if not skill:
        await update.message.reply_text("Usage: /remove <skill>  e.g. /remove Python")
        return

    if store.remove(user_id, skill):
        await update.message.reply_text(f"🗑️ Removed skill: {skill}")
    else:
        await update.message.reply_text(f"❌ Skill '{skill}' not found.")


async def list_skills(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    skills = store.list(user_id)

    if not skills:
        await update.message.reply_text("You have no skills yet. Add one with /add <skill>")
        return

    numbered = "\n".join(f"{i}. {s}" for i, s in enumerate(skills, 1))
    await update.message.reply_text(f"Your skills ({len(skills)}):\n{numbered}")


async def unknown(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("Sorry, I didn't understand that. Use /help to see commands.")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    if not TOKEN:
        raise SystemExit(
            "TELEGRAM_BOT_TOKEN environment variable is not set. "
            "See README for setup instructions."
        )

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("add", add_skill))
    app.add_handler(CommandHandler("remove", remove_skill))
    app.add_handler(CommandHandler("skills", list_skills))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, unknown))

    logger.info("Bot started. Press Ctrl+C to stop.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()