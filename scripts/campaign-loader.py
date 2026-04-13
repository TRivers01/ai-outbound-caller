"""
AI Outbound Caller - Campaign Loader

Reads a CSV of prospects and initiates outbound calls via the Vapi API.
Each prospect gets a personalized AI call with their name, company, and
industry injected into the agent's conversation context.

Usage:
    python campaign-loader.py --csv prospects.csv --assistant-id asst_your_id
    python campaign-loader.py --csv prospects.csv --assistant-id asst_your_id --dry-run
    python campaign-loader.py --csv prospects.csv --assistant-id asst_your_id --delay 45

Requirements:
    pip install requests python-dotenv

CSV format:
    name,phone,email,company,industry,notes,source
    Jane Smith,+15551234567,jane@acme.com,Acme Dental,dental,Filled out form,website
"""

import csv
import os
import sys
import time
import json
import argparse
import logging
from datetime import datetime

try:
    import requests
except ImportError:
    print("Error: 'requests' package is required. Install with: pip install requests")
    sys.exit(1)

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # dotenv is optional; env vars can be set directly

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

VAPI_API_KEY = os.getenv("VAPI_API_KEY", "your_vapi_api_key_here")
VAPI_BASE_URL = os.getenv("VAPI_BASE_URL", "https://api.vapi.ai")
VAPI_PHONE_NUMBER_ID = os.getenv("VAPI_PHONE_NUMBER_ID", "your_phone_number_id_here")
DEFAULT_ASSISTANT_ID = os.getenv("VAPI_ASSISTANT_ID", "your_assistant_id_here")
WEBHOOK_URL = os.getenv("WEBHOOK_URL", "https://your-n8n-instance.com/webhook/outbound-call-events")
BUSINESS_NAME = os.getenv("BUSINESS_NAME", "Your Business Name")
AGENT_NAME = os.getenv("AGENT_NAME", "Alex")
DEMO_LINK = os.getenv("DEMO_LINK", "https://yourdomain.com/demo")
BOOKING_LINK = os.getenv("BOOKING_LINK", "https://cal.com/your-link")

# Calling window (24-hour format, prospect's local time would need timezone handling)
CALLING_HOURS_START = int(os.getenv("CALLING_HOURS_START", "9"))
CALLING_HOURS_END = int(os.getenv("CALLING_HOURS_END", "20"))

# Rate limiting
DEFAULT_DELAY_SECONDS = 30
MAX_RETRIES = 2
RETRY_DELAY_SECONDS = 60

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Vapi API Client
# ---------------------------------------------------------------------------


def create_outbound_call(
    phone_number: str,
    assistant_id: str,
    prospect_data: dict,
) -> dict:
    """
    Create an outbound call via the Vapi API.

    Args:
        phone_number: Prospect's phone number in E.164 format (+1234567890).
        assistant_id: Vapi assistant ID to use for the call.
        prospect_data: Dict with prospect info to inject into the call context.

    Returns:
        API response as a dict, or error dict on failure.
    """
    url = f"{VAPI_BASE_URL}/call/phone"

    headers = {
        "Authorization": f"Bearer {VAPI_API_KEY}",
        "Content-Type": "application/json",
    }

    # Build the assistant overrides with prospect-specific context
    assistant_overrides = {
        "variableValues": {
            "prospect_name": prospect_data.get("name", "there"),
            "prospect_company": prospect_data.get("company", "your company"),
            "industry": prospect_data.get("industry", "general"),
            "personalization_note": prospect_data.get("notes", "you might benefit from our services"),
            "business_name": BUSINESS_NAME,
            "agent_name": AGENT_NAME,
            "demo_link": DEMO_LINK,
            "booking_link": BOOKING_LINK,
        },
    }

    payload = {
        "assistantId": assistant_id,
        "assistantOverrides": assistant_overrides,
        "phoneNumberId": VAPI_PHONE_NUMBER_ID,
        "customer": {
            "number": phone_number,
            "name": prospect_data.get("name", ""),
        },
        "metadata": {
            "campaign_id": prospect_data.get("campaign_id", "manual"),
            "prospect_email": prospect_data.get("email", ""),
            "prospect_company": prospect_data.get("company", ""),
            "prospect_industry": prospect_data.get("industry", ""),
            "source": prospect_data.get("source", "csv-import"),
            "loaded_at": datetime.utcnow().isoformat(),
        },
    }

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=30)

            if response.status_code == 201 or response.status_code == 200:
                result = response.json()
                logger.info(
                    "Call created: %s -> %s (call_id: %s)",
                    prospect_data.get("name", "Unknown"),
                    phone_number,
                    result.get("id", "unknown"),
                )
                return {"success": True, "call_id": result.get("id"), "data": result}

            elif response.status_code == 429:
                logger.warning(
                    "Rate limited by Vapi API. Waiting %d seconds before retry %d/%d...",
                    RETRY_DELAY_SECONDS,
                    attempt,
                    MAX_RETRIES,
                )
                time.sleep(RETRY_DELAY_SECONDS)
                continue

            else:
                logger.error(
                    "Vapi API error (status %d): %s",
                    response.status_code,
                    response.text[:500],
                )
                return {
                    "success": False,
                    "error": f"HTTP {response.status_code}",
                    "detail": response.text[:500],
                }

        except requests.exceptions.Timeout:
            logger.error("Vapi API request timed out (attempt %d/%d)", attempt, MAX_RETRIES)
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY_SECONDS)
                continue
            return {"success": False, "error": "timeout"}

        except requests.exceptions.RequestException as exc:
            logger.error("Request failed: %s", str(exc))
            return {"success": False, "error": str(exc)}

    return {"success": False, "error": "max_retries_exceeded"}


