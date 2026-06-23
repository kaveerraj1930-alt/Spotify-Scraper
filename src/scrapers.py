import requests
import json
import logging
import hashlib
from datetime import datetime, timezone
from bs4 import BeautifulSoup
from google_play_scraper import Sort, reviews

# Configure logger
logger = logging.getLogger("spotify_scraper.scrapers")

def normalize_date(date_str):
    """Utility to convert various date formats into standardized ISO format."""
    if not date_str:
        return datetime.now(timezone.utc).isoformat()
    try:
        # Try parsing standard ISO formats (e.g. from App Store or Trustpilot)
        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        return dt.isoformat()
    except Exception:
        return date_str

def scrape_google_play(app_id="com.spotify.music", count=50):
    """Scrapes Spotify Android app reviews from Google Play Store."""
    logger.info(f"Starting Google Play Store scrape for ID: {app_id}")
    scraped_reviews = []
    
    try:
        # Fetch reviews using google-play-scraper library
        result, _ = reviews(
            app_id,
            lang='en',
            country='us',
            sort=Sort.NEWEST,
            count=count
        )
        
        for r in result:
            try:
                # Basic check for essential fields
                review_id = r.get("reviewId")
                if not review_id:
                    continue
                
                # Format timestamp
                dt_obj = r.get("at")
                if dt_obj:
                    # google-play-scraper returns datetime object in local time
                    if dt_obj.tzinfo is None:
                        dt_obj = dt_obj.replace(tzinfo=timezone.utc)
                    date_iso = dt_obj.isoformat()
                else:
                    date_iso = datetime.now(timezone.utc).isoformat()

                scraped_reviews.append({
                    "source": "Google Play Store",
                    "review_id": review_id,
                    "date": date_iso,
                    "author": r.get("userName", "Anonymous"),
                    "rating": r.get("score", "N/A"),
                    "title": "",
                    "content": r.get("content", ""),
                    "app_version": r.get("reviewCreatedVersion", "N/A")
                })
            except Exception as e:
                logger.warning(f"Error parsing individual Google Play review: {e}")
                
    except Exception as e:
        logger.error(f"Failed to scrape Google Play Store: {e}")
        
    logger.info(f"Google Play Store scrape finished. Retrieved {len(scraped_reviews)} reviews.")
    return scraped_reviews

def scrape_apple_app_store(app_id="324684580", count=50):
    """Scrapes Spotify iOS app reviews from Apple App Store RSS feed."""
    logger.info(f"Starting Apple App Store scrape for ID: {app_id}")
    scraped_reviews = []
    url = f"https://itunes.apple.com/us/rss/customerreviews/id={app_id}/sortBy=mostRecent/json"
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=15)
        if response.status_code == 200:
            data = response.json()
            feed = data.get("feed", {})
            entries = feed.get("entry", [])
            
            # If entry is a dict, it means there's only 1 review
            if isinstance(entries, dict):
                entries = [entries]
                
            for entry in entries:
                try:
                    # The first entry in the iTunes RSS feed is often the app details, not a review.
                    # Reviews contain 'im:rating' and 'author' dicts.
                    if "im:rating" not in entry:
                        continue
                    
                    review_id = entry.get("id", {}).get("label")
                    if not review_id:
                        continue
                    
                    # Date parsing
                    updated_val = entry.get("updated", {}).get("label")
                    date_iso = normalize_date(updated_val)
                    
                    rating = entry.get("im:rating", {}).get("label", "N/A")
                    if rating != "N/A":
                        rating = int(rating)
                        
                    author = entry.get("author", {}).get("name", {}).get("label", "Anonymous")
                    title = entry.get("title", {}).get("label", "")
                    content = entry.get("content", {}).get("label", "")
                    version = entry.get("im:version", {}).get("label", "N/A")
                    
                    scraped_reviews.append({
                        "source": "Apple App Store",
                        "review_id": str(review_id),
                        "date": date_iso,
                        "author": author,
                        "rating": rating,
                        "title": title,
                        "content": content,
                        "app_version": version
                    })
                    
                    if len(scraped_reviews) >= count:
                        break
                except Exception as e:
                    logger.warning(f"Error parsing individual Apple App Store review: {e}")
        else:
            logger.error(f"Apple App Store RSS returned status code {response.status_code}")
            
    except Exception as e:
        logger.error(f"Failed to scrape Apple App Store: {e}")
        
    logger.info(f"Apple App Store scrape finished. Retrieved {len(scraped_reviews)} reviews.")
    return scraped_reviews

