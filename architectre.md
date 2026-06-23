# Spotify Reviews Scraper: System Architecture

This document describes the phase-wise architecture of a **100% free, automated, and serverless scraper** that collects Spotify reviews daily from four public channels and appends them to Google Sheets using GitHub Actions as the cron-scheduler.

---

## 1. Core Architecture Overview

To maintain zero hosting costs, we use a serverless architecture combining **GitHub Actions** (as runner, executor, and scheduler) with the **Google Sheets API** (as a serverless database).

```mermaid
graph TD
    GHA[GitHub Actions Scheduler / Runner]
    GCP[Google Cloud Project <br/>Service Account]
    GS[Google Sheets REST API]
    GSheet[(Google Sheets Database)]
    
    %% Sources
    Source1[Google Play Store]
    Source2[Apple App Store]
    Source3[Trustpilot]
    Source4[Reddit r/spotify]
    
    %% Connections
    GHA -- 1. Triggers daily run --> GHA
    GHA -- 2. Scrapes reviews --> Source1
    GHA -- 2. Scrapes reviews --> Source2
    GHA -- 2. Scrapes reviews --> Source3
    GHA -- 2. Scrapes reviews --> Source4
    
    GHA -- 3. Authenticates with JSON Secret --> GCP
    GCP -- 4. Authorizes access --> GS
    GHA -- 5. Writes & Deduplicates --> GS
    GS -- 6. Appends to Sheet --> GSheet
```

---

## 2. The 4 Free Review Sources

All sources are completely free and do not require paid APIs or proxies:

1. **Google Play Store (Spotify Android App Reviews)**
   * **Technique:** Use the open-source Python library `google-play-scraper`.
   * **Mechanism:** Bypasses standard web scraping by directly calling Google Play's internal API endpoints. Completely free, highly stable, and requires no authentication.
   