# ---------------------------------------------------------------------------
# CSV Processing
# ---------------------------------------------------------------------------


def validate_phone(phone: str) -> str | None:
    """Basic phone number validation. Returns cleaned number or None."""
    cleaned = phone.strip().replace(" ", "").replace("-", "").replace("(", "").replace(")", "")
    if not cleaned.startswith("+"):
        if len(cleaned) == 10:
            cleaned = "+1" + cleaned
        elif len(cleaned) == 11 and cleaned.startswith("1"):
            cleaned = "+" + cleaned
        else:
            return None
    if len(cleaned) < 11 or len(cleaned) > 15:
        return None
    return cleaned


def load_prospects(csv_path: str) -> list[dict]:
    """Load and validate prospects from a CSV file."""
    if not os.path.exists(csv_path):
        logger.error("CSV file not found: %s", csv_path)
        sys.exit(1)

    prospects = []
    skipped = 0

    with open(csv_path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)

        # Validate required columns
        if not reader.fieldnames:
            logger.error("CSV file is empty or has no headers")
            sys.exit(1)

        required_cols = {"name", "phone"}
        missing = required_cols - set(col.strip().lower() for col in reader.fieldnames)
        if missing:
            logger.error("CSV missing required columns: %s", ", ".join(missing))
            sys.exit(1)

        for i, row in enumerate(reader, start=2):  # start=2 because row 1 is headers
            # Normalize keys to lowercase
            row = {k.strip().lower(): v.strip() for k, v in row.items()}

            name = row.get("name", "").strip()
            phone = row.get("phone", "").strip()

            if not name or not phone:
                logger.warning("Row %d: Missing name or phone, skipping", i)
                skipped += 1
                continue

            cleaned_phone = validate_phone(phone)
            if not cleaned_phone:
                logger.warning("Row %d: Invalid phone number '%s', skipping", i, phone)
                skipped += 1
                continue

            prospects.append({
                "name": name,
                "phone": cleaned_phone,
                "email": row.get("email", ""),
                "company": row.get("company", ""),
                "industry": row.get("industry", "general"),
                "notes": row.get("notes", ""),
                "source": row.get("source", "csv-import"),
            })

    logger.info("Loaded %d valid prospects (%d skipped)", len(prospects), skipped)
    return prospects


# ---------------------------------------------------------------------------
# Campaign Runner
# ---------------------------------------------------------------------------


