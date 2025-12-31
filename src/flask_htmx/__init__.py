from flask import Flask, render_template
import feedparser

feed = {
  "title": "The Teclado Blog",
  "href": "https://blog.teclado.com/rss/",
  "show_images": True,
  "entries": {}
}

def create_app():
  app = Flask(__name__)

  @app.route("/")
  def render_feed():
    feed_url = feed["href"]
    parsed_feed = feedparser.parse(feed_url)
    
    # Debug: Check if feed was parsed successfully
    if parsed_feed.bozo:
      print(f"Feed parsing warning: {parsed_feed.bozo_exception}")
    
    # Debug: Print feed structure
    print(f"Feed title: {parsed_feed.feed.get('title', 'N/A')}")
    print(f"Number of entries: {len(parsed_feed.entries)}")
    if parsed_feed.entries:
      print(f"First entry title: {parsed_feed.entries[0].get('title', 'N/A')}")
    
    return render_template("base.html", feed=parsed_feed, show_images=feed["show_images"])

  return app