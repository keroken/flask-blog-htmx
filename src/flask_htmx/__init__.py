from flask import Flask, render_template, abort
import feedparser
import jinja_partials
from time import time, mktime
from typing import Optional
from urllib.parse import quote, unquote

# Cache configuration: refresh feeds every 5 minutes (300 seconds)
CACHE_TTL = 300

feeds = {
  "https://blog.teclado.com/rss/": {
    "title": "The Teclado Blog",
    "href": "https://blog.teclado.com/rss/",
    "show_images": True,
    "entries": {},
    "last_updated": 0,
  },
}

def fetch_feed_entries(feed_url: str, feed_config: dict) -> None:
    """Fetch and cache entries for a specific feed."""
    try:
        parsed_feed = feedparser.parse(feed_url)
        
        # Check if feed was parsed successfully
        if parsed_feed.bozo:
            print(f"Feed parsing warning for {feed_url}: {parsed_feed.bozo_exception}")
        
        # Update entries cache
        for entry in parsed_feed.entries:
            if entry.link not in feed_config["entries"]:
                feed_config["entries"][entry.link] = entry
        
        feed_config["last_updated"] = time()
        print(f"Updated feed: {feed_config['title']} ({len(feed_config['entries'])} entries)")
    except Exception as e:
        print(f"Error fetching feed {feed_url}: {e}")

def get_feed_entries(feed_url: str, feed_config: dict, force_refresh: bool = False) -> list:
    """Get entries for a feed, using cache if available and not expired."""
    current_time = time()
    
    # Refresh if cache is expired or forced
    if force_refresh or (current_time - feed_config["last_updated"]) > CACHE_TTL:
        fetch_feed_entries(feed_url, feed_config)
    
    # Convert dict values to list for template iteration
    return list(feed_config["entries"].values())

def get_entry_image_url(entry) -> Optional[str]:
    """Extract image URL from a feedparser entry, checking multiple sources."""
    # Check media_content first (most common for images)
    try:
        if hasattr(entry, 'media_content') and entry.media_content:
            if len(entry.media_content) > 0:
                media = entry.media_content[0]
                # Try dictionary access
                if isinstance(media, dict):
                    url = media.get('url') or media.get('href')
                    if url:
                        return url
                # Try attribute access
                if hasattr(media, 'url') and media.url:
                    return media.url
                if hasattr(media, 'href') and media.href:
                    return media.href
    except (AttributeError, IndexError, TypeError):
        pass
    
    # Check enclosures
    try:
        if hasattr(entry, 'enclosures') and entry.enclosures:
            if len(entry.enclosures) > 0:
                enclosure = entry.enclosures[0]
                href = None
                # Try dictionary access
                if isinstance(enclosure, dict):
                    href = enclosure.get('href')
                # Try attribute access
                elif hasattr(enclosure, 'href'):
                    href = enclosure.href
                
                if href and any(href.lower().endswith(ext) for ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg']):
                    return href
    except (AttributeError, IndexError, TypeError):
        pass
    
    # Check links for image URLs
    try:
        if hasattr(entry, 'links') and entry.links:
            for link in entry.links:
                href = None
                # Try dictionary access
                if isinstance(link, dict):
                    href = link.get('href', '')
                # Try attribute access
                elif hasattr(link, 'href'):
                    href = link.href
                
                if href and any(href.lower().endswith(ext) for ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg']):
                    return href
    except (AttributeError, TypeError):
        pass
    
    return None

def get_all_entries_sorted() -> list:
    """Get all entries from all feeds, sorted by published date (newest first)."""
    all_entries = []
    
    # Collect entries from all feeds
    for feed_url, feed_config in feeds.items():
        entries = get_feed_entries(feed_url, feed_config)
        all_entries.extend(entries)
    
    # Sort by published date (newest first)
    # feedparser entries have 'published_parsed' which is a time.struct_time
    # We'll use that for sorting, or fall back to a default timestamp
    def get_sort_key(entry):
        if hasattr(entry, 'published_parsed') and entry.published_parsed:
            # Convert struct_time to timestamp for comparison
            return mktime(entry.published_parsed)
        # If no published date, put at the end (oldest)
        return 0
    
    all_entries.sort(key=get_sort_key, reverse=True)
    return all_entries

def find_entry_by_url(entry_url: str):
    """Find an entry by its URL across all feeds."""
    # Ensure all feeds are loaded
    for feed_url, feed_config in feeds.items():
        get_feed_entries(feed_url, feed_config)
        if entry_url in feed_config["entries"]:
            return feed_config["entries"][entry_url]
    return None

def create_app():
  app = Flask(__name__)
  jinja_partials.register_extensions(app)
  
  # Add custom Jinja2 filter for URL encoding
  @app.template_filter('urlencode')
  def urlencode_filter(s):
      """URL encode a string for use in URLs."""
      return quote(str(s), safe='')

  @app.route("/")
  def index():
      """Home page with hero post and grid of other posts."""
      all_entries = get_all_entries_sorted()
      latest_post = all_entries[0] if all_entries else None
      other_posts = all_entries[1:] if len(all_entries) > 1 else []
      
      # Get image URL for latest post
      latest_post_image = None
      if latest_post:
          latest_post_image = get_entry_image_url(latest_post)
      
      return render_template("home.html",
        latest_post=latest_post,
        latest_post_image=latest_post_image,
        other_posts=other_posts,
        feeds=feeds
      )

  @app.route("/feed/")
  @app.route("/feed/<path:feed_url>")
  def render_feed(feed_url: Optional[str] = None):
      """Render a specific feed or default feed."""
      # If no feed_url specified, use first feed
      if feed_url is None:
          feed_url = list(feeds.keys())[0]
      
      # Check if feed exists
      if feed_url not in feeds:
          abort(404, description=f"Feed not found: {feed_url}")
      
      feed_config = feeds[feed_url]
      
      # Get entries (with caching)
      entries = get_feed_entries(feed_url, feed_config)
      
      return render_template("feed.html",
        feed=feed_config,
        entries=entries,
        feeds=feeds
      )

  @app.route("/entry/<path:entry_url>")
  def view_entry(entry_url: str):
      """Display a single entry in detail view."""
      # Decode the URL
      decoded_url = unquote(entry_url)
      
      # Find the entry
      entry = find_entry_by_url(decoded_url)
      
      if not entry:
          abort(404, description=f"Entry not found: {decoded_url}")
      
      # Get image URL for the entry
      entry_image = get_entry_image_url(entry)
      
      return render_template("entry_view.html",
        entry=entry,
        entry_image=entry_image,
        feeds=feeds
      )

  return app