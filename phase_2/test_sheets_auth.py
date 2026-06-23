import os
import sys
import json
import logging
from datetime import datetime, timezone

# Add parent directory to path so we can import sheets logic if needed,
# but we write a self-contained test script here to isolate Phase 2.
import gspread
from oauth2client.service_account import ServiceAccountCredentials

# Configure logger
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("phase_2.test")

HEADERS = ["Source", "Review ID", "Date", "Author", "Rating", "Title", "Content", "App Version"]

def test_google_sheets_connection():
    logger.info("==========================================")
    logger.info("Starting Phase 2 Connection Verification")
    logger.info("==========================================")

    # 1. Retrieve the Spreadsheet ID
    # Look for env var first, fallback to checking local config
    spreadsheet_id = os.environ.get("SPREADSHEET_ID")
    if not spreadsheet_id:
        logger.error("Error: SPREADSHEET_ID environment variable is missing!")
        logger.error("Please run the script with: $env:SPREADSHEET_ID='your_sheet_id'")
        sys.exit(1)

    logger.info(f"Target Spreadsheet ID: {spreadsheet_id}")

    # 2. Check credentials source (local file or GitHub Secret env var)
    client = None
    scope = ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"]
    
    env_creds = os.environ.get("GCP_SERVICE_ACCOUNT_JSON")
    if env_creds:
        try:
            logger.info("Loading credentials from GCP_SERVICE_ACCOUNT_JSON env variable.")
            creds_dict = json.loads(env_creds)
            creds = ServiceAccountCredentials.from_json_keyfile_dict(creds_dict, scope)
            client = gspread.authorize(creds)
        except Exception as e:
            logger.error(f"Failed to authenticate using env secret: {e}")
            sys.exit(1)
            
    else:
        # Check standard locations for service_account.json
        local_paths = ["service_account.json", "../service_account.json", "phase_2/service_account.json"]
        found_path = None
        for path in local_paths:
            if os.path.exists(path):
                found_path = path
                break
                
        if found_path:
            try:
                logger.info(f"Loading credentials from local keyfile: {found_path}")
                creds = ServiceAccountCredentials.from_json_keyfile_name(found_path, scope)
                client = gspread.authorize(creds)
            except Exception as e:
                logger.error(f"Failed to authenticate using keyfile {found_path}: {e}")
                sys.exit(1)
        else:
            logger.error("Error: Credentials key not found!")
            logger.error("Please place your downloaded Service Account JSON key as 'service_account.json' in this folder or the project root.")
            sys.exit(1)

    # 3. Connect to target sheet
    try:
        logger.info("Attempting to open the Google Spreadsheet...")
        spreadsheet = client.open_by_key(spreadsheet_id)
        logger.info(f"Connected successfully! Title of spreadsheet: '{spreadsheet.title}'")
    except Exception as e:
        logger.error(f"Failed to open spreadsheet: {e}")
        logger.error("Ensure the spreadsheet key is correct and that your Service Account email")
        logger.error("is shared with the Google Sheet as an 'Editor'.")
        sys.exit(1)

    # 4. Open/Create the worksheet
    worksheet_name = "Sheet1"
    try:
        logger.info(f"Accessing worksheet '{worksheet_name}'...")
        worksheet = spreadsheet.worksheet(worksheet_name)
    except gspread.exceptions.WorksheetNotFound:
        logger.info(f"Worksheet '{worksheet_name}' not found. Creating it.")
        worksheet = spreadsheet.add_worksheet(title=worksheet_name, rows="1000", cols="8")
    except Exception as e:
        logger.error(f"Failed to access worksheet: {e}")
        sys.exit(1)

    # 5. Initialize headers if empty
    try:
        first_row = worksheet.row_values(1)
        if not first_row or first_row != HEADERS:
            logger.info("No valid column headers found. Initializing sheet structure...")
            worksheet.clear()
            worksheet.append_row(HEADERS, value_input_option="USER_ENTERED")
            logger.info("Headers populated successfully.")
    except Exception as e:
        logger.error(f"Failed to write sheet headers: {e}")
        sys.exit(1)

    # 6. Retrieve recent review IDs for deduplication
    try:
        logger.info("Reading existing review IDs to test deduplication search...")
        col_values = worksheet.col_values(2) # Column 2 is Review ID
        existing_ids = set(col_values[1:]) if len(col_values) > 1 else set()
        logger.info(f"Retrieved {len(existing_ids)} existing review ID(s) from sheet.")
    except Exception as e:
        logger.error(f"Failed to read existing IDs: {e}")
        sys.exit(1)

    # 7. Write/Deduplicate test reviews
    test_id = "test_phase2_conn_123"
    logger.info(f"Testing write of mock review ID '{test_id}'...")
    
    if test_id in existing_ids:
        logger.info(f"Deduplication SUCCESS: Review ID '{test_id}' is already in sheet. Appending skipped.")
    else:
        mock_review = [
            "Test Script",
            test_id,
            datetime.now(timezone.utc).isoformat(),
            "Connection Tester",
            5,
            "Success",
            "Phase 2 integration works beautifully!",
            "1.0.0"
        ]
        try:
            worksheet.append_row(mock_review, value_input_option="USER_ENTERED")
            logger.info("Write SUCCESS: Mock review appended to sheet.")
        except Exception as e:
            logger.error(f"Failed to write mock review: {e}")
            sys.exit(1)

    logger.info("==========================================")
    logger.info("Phase 2 Integration Verification Complete!")
    logger.info("==========================================")

if __name__ == "__main__":
    test_google_sheets_connection()
