"""
main.py — Entry point for the daily economic briefing agent.

Usage:
    python -m agent.main                   # today's briefing
    python -m agent.main --date 2026-05-20 # specific date (for backfill)
    python -m agent.main --force           # re-run even if briefing exists
"""

import argparse
import logging
import os
import sys
from datetime import date, datetime

from dotenv import load_dotenv

from agent.firebase_client import FirebaseClient
from agent.html_renderer import render_html
from agent.news_agent import NewsAgent

# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def parse_args():
    parser = argparse.ArgumentParser(description="Generate daily economic briefing")
    parser.add_argument(
        "--date",
        type=str,
        default=None,
        help="Target date in YYYY-MM-DD format (default: today)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-generate even if a briefing already exists for this date",
    )
    return parser.parse_args()


def main():
    load_dotenv()  # picks up .env when running locally; no-op in GitHub Actions

    args = parse_args()

    # ── Resolve target date ───────────────────────────────────────────────
    if args.date:
        try:
            target_date = datetime.strptime(args.date, "%Y-%m-%d").date()
        except ValueError:
            logger.error(f"Invalid date format: '{args.date}'. Use YYYY-MM-DD.")
            sys.exit(1)
    else:
        target_date = date.today()

    logger.info(f"Target date: {target_date.isoformat()}")

    # ── API keys ─────────────────────────────────────────────────────────
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY")
    tavily_key    = os.environ.get("TAVILY_API_KEY")

    if not anthropic_key:
        logger.error("ANTHROPIC_API_KEY not set")
        sys.exit(1)
    if not tavily_key:
        logger.error("TAVILY_API_KEY not set")
        sys.exit(1)

    # ── Firebase check ────────────────────────────────────────────────────
    fb = FirebaseClient()

    if not args.force and fb.briefing_exists(target_date):
        logger.info(f"Briefing already exists for {target_date.isoformat()} — skipping.")
        logger.info("Use --force to re-generate.")
        sys.exit(0)

    # ── Run agent ─────────────────────────────────────────────────────────
    logger.info("Starting news agent…")
    agent = NewsAgent(
        anthropic_api_key=anthropic_key,
        tavily_api_key=tavily_key,
    )

    try:
        briefing = agent.generate_briefing(target_date=target_date)
    except Exception as e:
        logger.error(f"Agent failed: {e}")
        sys.exit(1)

    logger.info("Briefing JSON generated successfully")

    # ── Render HTML ───────────────────────────────────────────────────────
    logger.info("Rendering HTML newsletter…")
    html = render_html(briefing, generated_date=target_date)

    # ── Save to Firebase ──────────────────────────────────────────────────
    logger.info("Saving to Firebase…")
    try:
        html_url = fb.save_briefing(briefing=briefing, html=html, target_date=target_date)
    except Exception as e:
        logger.error(f"Firebase save failed: {e}")
        sys.exit(1)

    logger.info("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    logger.info(f"✓ Briefing for {target_date.isoformat()} complete")
    logger.info(f"  HTML → {html_url}")
    logger.info("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")


if __name__ == "__main__":
    main()
