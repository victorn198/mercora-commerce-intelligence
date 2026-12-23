"""Optional Selenium setup shared by local snapshot capture and browser QA."""
from __future__ import annotations

import os


def headless_chrome(width: int = 1440, height: int = 1000):
    """Launch an isolated browser; explicit binaries allow offline runs."""
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service

    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument(f"--window-size={width},{height}")
    options.add_argument("--lang=en-US")
    options.add_argument("--remote-debugging-pipe")
    options.add_argument("--disable-gpu")
    if os.getenv("CHROME_NO_SANDBOX") == "1":
        options.add_argument("--no-sandbox")
    if binary := os.getenv("CHROME_BIN"):
        options.binary_location = binary
    return webdriver.Chrome(service=Service(os.getenv("CHROMEDRIVER")), options=options)
