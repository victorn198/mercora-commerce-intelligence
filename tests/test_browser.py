"""Run the recruiter journey against a real, local, read-only snapshot.

RUN_BROWSER_E2E=1 enables Chrome via Selenium Manager, or set CHROME_BIN and
CHROMEDRIVER to already installed, matching binaries for an offline run.
"""
from __future__ import annotations

import os
from datetime import timedelta
from threading import Thread

import duckdb
import pytest
from werkzeug.serving import make_server

from application import create_dashboard
from pipeline.config import Settings


pytestmark = [
    pytest.mark.browser,
    pytest.mark.skipif(os.getenv("RUN_BROWSER_E2E") != "1", reason="Set RUN_BROWSER_E2E=1"),
]


@pytest.fixture(scope="module")
def local_url():
    # Use a dynamic port and always shut down, including on browser startup failure.
    server = make_server("127.0.0.1", 0, create_dashboard().server, threaded=True)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.fixture
def chrome():
    from pipeline.browser_support import headless_chrome

    with headless_chrome() as driver:
        yield driver


def _expected_revenue(days, language):
    # Do not read the UI repository/mart query under test. Sum source fact item
    # prices by order purchase date, using the snapshot's analytical cutoff.
    with duckdb.connect(str(Settings.load().duckdb_path), read_only=True) as db:
        end = db.execute("SELECT analysis_end_date FROM build_metadata").fetchone()[0]
        amount = db.execute("""
            SELECT coalesce(SUM(i.price), 0)
            FROM fact_order_items i JOIN fact_orders o USING (order_id)
            WHERE o.purchase_date BETWEEN ? AND ?
        """, [end - timedelta(days=days - 1), end]).fetchone()[0]
    number = f"{amount:,.0f}"
    return "R$ " + (number if language == "en" else number.replace(",", "."))


def test_navigation_and_global_window_filter(chrome, local_url):
    from selenium.common.exceptions import StaleElementReferenceException
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as ec
    from selenium.webdriver.support.ui import WebDriverWait

    wait = WebDriverWait(chrome, 30, ignored_exceptions=(StaleElementReferenceException,))
    title = (By.CSS_SELECTOR, "#workspace-title")
    revenue = (By.CSS_SELECTOR, "#page-content .kpi-grid .kpi-card:first-child .kpi-value")

    def text_is(locator, value):
        # A node may be replaced asynchronously after the click.
        wait.until(lambda d: any(e.text == value for e in d.find_elements(*locator)), f"{locator!r} should display {value!r}")

    def click(locator):
        wait.until(ec.element_to_be_clickable(locator)).click()

    def assert_assets_are_local():
        # Exercise the actually loaded charts/fonts/icons, not just homepage HTML.
        # Every ordinary web resource included by this offline-capable app is local.
        foreign = chrome.execute_script('''
            return performance.getEntriesByType('resource')
                .map(r => r.name).filter(url =>
                    /^https?:/.test(url) && new URL(url).origin !== location.origin);
        ''')
        assert not foreign, foreign

    chrome.get(local_url + "?page=command&lang=pt")
    text_is(title, "Command Center")
    text_is(revenue, _expected_revenue(30, "pt"))
    assert_assets_are_local()

    click((By.CSS_SELECTOR, "#window label:has(input[value='1'])"))
    text_is(revenue, _expected_revenue(1, "pt"))

    click((By.CSS_SELECTOR, "#window label:has(input[value='7'])"))
    text_is(revenue, _expected_revenue(7, "pt"))

    click((By.ID, "reset-filters"))
    text_is(revenue, _expected_revenue(30, "pt"))

    click((By.ID, "language-en"))
    text_is(revenue, _expected_revenue(30, "en"))
    for key, heading, content in (
        ("revenue", "Revenue Explorer", "#payment-chart .js-plotly-plot"),
        ("retention", "Retention & repeat purchases", "#cohort-chart .js-plotly-plot"),
        ("customers", "Customer Explorer", "#customer-table tbody"),
        ("trust", "Data Trust", "#quality-table tbody"),
    ):
        click((By.ID, f"nav-{key}"))
        text_is(title, heading)
        wait.until(ec.visibility_of_element_located((By.CSS_SELECTOR, content)))
        assert_assets_are_local()

    chrome.get(local_url + "?page=retention&lang=pt")
    text_is(title, "Retenção e recompra")
    assert not [e["message"] for e in chrome.get_log("browser") if e["level"] == "SEVERE"]