def scrape_trustpilot(count=20):
    """Scrapes Spotify reviews from Trustpilot profile by parsing JSON-LD Schema."""
    logger.info("Starting Trustpilot scrape for Spotify")
    scraped_reviews = []
    url = "https://www.trustpilot.com/review/www.spotify.com"
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept-Language": "en-US,en;q=0.9"
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=15)
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, "html.parser")
            
            # Find script containing JSON-LD Structured Schema
            schema_scripts = soup.find_all("script", type="application/ld+json")
            reviews_found = False
            
            for script in schema_scripts:
                try:
                    schema_data = json.loads(script.string or "")
                    
                    # Sometimes the schema is wrapped in a list
                    if isinstance(schema_data, list):
                        data_list = schema_data
                    else:
                        data_list = [schema_data]
                    
                    for item in data_list:
                        # Find the Organization or Product schema that contains reviews
                        reviews_list = item.get("review")
                        if reviews_list:
                            reviews_found = True
                            if isinstance(reviews_list, dict):
                                reviews_list = [reviews_list]
                                
                            for rev in reviews_list:
                                try:
                                    author_name = rev.get("author", {}).get("name", "Anonymous")
                                    date_pub = rev.get("datePublished")
                                    date_iso = normalize_date(date_pub)
                                    content = rev.get("reviewBody", "")
                                    
                                    rating = rev.get("reviewRating", {}).get("ratingValue", "N/A")
                                    if rating != "N/A":
                                        rating = int(rating)
                                        
                                    title = rev.get("headline", "")
                                    
                                    # Trustpilot schema doesn't always contain a distinct Review ID.
                                    # Create a unique review ID hash based on author, date, and content to avoid duplicates.
                                    unique_str = f"trustpilot_{author_name}_{date_iso}_{content[:50]}"
                                    review_id = hashlib.sha256(unique_str.encode('utf-8')).hexdigest()[:16]
                                    
                                    scraped_reviews.append({
                                        "source": "Trustpilot",
                                        "review_id": review_id,
                                        "date": date_iso,
                                        "author": author_name,
                                        "rating": rating,
                                        "title": title,
                                        "content": content,
                                        "app_version": "N/A"
                                    })
                                except Exception as e:
                                    logger.warning(f"Error parsing individual Trustpilot schema review: {e}")
                except Exception as e:
                    continue # Try the next script element
            
            # Fallback in case JSON-LD doesn't have reviews, check NEXT_DATA dump
            if not reviews_found:
                logger.info("JSON-LD reviews not found, trying NEXT_DATA fallback...")
                next_data_script = soup.find("script", id="__NEXT_DATA__")
                if next_data_script:
                    next_data = json.loads(next_data_script.string or "{}")
                    # Dynamically dig into next_data object
                    try:
                        # Structure varies, look for reviews inside props
                        props = next_data.get("props", {})
                        page_props = props.get("pageProps", {})
                        # Search for lists of reviews inside page_props
                        for k, v in page_props.items():
                            if isinstance(v, list) and len(v) > 0 and isinstance(v[0], dict) and "reviewBody" in v[0]:
                                for rev in v:
                                    author_name = rev.get("author", {}).get("name", "Anonymous")
                                    date_pub = rev.get("datePublished")
                                    date_iso = normalize_date(date_pub)
                                    content = rev.get("reviewBody", "")
                                    rating = rev.get("ratingValue", "N/A")
                                    if rating != "N/A":
                                        rating = int(rating)
                                    title = rev.get("headline", "")
                                    unique_str = f"trustpilot_{author_name}_{date_iso}_{content[:50]}"
                                    review_id = hashlib.sha256(unique_str.encode('utf-8')).hexdigest()[:16]
                                    scraped_reviews.append({
                                        "source": "Trustpilot",
                                        "review_id": review_id,
                                        "date": date_iso,
                                        "author": author_name,
                                        "rating": rating,
                                        "title": title,
                                        "content": content,
                                        "app_version": "N/A"
                                    })
                                break
                    except Exception as e:
                        logger.warning(f"Trustpilot fallback parsing failed: {e}")
                        
        else:
            logger.error(f"Trustpilot returned status code {response.status_code}")
            
    except Exception as e:
        logger.error(f"Failed to scrape Trustpilot: {e}")
        
    logger.info(f"Trustpilot scrape finished. Retrieved {len(scraped_reviews)} reviews.")
    return scraped_reviews[:count]

def scrape_reddit(count=20):
    """Scrapes Spotify reviews/complaints from Reddit search results using public JSON endpoints."""
    logger.info("Starting Reddit search scrape for Spotify")
    scraped_reviews = []
    
    # Target search query for feedback/reviews in r/spotify
    url = "https://www.reddit.com/r/spotify/search.json?q=review+OR+feedback+OR+complaint&restrict_sr=1&sort=new&limit=50"
    
    # A generic user agent to bypass Reddit's aggressive 429 blocking for default python agents
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=15)
        if response.status_code == 200:
            data = response.json()
            children = data.get("data", {}).get("children", [])
            
            for child in children:
                try:
                    post_data = child.get("data", {})
                    if not post_data:
                        continue
                        
                    # Skip stickied or pinned posts
                    if post_data.get("stickied"):
                        continue
                        
                    review_id = post_data.get("name") # e.g. 't3_xyz'
                    if not review_id:
                        continue
                        
                    created_utc = post_data.get("created_utc")
                    if created_utc:
                        date_iso = datetime.fromtimestamp(created_utc, tz=timezone.utc).isoformat()
                    else:
                        date_iso = datetime.now(timezone.utc).isoformat()
                        
                    author = post_data.get("author", "Anonymous")
                    title = post_data.get("title", "")
                    content = post_data.get("selftext", "")
                    
                    # If it's a link post without body text, use title or skip
                    if not content:
                        content = f"[No body text] Link URL: {post_data.get('url', '')}"
                        
                    scraped_reviews.append({
                        "source": "Reddit r/spotify",
                        "review_id": review_id,
                        "date": date_iso,
                        "author": author,
                        "rating": "N/A", # Reddit posts don't have star rating values
                        "title": title,
                        "content": content,
                        "app_version": "N/A"
                    })
                    
                    if len(scraped_reviews) >= count:
                        break
                except Exception as e:
                    logger.warning(f"Error parsing individual Reddit search post: {e}")
        elif response.status_code == 429:
            logger.warning("Reddit API rate limited (HTTP 429). Skipping Reddit for this run.")
        else:
            logger.error(f"Reddit search feed returned status code {response.status_code}")
            
    except Exception as e:
        logger.error(f"Failed to scrape Reddit search feed: {e}")
        
    logger.info(f"Reddit scrape finished. Retrieved {len(scraped_reviews)} reviews.")
    return scraped_reviews
