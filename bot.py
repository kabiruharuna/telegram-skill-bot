import json
import logging
import os
import re
from pathlib import Path

import requests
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
GITHUB_REPO = "pashov/skills"
GITHUB_API = f"https://api.github.com/repos/{GITHUB_REPO}"
GITHUB_RAW = f"https://raw.githubusercontent.com/{GITHUB_REPO}/main"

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
# GitHub API helpers
# ---------------------------------------------------------------------------
SKILLS_META = {
    "fizz": {
        "name": "Fizz",
        "emoji": "🧪",
        "description": "Generate a full Echidna/Medusa fuzz suite for any Foundry or Hardhat project",
        "triggers": ["fizz", "generate fuzz suite", "build fuzz harness", "stateful fuzzing", "fuzzing harness", "property testing", "invariant suite"],
    },
    "solidity-auditor": {
        "name": "Solidity Auditor",
        "emoji": "🔍",
        "description": "Solidity AI security audit - hundreds of Critical/High vulnerabilities found",
        "triggers": ["audit", "check this contract", "review for security"],
    },
    "x-ray": {
        "name": "X-Ray",
        "emoji": "🩻",
        "description": "Pre-audit scan with threat model, invariants, entry points, and git analysis",
        "triggers": ["x-ray", "audit readiness", "readiness report", "pre-audit report", "prep this protocol", "protocol prep", "summarize this protocol"],
    },
}


def fetch_github(path: str = "") -> dict | list | None:
    """Fetch data from the GitHub API for the pashov/skills repo."""
    url = f"{GITHUB_API}/contents/{path}" if path else f"{GITHUB_API}/contents/"
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        return resp.json()
    except (requests.RequestException, ValueError) as exc:
        logger.warning("GitHub API request failed for %s: %s", url, exc)
        return None


def fetch_raw(path: str) -> str | None:
    """Fetch raw file content from the pashov/skills repo."""
    url = f"{GITHUB_RAW}/{path}"
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        return resp.text
    except (requests.RequestException, ValueError) as exc:
        logger.warning("GitHub raw request failed for %s: %s", url, exc)
        return None


def get_skill_version(skill: str) -> str | None:
    """Get the VERSION file content for a skill."""
    content = fetch_raw(f"{skill}/VERSION")
    return content.strip() if content else None


def get_repo_info() -> dict | None:
    """Get repository metadata."""
    try:
        resp = requests.get(GITHUB_API, timeout=10)
        resp.raise_for_status()
        return resp.json()
    except (requests.RequestException, ValueError) as exc:
        logger.warning("GitHub repo info request failed: %s", exc)
        return None