def run_campaign(
    prospects: list[dict],
    assistant_id: str,
    delay: int = DEFAULT_DELAY_SECONDS,
    dry_run: bool = False,
    campaign_id: str | None = None,
) -> dict:
    """
    Run an outbound campaign for a list of prospects.

    Args:
        prospects: List of prospect dicts from load_prospects.
        assistant_id: Vapi assistant ID.
        delay: Seconds to wait between calls.
        dry_run: If True, log actions without making actual calls.
        campaign_id: Optional campaign identifier.

    Returns:
        Campaign results summary.
    """
    if not campaign_id:
        campaign_id = f"campaign-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}"

    results = {
        "campaign_id": campaign_id,
        "total_prospects": len(prospects),
        "calls_initiated": 0,
        "calls_failed": 0,
        "calls_skipped": 0,
        "started_at": datetime.utcnow().isoformat(),
        "call_ids": [],
        "errors": [],
    }

    logger.info("=" * 60)
    logger.info("Starting campaign: %s", campaign_id)
    logger.info("Total prospects: %d", len(prospects))
    logger.info("Assistant ID: %s", assistant_id)
    logger.info("Delay between calls: %d seconds", delay)
    logger.info("Dry run: %s", dry_run)
    logger.info("=" * 60)

    for i, prospect in enumerate(prospects, start=1):
        logger.info(
            "[%d/%d] Processing: %s (%s)",
            i,
            len(prospects),
            prospect["name"],
            prospect["phone"],
        )

        # Add campaign ID to prospect data
        prospect["campaign_id"] = campaign_id

        if dry_run:
            logger.info("  [DRY RUN] Would call %s at %s", prospect["name"], prospect["phone"])
            results["calls_initiated"] += 1
            continue

        # Make the call
        call_result = create_outbound_call(
            phone_number=prospect["phone"],
            assistant_id=assistant_id,
            prospect_data=prospect,
        )

        if call_result["success"]:
            results["calls_initiated"] += 1
            results["call_ids"].append(call_result.get("call_id"))
        else:
            results["calls_failed"] += 1
            results["errors"].append({
                "prospect": prospect["name"],
                "phone": prospect["phone"],
                "error": call_result.get("error"),
            })

        # Delay between calls (skip delay after last call)
        if i < len(prospects):
            logger.info("  Waiting %d seconds before next call...", delay)
            time.sleep(delay)

    results["finished_at"] = datetime.utcnow().isoformat()

    # Print summary
    logger.info("=" * 60)
    logger.info("Campaign Complete: %s", campaign_id)
    logger.info("  Calls initiated: %d", results["calls_initiated"])
    logger.info("  Calls failed: %d", results["calls_failed"])
    logger.info("  Calls skipped: %d", results["calls_skipped"])
    if results["errors"]:
        logger.info("  Errors:")
        for err in results["errors"]:
            logger.info("    - %s (%s): %s", err["prospect"], err["phone"], err["error"])
    logger.info("=" * 60)

    return results


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main():
    parser = argparse.ArgumentParser(
        description="Load prospects from CSV and initiate AI outbound calls via Vapi.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python campaign-loader.py --csv prospects.csv --assistant-id asst_abc123
  python campaign-loader.py --csv prospects.csv --assistant-id asst_abc123 --dry-run
  python campaign-loader.py --csv prospects.csv --assistant-id asst_abc123 --delay 45 --campaign-id dental-april
        """,
    )

    parser.add_argument(
        "--csv",
        required=True,
        help="Path to the prospect CSV file",
    )
    parser.add_argument(
        "--assistant-id",
        default=DEFAULT_ASSISTANT_ID,
        help=f"Vapi assistant ID (default: from env or {DEFAULT_ASSISTANT_ID})",
    )
    parser.add_argument(
        "--delay",
        type=int,
        default=DEFAULT_DELAY_SECONDS,
        help=f"Seconds between calls (default: {DEFAULT_DELAY_SECONDS})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate CSV and log actions without making actual calls",
    )
    parser.add_argument(
        "--campaign-id",
        default=None,
        help="Custom campaign identifier (default: auto-generated)",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Save campaign results to a JSON file",
    )

    args = parser.parse_args()

    # Validate API key
    if VAPI_API_KEY == "your_vapi_api_key_here" and not args.dry_run:
        logger.error(
            "VAPI_API_KEY is not set. Set it in .env or as an environment variable."
        )
        sys.exit(1)

    # Load prospects
    prospects = load_prospects(args.csv)

    if not prospects:
        logger.error("No valid prospects found in CSV. Exiting.")
        sys.exit(1)

    # Run campaign
    results = run_campaign(
        prospects=prospects,
        assistant_id=args.assistant_id,
        delay=args.delay,
        dry_run=args.dry_run,
        campaign_id=args.campaign_id,
    )

    # Save results if output path specified
    if args.output:
        with open(args.output, "w") as f:
            json.dump(results, f, indent=2)
        logger.info("Results saved to %s", args.output)


if __name__ == "__main__":
    main()
