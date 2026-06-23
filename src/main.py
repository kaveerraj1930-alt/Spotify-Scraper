import os
import sys
import logging

# Reconfigure stdout/stderr encoding to handle unicode emojis on Windows consoles
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if hasattr(sys.stderr, "reconfigure"):
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from scrapers import (
    scrape_google_play,
    scrape_apple_app_store,
    scrape_trustpilot,
    scrape_reddit
)
from sheets import (
    get_sheets_client,
    get_worksheet,
    initialize_worksheet,
    get_existing_ids,
    append_reviews
)

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("spotify_scraper.main")

def main():
    logger.info("==========================================")
    logger.info("Starting Spotify Daily Reviews Scraper Run")
    logger.info("==========================================")

    # 1. Read configuration from environment variables
    spreadsheet_id = os.environ.get("SPREADSHEET_ID")
    worksheet_name = os.environ.get("WORKSHEET_NAME", "Sheet1")
    dry_run_env = os.environ.get("DRY_RUN", "false").lower()
    dry_run = dry_run_env in ("true", "1", "yes")

    if not spreadsheet_id and not dry_run:
        logger.error("Error: Environment variable 'SPREADSHEET_ID' is not set.")
        logger.error("Please provide the Google Sheet Title or Sheet Key (ID) in SPREADSHEET_ID.")
        logger.error("To test without Google Sheets, run with DRY_RUN=true.")
        sys.exit(1)

    # 2. Connect to Google Sheets (unless running in Dry-run)
    worksheet = None
    existing_ids = set()

    if not dry_run:
        try:
            client = get_sheets_client()
            if client:
                worksheet = get_worksheet(client, spreadsheet_id, worksheet_name)
                initialize_worksheet(worksheet)
                # Fetch recent IDs to deduplicate (default limit: last 1000 reviews)
                existing_ids = get_existing_ids(worksheet, limit=1000)
            else:
                logger.warning("No credentials found. Switching to DRY-RUN mode.")
                dry_run = True
        except Exception as e:
            logger.error(f"Initialization error during Google Sheets connection: {e}")
            logger.error("Run aborted to prevent data loss. Check credentials and permissions.")
            sys.exit(1)
    else:
        logger.info("Running in DRY-RUN mode. Reviews will be displayed on stdout but not written to Sheets.")

    # 3. Gather reviews from all 4 sources
    # We run each in a try-except block so that one failing source doesn't block the rest
    all_scraped_reviews = []
    
    # --- Source 1: Google Play Store ---
    try:
        gp_reviews = scrape_google_play(count=50)
        all_scraped_reviews.extend(gp_reviews)
    except Exception as e:
        logger.error(f"Unhappy path in Google Play Scraper execution: {e}")

    # --- Source 2: Apple App Store ---
    try:
        as_reviews = scrape_apple_app_store(count=50)
        all_scraped_reviews.extend(as_reviews)
    except Exception as e:
        logger.error(f"Unhappy path in Apple App Store Scraper execution: {e}")

    # --- Source 3: Trustpilot ---
    try:
        tp_reviews = scrape_trustpilot(count=20)
        all_scraped_reviews.extend(tp_reviews)
    except Exception as e:
        logger.error(f"Unhappy path in Trustpilot Scraper execution: {e}")

    # --- Source 4: Reddit ---
    try:
        rd_reviews = scrape_reddit(count=20)
        all_scraped_reviews.extend(rd_reviews)
    except Exception as e:
        logger.error(f"Unhappy path in Reddit Scraper execution: {e}")

    logger.info(f"Scraping complete. Total raw reviews harvested: {len(all_scraped_reviews)}")

    # 4. Deduplicate reviews in memory
    unique_new_reviews = []
    skipped_duplicates = 0

    for r in all_scraped_reviews:
        review_id = r.get("review_id")
        if not review_id:
            continue
        
        # Check against database existing IDs and in-flight duplicates
        if review_id in existing_ids:
            skipped_duplicates += 1
        else:
            unique_new_reviews.append(r)
            # Add to set so duplicate ids in the current scrape run are filtered out too
            existing_ids.add(review_id)

    logger.info(f"Deduplication summary: Skipped {skipped_duplicates} duplicate(s). Found {len(unique_new_reviews)} new review(s).")

    # 5. Append new reviews
    if unique_new_reviews:
        try:
            append_reviews(worksheet, unique_new_reviews)
        except Exception as e:
            logger.error(f"Failed to append reviews to Google Sheet: {e}")
            sys.exit(1)
    else:
        logger.info("Zero new reviews to add. Google Sheet is up to date.")

    logger.info("==========================================")
    logger.info("Spotify Daily Reviews Scraper Run Complete")
    logger.info("==========================================")

if __name__ == "__main__":
    main()
