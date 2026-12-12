import hashlib
import re
from zipfile import ZIP_DEFLATED, ZipFile

from agentvault.config import ROOT, Settings

TOP = (
    "pyproject.toml",
    "uv.lock",
    ".python-version",
    ".env.example",
    ".gitignore",
    "README.md",
    "START_HERE.md",
    "AGENTS.md",
    "BUILD_STATE.md",
    "FINAL_AUDIT.md",
    "data/.gitkeep",
    ".streamlit/config.toml",
)
TYPES = {
    "agentvault": {".py", ".json"},
    "dashboard": {".py"},
    "migrations": {".sql"},
    "docs": {".md"},
    "tests": {".py"},
    "scripts": {".py", ".ps1"},
}


def build():
    settings = Settings()
    secrets = [
        x.get_secret_value().encode()
        for x in (
            settings.agentvault_admin_token,
            settings.openrouter_api_key,
            settings.groq_api_key,
        )
        if x.get_secret_value()
    ]
    files = [ROOT / name for name in TOP]
    for folder, ext in TYPES.items():
        files.extend(
            p
            for p in (ROOT / folder).rglob("*")
            if p.suffix in ext and "__pycache__" not in p.parts
        )
    dest = ROOT / "dist/AgentVault_X_Complete_Project.zip"
    dest.parent.mkdir(exist_ok=True)
    temp = dest.with_suffix(".tmp")
    with ZipFile(temp, "w", ZIP_DEFLATED) as z:
        for p in sorted(files):
            if not p.resolve().is_relative_to(ROOT) or p.is_symlink():
                raise ValueError("Unsafe archive path")
            data = p.read_bytes()
            if any(secret in data for secret in secrets):
                raise ValueError("Configured credential detected")
            if re.search(rb"(?:gsk_|sk-or-v1-)[A-Za-z0-9_-]{18,}", data):
                raise ValueError("Possible provider secret")
            z.writestr("agent-vaultx/" + p.relative_to(ROOT).as_posix(), data)
    with ZipFile(temp) as z:
        if z.testzip() or len(z.namelist()) != len(files):
            raise ValueError("Invalid archive")
    temp.replace(dest)
    print(
        dest,
        dest.stat().st_size,
        "bytes",
        hashlib.sha256(dest.read_bytes()).hexdigest(),
        len(files),
        "entries",
    )


if __name__ == "__main__":
    build()