# ---------------------------------------------------------------------------
# Solidity security scanner (rule-based)
# ---------------------------------------------------------------------------
SOLIDITY_PATTERNS = [
    {
        "name": "Reentrancy",
        "severity": "HIGH",
        "pattern": r"(?:\.call\{value:|\.transfer\(|\.send\()",
        "description": "External calls to untrusted contracts. Consider using checks-effects-interactions pattern or a reentrancy guard.",
        "suggestion": "Use OpenZeppelin's ReentrancyGuard or apply the checks-effects-interactions pattern.",
    },
    {
        "name": "Unchecked External Call",
        "severity": "MEDIUM",
        "pattern": r"\.call\s*(?:\{[^}]*\})?\s*\(",
        "description": "Low-level .call() without proper return value handling. Always check the boolean return value.",
        "suggestion": "Check the return value: (bool success, bytes memory data) = addr.call(...); require(success);",
    },
    {
        "name": "Integer Overflow/Underflow",
        "severity": "MEDIUM",
        "pattern": r"(?:\+\+|--|\+=|-=|\*=|/=)",
        "description": "Arithmetic operations that may overflow/underflow. Solidity 0.8+ has built-in checks, but unchecked blocks can bypass them.",
        "suggestion": "Ensure Solidity ^0.8.0 is used, or use SafeMath for older versions. Review unchecked blocks carefully.",
    },
    {
        "name": "Timestamp Dependence",
        "severity": "LOW",
        "pattern": r"block\.timestamp|now\b",
        "description": "Use of block.timestamp for critical logic. Miners can manipulate timestamps within a small range.",
        "suggestion": "Avoid using block.timestamp for critical decisions. Use it only for time-based events with tolerance.",
    },
    {
        "name": "Block Number Dependence",
        "severity": "LOW",
        "pattern": r"block\.number",
        "description": "Use of block.number for time-based logic. Block times vary, making this unreliable.",
        "suggestion": "Use block.timestamp instead of block.number for time-based logic.",
    },
    {
        "name": "tx.origin Authentication",
        "severity": "HIGH",
        "pattern": r"tx\.origin",
        "description": "Using tx.origin for authentication is vulnerable to phishing attacks.",
        "suggestion": "Use msg.sender instead of tx.origin for authentication.",
    },
    {
        "name": "Delegatecall",
        "severity": "HIGH",
        "pattern": r"delegatecall\s*\(",
        "description": "Delegatecall executes code in the caller's context. This is extremely dangerous if the target is untrusted.",
        "suggestion": "Ensure the delegatecall target is a trusted, immutable address. Consider using a proxy pattern with care.",
    },
    {
        "name": "Selfdestruct",
        "severity": "HIGH",
        "pattern": r"selfdestruct\s*\(|suicide\s*\(",
        "description": "selfdestruct can destroy the contract and force-send ETH. This is dangerous and can break the contract.",
        "suggestion": "Avoid selfdestruct unless absolutely necessary. Consider a pause/emergency-stop pattern instead.",
    },
    {
        "name": "Uninitialized Storage Pointer",
        "severity": "HIGH",
        "pattern": r"(?:struct\s+\w+\s+)(\w+)\s*;",
        "description": "Uninitialized storage pointers can overwrite arbitrary storage slots.",
        "suggestion": "Always initialize storage variables or use memory for local structs.",
    },
    {
        "name": "Denial of Service (Gas Limit)",
        "severity": "MEDIUM",
        "pattern": r"for\s*\([^)]*;\s*[^)]*;\s*[^)]*\)\s*\{[^}]*\.(?:transfer|send|call)\s*\(",
        "description": "Looping over arrays with external calls can cause gas limit DoS.",
        "suggestion": "Use pull-over-push pattern for payments. Allow users to withdraw individually.",
    },
    {
        "name": "Unprotected Withdrawal",
        "severity": "HIGH",
        "pattern": r"function\s+\w+\s*\([^)]*\)\s*(?:public|external)[^{]*\{[^}]*\.(?:transfer|send|call)\s*\{value:",
        "description": "Withdrawal function may lack access control. Ensure only authorized users can withdraw funds.",
        "suggestion": "Add onlyOwner or appropriate access control modifiers to withdrawal functions.",
    },
    {
        "name": "Hardcoded Address",
        "severity": "LOW",
        "pattern": r"0x[0-9a-fA-F]{40}",
        "description": "Hardcoded contract addresses can become stale or incorrect across deployments.",
        "suggestion": "Use constructor parameters or a registry pattern for contract addresses.",
    },
    {
        "name": "Unchecked Return Value",
        "severity": "MEDIUM",
        "pattern": r"(?:\.transfer\(|\.send\()",
        "description": "transfer/send return values are not checked. If the call fails, the transaction continues silently.",
        "suggestion": "Use call{value: x}() with require(success) or use OpenZeppelin's SafeERC20.",
    },
    {
        "name": "Floating Pragma",
        "severity": "LOW",
        "pattern": r"pragma\s+solidity\s+[^;]*\^",
        "description": "Floating pragma (^) allows the contract to compile with different compiler versions, potentially introducing bugs.",
        "suggestion": "Pin the pragma to a specific version, e.g., pragma solidity 0.8.20;",
    },
    {
        "name": "Unchecked Array Length",
        "severity": "MEDIUM",
        "pattern": r"\.length\s*[+\-*/]",
        "description": "Array length arithmetic without bounds checking could lead to out-of-bounds access.",
        "suggestion": "Always validate array indices and lengths before access.",
    },
]


