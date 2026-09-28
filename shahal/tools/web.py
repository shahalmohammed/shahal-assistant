"""Tools that open things in the browser."""

from __future__ import annotations

import webbrowser
from urllib.parse import quote_plus

from .registry import tool


@tool(
    "Open a website in the browser.",
    {"url": {"type": "string", "description": "e.g. gmail.com"}},
    ["url"],
)
def open_website(url: str = "") -> str:
    url = str(url).strip()
    if not url:
        return "No website given."
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    webbrowser.open(url)
    return f"Opened {url}."


@tool("Search Google in the browser.", {"query": {"type": "string"}}, ["query"])
def web_search(query: str = "") -> str:
    if not query:
        return "No search query given."
    webbrowser.open("https://www.google.com/search?q=" + quote_plus(str(query)))
    return f"Showing search results for {query}."


@tool(
    "Search YouTube for a song or video and open the results.",
    {"query": {"type": "string"}},
    ["query"],
)
def play_on_youtube(query: str = "") -> str:
    if not query:
        return "Nothing to play."
    webbrowser.open("https://www.youtube.com/results?search_query=" + quote_plus(str(query)))
    return f"Opened YouTube results for {query}."
