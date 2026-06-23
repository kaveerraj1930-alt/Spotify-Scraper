# Phase 2: Google Sheets API Integration & Setup Guide

This folder contains the standalone components and test tools for **Phase 2 (Google Sheets Integration & Deduplication)**. 

To connect the scraper to Google Sheets for free, you must create a Service Account in the Google Cloud Console, download the credential key, and share your spreadsheet with it.

---

## Step 1: Set Up Google Cloud Platform (GCP) Project

1. Go to the [Google Cloud Console](https://console.cloud.google.com/).
2. Click on the project dropdown in the top-left and select **New Project**. Name it `Spotify-Reviews-Scraper` and click **Create**.
3. In the left sidebar, navigate to **APIs & Services** > **Library**.
4. Search for and enable the following two APIs:
   - **Google Sheets API**
   - **Google Drive API**

---

## Step 2: Create a Service Account & Credentials JSON

1. Navigate to **APIs & Services** > **Credentials**.
2. Click **+ CREATE CREDENTIALS** at the top and select **Service account**.
3. Fill in the service account details (e.g., name it `sheets-writer`) and click **Create and Continue**.
4. Skip the optional role assignments by clicking **Continue**, then click **Done**.
5. Under the **Service Accounts** table, click on the newly created service account email.
6. Go to the **Keys** tab at the top.
7. Click **ADD KEY** > **Create new key**.
8. Choose **JSON** as the key type and click **Create**. 
9. A JSON file will download automatically (e.g. `spotify-reviews-scraper-xxxxxx.json`). **Rename this file to `service_account.json`** and place it in the project root directory (or in this `phase_2` directory for testing).

> [!CAUTION]
> Never commit `service_account.json` to GitHub or public source control, as it contains private keys. The project is configured to ignore this file in Git.

---

## Step 3: Share the Google Sheet

1. Create a new Google Sheet (or open an existing one).
2. Copy the **Service Account Email address** (found in your GCP console under credentials, e.g. `sheets-writer@spotify-reviews-scraper.iam.gserviceaccount.com`).
3. Click the **Share** button in the top-right corner of your Google Sheet.
4. Paste the Service Account email address, set its role to **Editor**, and click **Share/Send** (you can uncheck "Notify people").
5. Copy the **Spreadsheet ID** from the sheet's URL:
   `https://docs.google.com/spreadsheets/d/[SPREADSHEET_ID]/edit#gid=0`

---

## Step 4: Run the Local Connectivity Test

Make sure your dependencies are installed (`pip install -r ../src/requirements.txt`), then run the test auth script to verify communication with the Google Sheet API:

```bash
# Run this from the root directory or phase_2 folder
$env:SPREADSHEET_ID="your_google_sheet_id_here"
python test_sheets_auth.py
```
This script will authenticate, verify worksheet headers, write mock reviews, and demonstrate the deduplication handler.