def test_mobile_keyboard_drill_and_language_preference(chrome, local_url):
    """The same category must drill to real products in English without a mouse."""
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.support.ui import WebDriverWait

    wait = WebDriverWait(chrome, 30)
    try:
        for width in (320, 390, 820, 1440):
            chrome.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
                "width": width, "height": 800, "deviceScaleFactor": 1, "mobile": False,
            })
            if width == 320:
                chrome.get(local_url + "?page=revenue&lang=pt")
            # Resize the existing document, as when rotating a tablet. A fresh GET
            # at each width would miss charts that fail to resize after initial draw.
            wait.until(lambda d: d.find_elements(By.CSS_SELECTOR, "#category-chart .barlayer .point path"))
            wait.until(lambda d: d.execute_script("""
                const grid = document.querySelector('#category-chart .js-plotly-plot');
                return grid && Math.abs(grid.getBoundingClientRect().width - grid._fullLayout.width) < 2;
            """))
            assert chrome.execute_script("return document.documentElement.scrollWidth <= window.innerWidth")
            assert chrome.find_element(By.CSS_SELECTOR, ".kpi-value").rect["y"] < 550
        chrome.find_element(By.ID, "language-en").send_keys(Keys.ENTER)
        wait.until(lambda d: d.find_element(By.TAG_NAME, "html").get_attribute("lang") == "en")
        chrome.get(local_url + "?page=revenue")  # no explicit language: keep the saved preference
        summary = wait.until(lambda d: next((el for el in d.find_elements(By.CSS_SELECTOR,
            ".category-picker summary") if el.text == "Choose a category"), False))
        assert chrome.find_element(By.ID, "nav-revenue").get_attribute("aria-current") == "page"
        summary.send_keys(Keys.ENTER)
        choice = chrome.find_element(By.CSS_SELECTOR, ".category-options button")
        category = choice.text
        choice.send_keys(Keys.ENTER)
        wait.until(lambda d: any(h.text.casefold() == f"Products in {category}".casefold()
                                 for h in d.find_elements(By.CSS_SELECTOR, ".panel h3")))
        wait.until(lambda d: d.find_elements(By.CSS_SELECTOR, "#category-chart .barlayer .point path"))
        chrome.find_element(By.ID, "category-drill-up").send_keys(Keys.ENTER)
        wait.until(lambda d: d.find_elements(By.CSS_SELECTOR, ".category-picker summary"))
    finally:
        chrome.execute_cdp_cmd("Emulation.clearDeviceMetricsOverride", {})


def test_calculation_notes_keyboard_and_filtered_witness(chrome, local_url):
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.support import expected_conditions as ec
    from selenium.webdriver.support.ui import WebDriverWait

    wait = WebDriverWait(chrome, 30)
    chrome.set_window_size(390, 844)
    chrome.get(local_url + "?page=command&lang=pt")
    summary = wait.until(ec.element_to_be_clickable((By.CSS_SELECTOR, "#calculation-notes-command > summary")))
    summary.send_keys(Keys.ENTER)
    wait.until(ec.text_to_be_present_in_element((By.CSS_SELECTOR, "#calculation-notes-command[open] .rule-examples"), "5.681 ÷ 6.045 = 93,98%"))
    assert chrome.execute_script("return document.documentElement.scrollWidth <= window.innerWidth")
    summary.send_keys(Keys.SPACE)
    wait.until(lambda d: not d.find_elements(By.CSS_SELECTOR, "#calculation-notes-command[open]"))
    chrome.get(local_url + "?page=revenue&lang=en")
    summary = wait.until(ec.element_to_be_clickable((By.CSS_SELECTOR, "#calculation-notes-revenue > summary")))
    assert summary.text == "How these numbers are calculated"
    summary.send_keys(Keys.ENTER)
    wait.until(ec.text_to_be_present_in_element((By.CSS_SELECTOR, "#calculation-notes-revenue[open] .rule-examples"), "88 ÷ 6,201 = 1.42%"))
