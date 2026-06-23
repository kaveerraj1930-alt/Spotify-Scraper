import os
import json
import logging
import gspread
from oauth2client.service_account import ServiceAccountCredentials

# Configure logger
logger = logging.getLogger("spotify_scraper.sheets")

HEADERS = ["Source", "Review ID", "Date", "Author", "Rating", "Title", "Content", "App Version"]

def get_sheets_client():
    """Initializes and returns a gspread client using environment credentials or a local JSON file."""
    # 1. Try loading from environment variable (ideal for GitHub Actions)
    env_creds = os.environ.get("GCP_SERVICE_ACCOUNT_JSON")
    scope = ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"]
    
    if env_creds:
        try:
            logger.info("Initializing Google Sheets client from environment secret.")
            creds_dict = json.loads(env_creds)
            creds = ServiceAccountCredentials.from_json_keyfile_dict(creds_dict, scope)
            return gspread.authorize(creds)
        except Exception as e:
            logger.error(f"Error loading credentials from GCP_SERVICE_ACCOUNT_JSON env var: {e}")
            raise e
            
    # 2. Try loading from local file (ideal for local testing)
    local_path = "service_account.json"
    if os.path.exists(local_path):
        try:
            logger.info(f"Initializing Google Sheets client from local file: {local_path}")
            creds = ServiceAccountCredentials.from_json_keyfile_name(local_path, scope)
            return gspread.authorize(creds)
        except Exception as e:
            logger.error(f"Error loading credentials from local file {local_path}: {e}")
            raise e
            
    logger.warning("No Google Sheets credentials found. Operations will run in DRY-RUN mode.")
    return None

def get_worksheet(client, spreadsheet_identifier, worksheet_name="Sheet1"):
    """Opens a Google Spreadsheet by key/ID or by title, then returns the target worksheet."""
    if not client:
        return None
        
    try:
        # Attempt to open by unique key (ID) first
        logger.info(f"Opening spreadsheet by key/ID: {spreadsheet_identifier}")
        spreadsheet = client.open_by_key(spreadsheet_identifier)
    except Exception as e_key:
        logger.info(f"Key lookup failed ({e_key}). Attempting to open by title instead: {spreadsheet_identifier}")
        try:
            spreadsheet = client.open(spreadsheet_identifier)
        except Exception as e_title:
            error_msg = (
                f"Could not locate spreadsheet '{spreadsheet_identifier}'. "
                f"Ensure the spreadsheet is created and shared with the Service Account email address as 'Editor'. "
                f"Error: {e_title}"
            )
            logger.error(error_msg)
            raise ValueError(error_msg)
            
    try:
        # Open worksheet by name
        worksheet = spreadsheet.worksheet(worksheet_name)
        logger.info(f"Worksheet '{worksheet_name}' opened successfully.")
        return worksheet
    except gspread.exceptions.WorksheetNotFound:
        # If worksheet doesn't exist, create it
        logger.info(f"Worksheet '{worksheet_name}' not found. Creating it.")
        worksheet = spreadsheet.add_worksheet(title=worksheet_name, rows="1000", cols="8")
        return worksheet
    except Exception as e:
        logger.error(f"Error accessing worksheet: {e}")
        raise e

def initialize_worksheet(worksheet):
    """Ensures the sheet has the required column headers. Initializes them if empty."""
    if not worksheet:
        return
        
    try:
        # Check first row values
        first_row = worksheet.row_values(1)
        if not first_row or first_row != HEADERS:
            logger.info("Initializing/repairing worksheet headers.")
            # Clear everything and insert standard headers
            worksheet.clear()
            worksheet.append_row(HEADERS)
    except Exception as e:
        logger.error(f"Failed to initialize worksheet headers: {e}")
        raise e

def get_existing_ids(worksheet, limit=1000):
    """Reads review IDs from the worksheet's second column to run deduplication."""
    if not worksheet:
        return set()
        
    try:
        # Fetch the entire ID column (column 2 is Review ID)
        logger.info("Fetching existing review IDs from Google Sheet...")
        col_values = worksheet.col_values(2)
        
        # Skip header and limit search space for performance if sheet is huge
        if len(col_values) > 1:
            existing_ids = set(col_values[1:][-limit:])
            logger.info(f"Found {len(existing_ids)} existing review IDs for comparison.")
            return existing_ids
    except Exception as e:
        logger.warning(f"Error fetching existing review IDs: {e}. Proceeding with empty set.")
        
    return set()

def append_reviews(worksheet, new_reviews):
    """Formats and writes a batch of new review records to the Google Sheet."""
    if not worksheet:
        logger.info("[DRY-RUN] Printing review rows directly (no Google Sheet client initialized):")
        for idx, r in enumerate(new_reviews, 1):
            logger.info(f"[{idx}] Source: {r['source']} | ID: {r['review_id']} | Date: {r['date']} | Rating: {r['rating']} | Author: {r['author']}")
        return
        
    if not new_reviews:
        logger.info("No new reviews to write.")
        return
        
    rows_to_append = []
    for r in new_reviews:
        rows_to_append.append([
            r.get("source", ""),
            r.get("review_id", ""),
            r.get("date", ""),
            r.get("author", ""),
            r.get("rating", ""),
            r.get("title", ""),
            r.get("content", ""),
            r.get("app_version", "")
        ])
        
    try:
        logger.info(f"Appending {len(rows_to_append)} rows to Google Sheet...")
        # Batch write in a single API call to avoid Google API rate limits
        worksheet.append_rows(rows_to_append, value_input_option="USER_ENTERED")
        logger.info("Write operation completed successfully.")
    except Exception as e:
        logger.error(f"Failed to write rows to Google Sheets: {e}")
        raise e
