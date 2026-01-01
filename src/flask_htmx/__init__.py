from flask import Flask, render_template
import feedparser
import jinja_partials

feed = {
  "title": "The Teclado Blog",
  "href": "https://blog.teclado.com/rss/",
  "show_images": True,
  "entries": {}
}

def create_app():
  app = Flask(__name__)
  jinja_partials.register_extensions(app)

  @app.route("/")
  def render_feed():
    feed_url = feed["href"]
    parsed_feed = feedparser.parse(feed_url)

    return render_template("feed.html", entries=parsed_feed.entries, show_images=feed["show_images"])

  return app