def scan_solidity(code: str) -> list[dict]:
    """Scan Solidity code for common vulnerability patterns."""
    findings = []
    for pattern in SOLIDITY_PATTERNS:
        matches = re.findall(pattern["pattern"], code, re.IGNORECASE | re.DOTALL)
        if matches:
            findings.append({
                "name": pattern["name"],
                "severity": pattern["severity"],
                "count": len(matches),
                "description": pattern["description"],
                "suggestion": pattern["suggestion"],
            })
    return findings


def format_scan_results(findings: list[dict]) -> str:
    """Format scan results into a readable message."""
    if not findings:
        return "✅ No common vulnerability patterns detected in the provided code.\n\n"
    lines = []
    for f in findings:
        lines.append(f"⚠️ **{f['name']}** ({f['severity']}) - {f['count']} occurrence(s)")
        lines.append(f"   {f['description']}")
        lines.append(f"   💡 {f['suggestion']}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Command handlers
# ---------------------------------------------------------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "🛡️ **Pashov Skills Bot**\n\n"
        "Your gateway to the [Pashov Audit Group Skills](https://github.com/pashov/skills) — "
        "AI-powered Solidity security tools.\n\n"
        "**Available Skills:**\n"
        "🧪 `/skill fizz` - Generate Echidna/Medusa fuzz suites\n"
        "🔍 `/skill solidity-auditor` - Solidity AI security audit\n"
        "🩻 `/skill x-ray` - Pre-audit scan with threat model\n\n"
        "**Commands:**\n"
        "/skills - List all available skills\n"
        "/skill <name> - Get details about a skill\n"
        "/audit <code> - Scan Solidity code for vulnerabilities\n"
        "/install - Installation instructions\n"
        "/version - Check latest version\n"
        "/about - About the Pashov Audit Group\n"
        "/help - Show this help",
        parse_mode="Markdown",
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await start(update, context)


async def list_skills(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """List all available skills from the repo."""
    repo = get_repo_info()
    lines = ["📚 **Available Skills**\n"]
    for key, meta in SKILLS_META.items():
        version = get_skill_version(key)
        version_str = f" (v{version})" if version else ""
        lines.append(f"{meta['emoji']} **{meta['name']}**{version_str}")
        lines.append(f"   {meta['description']}")
        lines.append(f"   Trigger: `{', '.join(meta['triggers'][:3])}`")
        lines.append("")
    if repo:
        lines.append(f"📦 Repo: [{GITHUB_REPO}]({repo.get('html_url', f'https://github.com/{GITHUB_REPO}')})")
        lines.append(f"⭐ Stars: {repo.get('stargazers_count', 'N/A')} | 🍴 Forks: {repo.get('forks_count', 'N/A')}")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def skill_detail(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Get details about a specific skill."""
    if not context.args:
        await update.message.reply_text(
            "Usage: /skill <name>\n\n"
            "Available skills: fizz, solidity-auditor, x-ray"
        )
        return

    skill_name = context.args[0].lower().strip()
    if skill_name not in SKILLS_META:
        await update.message.reply_text(
            f"❌ Unknown skill: '{skill_name}'\n\n"
            "Available skills: fizz, solidity-auditor, x-ray"
        )
        return

    meta = SKILLS_META[skill_name]
    version = get_skill_version(skill_name)
    readme = fetch_raw(f"{skill_name}/README.md")

    lines = [
        f"{meta['emoji']} **{meta['name']}**",
        f"📝 {meta['description']}",
        f"📌 Version: {version or 'N/A'}",
        "",
        "**Trigger phrases:**",
    ]
    for t in meta["triggers"]:
        lines.append(f"  • `{t}`")
    lines.append("")
    lines.append("**Install:**")
    lines.append(f"`Install https://github.com/{GITHUB_REPO}/ and run {skill_name} on the codebase`")
    lines.append("")
    lines.append(f"📖 [View on GitHub](https://github.com/{GITHUB_REPO}/tree/main/{skill_name})")

    if readme:
        # Extract a brief summary from the README
        summary_lines = [l for l in readme.split("\n") if l.strip() and not l.startswith("#")][:5]
        if summary_lines:
            lines.append("")
            lines.append("**Overview:**")
            lines.append(" ".join(summary_lines)[:500])

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def install_instructions(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show installation instructions."""
    await update.message.reply_text(
        "📦 **Installation Instructions**\n\n"
        "The Pashov skills are designed for AI coding assistants "
        "(Claude Code, Cursor, Codex, GitHub Copilot, Windsurf).\n\n"
        "**To install and use:**\n\n"
        "1. Install the skills repo:\n"
        f"   `Install https://github.com/{GITHUB_REPO}/`\n\n"
        "2. Run a skill on your codebase:\n"
        "   • `run an x-ray on the codebase`\n"
        "   • `run the solidity auditor with all the different agents possible on *specified files*`\n"
        "   • `run fizz on the codebase`\n\n"
        "3. Update to latest version:\n"
        "   `update skills to latest version`\n\n"
        "**Supported platforms:**\n"
        "• Claude Code\n"
        "• Cursor\n"
        "• Codex\n"
        "• GitHub Copilot\n"
        "• Windsurf\n\n"
        f"🔗 [GitHub Repository](https://github.com/{GITHUB_REPO})",
        parse_mode="Markdown",
    )


async def check_version(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Check the latest version of the skills."""
    lines = ["🔄 **Skill Versions**\n"]
    for key, meta in SKILLS_META.items():
        version = get_skill_version(key)
        lines.append(f"{meta['emoji']} {meta['name']}: v{version or 'N/A'}")
    lines.append("")
    lines.append(f"🔗 [Check for updates](https://github.com/{GITHUB_REPO})")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def about(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """About the Pashov Audit Group."""
    await update.message.reply_text(
        "🏢 **About Pashov Audit Group**\n\n"
        "Pashov Audit Group is a smart contract security firm specializing in "
        "Solidity audits. They've found hundreds of Critical/High vulnerabilities "
        "across DeFi protocols.\n\n"
        "**This bot** provides an interface to their open-source AI skills:\n"
        "• 🧪 **Fizz** - Automated fuzz suite generation\n"
        "• 🔍 **Solidity Auditor** - AI-powered security audits\n"
        "• 🩻 **X-Ray** - Pre-audit protocol analysis\n\n"
        "**Links:**\n"
        "🌐 [Website](https://www.pashov.com/)\n"
        "💬 [Telegram](https://t.me/pashovkrum)\n"
        "🐦 [X/Twitter](https://x.com/PashovAuditGrp)\n"
        "🎮 [Discord](https://discord.com/invite/pashovauditgroup)\n"
        f"📦 [GitHub](https://github.com/{GITHUB_REPO})",
        parse_mode="Markdown",
    )


async def audit_code(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Scan Solidity code for common vulnerabilities."""
    code = " ".join(context.args).strip()

    if not code:
        await update.message.reply_text(
            "🔍 **Solidity Security Scanner**\n\n"
            "Usage: `/audit <solidity_code>`\n\n"
            "Example:\n"
            "`/audit function withdraw(uint amount) public { msg.sender.call{value: amount}(\"\"); }`\n\n"
            "This performs a rule-based scan for common vulnerability patterns. "
            "For a full professional audit, use the [Solidity Auditor](https://github.com/pashov/skills) skill."
        )
        return

    if len(code) > 4000:
        await update.message.reply_text("⚠️ Code is too long. Please keep it under 4000 characters.")
        return

    findings = scan_solidity(code)
    result = format_scan_results(findings)

    lines = [
        "🔍 **Solidity Security Scan**\n",
        result,
        "---",
        "⚠️ *This is a rule-based heuristic scan and not a substitute for a professional audit.*",
        f"🔗 For a full audit, use the [Solidity Auditor](https://github.com/{GITHUB_REPO}) skill.",
    ]
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def unknown(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Sorry, I didn't understand that. Use /help to see available commands."
    )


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
    app.add_handler(CommandHandler("skills", list_skills))
    app.add_handler(CommandHandler("skill", skill_detail))
    app.add_handler(CommandHandler("install", install_instructions))
    app.add_handler(CommandHandler("version", check_version))
    app.add_handler(CommandHandler("about", about))
    app.add_handler(CommandHandler("audit", audit_code))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, unknown))

    logger.info("Bot started. Press Ctrl+C to stop.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()