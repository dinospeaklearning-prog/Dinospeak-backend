"""Secure interactive terminal setup for DinoSpeak's Free-Tier Gemini API integration.

Uses the official google-genai SDK to query ListModels, filter for Free-Tier
eligible multimodal Flash models supporting `generateContent`, verify the selected
model using sufficient output tokens + HTTP 503 backoff retries, and persist
GEMINI_API_KEY and GEMINI_MODEL in backend/.env while preserving all existing settings.

Usage (from d:\\DinoSpeak\\backend):
    d:\\DinoSpeak\\backend\\.venv\\Scripts\\python.exe scripts\\setup_gemini.py
"""

import getpass
from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import get_settings  # noqa: E402
from app.services.gemini_client import (  # noqa: E402
    GeminiModelInfo,
    list_gemini_models,
    rank_free_tier_models,
    verify_gemini_connection,
)


def _upsert_env_preserve_all(env_path: Path, updates: dict[str, str]) -> None:
    """Update or append specific keys in .env without modifying any other variables."""
    lines: list[str] = []
    if env_path.exists():
        lines = env_path.read_text(encoding="utf-8").splitlines()

    updated_lines: list[str] = []
    seen: set[str] = set()
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            updated_lines.append(line)
            continue
        key = stripped.split("=", 1)[0].strip()
        if key in updates:
            updated_lines.append(f"{key}={updates[key]}")
            seen.add(key)
        else:
            updated_lines.append(line)

    for key, value in updates.items():
        if key not in seen:
            updated_lines.append(f"{key}={value}")

    env_path.write_text("\n".join(updated_lines).rstrip() + "\n", encoding="utf-8")


def _choose_model_interactively(candidates: list[GeminiModelInfo]) -> GeminiModelInfo:
    top = candidates[:8]
    print("\nDiscovered Free-Tier eligible models (`generateContent` / text + PDF):")
    for idx, item in enumerate(top, start=1):
        rec = " [Recommended]" if idx == 1 else ""
        ctx = f" | input tokens: {item.input_token_limit:,}" if item.input_token_limit else ""
        print(f"  {idx}. {item.model_id} ({item.display_name}{ctx}){rec}")

    choice = input(
        f"\nPress Enter to verify Recommended (#1: {top[0].model_id}), or choose 1-{len(top)}: "
    ).strip()
    if choice.isdigit():
        num = int(choice)
        if 1 <= num <= len(top):
            return top[num - 1]
    return top[0]


def main() -> int:
    print("============================================================")
    print("DinoSpeak Gemini Free-Tier API Setup (google-genai SDK)")
    print("============================================================")
    print("Storage  : backend/.env (excluded from Git via .gitignore)")
    print("Billing  : Free Tier only (billing stays disabled)")
    print("Security : Hidden input; API key is never echoed or logged.\n")

    api_key = getpass.getpass("Gemini API Key (hidden): ").strip()
    if len(api_key) < 20 or any(ch.isspace() for ch in api_key):
        print("Error: Enter a valid Gemini API key (no spaces, at least 20 characters).")
        return 1

    print("\nListing Free-Tier compatible models via google-genai SDK...")
    listed = list_gemini_models(api_key=api_key)
    if not listed.ok:
        print(f"ListModels Failed [{listed.error_code}]: {listed.message}")
        print("Nothing was saved to backend/.env.")
        return 1

    candidates = rank_free_tier_models(listed.models)
    if not candidates:
        print("Error: No Free-Tier eligible Gemini Flash models with PDF support were found for this key.")
        return 1

    selected = _choose_model_interactively(candidates)
    print(
        f"\nVerifying '{selected.model_id}' using google-genai SDK "
        "(256 output tokens + automatic HTTP 503 backoff retries)..."
    )
    result = verify_gemini_connection(api_key=api_key, model=selected.model_id)

    if not result.ok:
        print(f"\nLive Verification Failed [{result.error_code}]: {result.message}")
        if result.diagnostic:
            print(f"Sanitized Diagnostics: {result.diagnostic}")
        if result.error_code == "quota_exceeded":
            save_anyway = input(
                f"Free-tier rate limit reached on '{selected.model_id}'. Save GEMINI_API_KEY & GEMINI_MODEL={selected.model_id} anyway? [y/N]: "
            ).strip().lower()
            if save_anyway not in {"y", "yes"}:
                print("Cancelled. Existing backend/.env preserved.")
                return 1
        else:
            print("API key was NOT saved because live verification did not succeed.")
            return 1

    verified_model = result.model_used or selected.model_id
    env_path = BACKEND_ROOT / ".env"
    _upsert_env_preserve_all(
        env_path,
        updates={
            "GEMINI_API_KEY": api_key,
            "GEMINI_MODEL": verified_model,
        },
    )
    get_settings.cache_clear()

    print("\nGemini Setup Complete:")
    print("- GEMINI_API_KEY : Saved securely in backend/.env (value hidden)")
    print(f"- GEMINI_MODEL   : {verified_model}")
    print("- Other .env vars: Preserved untouched (including DATABASE_URL)")
    if result.ok:
        print(
            f"- Live SDK Check : HTTP 200 OK | finish_reason={result.finish_reason or 'STOP'} | "
            f"reply preview={result.text!r}"
        )
    else:
        print(f"- Live SDK Check : Saved under Free-Tier quota warning (HTTP {result.status_code})")
    print("\nConfirm in chat so we reload the backend server with the verified configuration.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