2. **Apple App Store (Spotify iOS App Reviews)**
   * **Technique:** Fetch reviews via Apple's public App Store Customer Reviews RSS feed.
   * **URL Format:** `https://itunes.apple.com/us/rss/customerreviews/id=324684580/sortBy=mostRecent/json` (where `324684580` is Spotify's App ID).
   * **Mechanism:** Parse the public JSON structure via Python's standard `requests` library. No authentication or API keys required.

3. **Trustpilot (Spotify Profile Reviews)**
   * **Technique:** Parse the structured schema markup (JSON-LD) from Spotify's Trustpilot page (`https://www.trustpilot.com/review/www.spotify.com`).
   * **Mechanism:** Trustpilot embeds review data inside standard `<script type="application/ld+json">` tags. Using `requests` and `BeautifulSoup`, we extract this JSON metadata directly, making the scraper extremely resilient to UI styling updates.

4. **Reddit (r/spotify Subreddit Discussions/Reviews)**
   * **Technique:** Reddit API or public JSON endpoint.
   * **Mechanism:** Fetching `https://www.reddit.com/r/spotify/search.json?q=review&restrict_sr=1&sort=new&limit=50` using standard `requests` headers or the free `praw` wrapper. Filters posts/comments containing user opinions, complaints, or feedback.

---

## 3. Storage & Deduplication Strategy

To store data securely and prevent duplicate entries, we employ a serverless ingestion pipeline:

* **Google Sheets API:** We set up a Google Cloud Platform (GCP) Project (completely within the free tier) and create a **Service Account**.
* **Permissions:** We share the target Google Sheet with the Service Account email as an **Editor**.
* **Deduplication Logic:** 
  1. The Python scraper script retrieves the last 500 `Review ID` values from the Google Sheet.
  2. The script scrapes the latest batches from the 4 sources.
  3. It matches new reviews against the list of existing IDs.
  4. It appends only the unique, non-duplicate reviews in a single batch write using `gspread`, conserving API quotas.

---

## 4. Phase-wise Implementation Plan

```mermaid
gantt
    title Spotify Scraper Implementation Phases
    dateFormat  YYYY-MM-DD
    section Phase 1: Local Prototypes
    Scraper script skeletons       :active, p1_1, 2026-06-22, 2d
    Local data model extraction    :active, p1_2, after p1_1, 2d
    section Phase 2: Storage & Logic
    GCP & Sheets Setup             :p2_1, after p1_2, 2d
    Deduplication logic & writing  :p2_2, after p2_1, 2d
    section Phase 3: Automation
    GitHub Actions Workflow setup  :p3_1, after p2_2, 2d
    GitHub Secrets Integration     :p3_2, after p3_1, 1d
    section Phase 4: Operations
    Logging, Alerts & Testing      :p4_1, after p3_2, 2d
```

### Phase 1: Project Setup & Local Scraper Prototypes
*Goal: Create Python scripts to scrape from all 4 sources locally.*
* **Step 1.1:** Setup Python virtual environment and install standard libraries (`requests`, `beautifulsoup4`, `google-play-scraper`).
* **Step 1.2:** Implement independent functions for scraping each of the 4 sources.
* **Step 1.3:** Map all reviews into a unified data schema:
  ```json
  {
    "source": "Google Play Store",
    "review_id": "gp_19283749",
    "date": "2026-06-22T12:00:00Z",
    "author": "John Doe",
    "rating": 5,
    "title": "Great App",
    "content": "Love the offline mode.",
    "app_version": "8.9.4.0"
  }
  ```

### Phase 2: Google Sheets API Integration & Deduplication Logic
*Goal: Write scraped reviews securely to Google Sheets without duplication.*
* **Step 2.1:** Create a project in Google Cloud Console, enable Sheets/Drive APIs, and generate a **Service Account JSON key**.
* **Step 2.2:** Establish a connection to Google Sheets using the `gspread` library in Python.
* **Step 2.3:** Write the deduplication handler that pulls the most recent IDs from the Google Sheet and filters new items.
* **Step 2.4:** Implement batch-writing to write all new reviews in a single API roundtrip.

### Phase 3: GitHub Actions Automation & Secrets Management
*Goal: Schedule execution daily on GitHub Actions securely.*
* **Step 3.1:** Create `.github/workflows/daily_scraper.yml`.
* **Step 3.2:** Define standard cron-schedule configuration (e.g. `0 4 * * *` to run daily at 4:00 AM UTC).
* **Step 3.3:** Add the GCP Service Account credentials securely as a GitHub Repository Secret (`GCP_SERVICE_ACCOUNT_JSON`).
* **Step 3.4:** Set up the action pipeline: pull code, set up Python, write GCP JSON from secret, execute the Python script, and scrub the credentials on completion.

### Phase 4: Monitoring, Error Handling & Alerts
*Goal: Ensure the pipeline is self-healing, robust, and notifies you of failures.*
* **Step 4.1:** Wrap each individual scraping source execution in a `try-except` block. If one source goes down or changes layout, the script continues processing the other three.
* **Step 4.2:** Set up structured logger outputs to facilitate debugging directly inside GitHub Actions run logs.
* **Step 4.3:** Add an optional notification webhook (e.g., Discord/Slack webhook, or default GitHub failure email alerts) triggered only if the workflow encounters a critical error.

---

## 5. Security & Rate Limit Management

* **Secrets Security:** Never check GCP credentials or API tokens into git. All keys are dynamically loaded from GitHub Repository Secrets during runtime.
* **Rate Limits:** We scrape once daily, which falls well within the free rate limits of all target platforms.
* **IP Blocks:** GitHub Actions runners have randomized public IPs. Using official APIs and feeds (Google Play library, Apple RSS, Reddit API) minimizes the risk of IP blocks. For Trustpilot web requests, we use standard request headers (e.g., custom `User-Agent`) to avoid headers flag blocks.

---

## 6. Technical Stack Summarized

* **Language:** Python 3.10+
* **Libraries:** `google-play-scraper`, `requests`, `beautifulsoup4`, `gspread`, `oauth2client`
* **Infrastructure:** GitHub Actions (Runner & Cron Scheduler)
* **Storage:** Google Sheets (Free cloud database)
