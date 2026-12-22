"""A selected case keeps its identity after table sorting; period comparisons are auditable."""
import csv
from datetime import date
from io import StringIO
import json
import os
from urllib.parse import unquote

import pytest

from app.repository import FilterState
from test_browser import local_url  # shared real, isolated snapshot server


@pytest.fixture
def chrome():
    # Drop the profile and Plotly graph allocations between independent stories.
    from pipeline.browser_support import headless_chrome
    with headless_chrome() as driver:
        yield driver


def test_customer_details_can_be_driven_by_selected_row_id():
    from application import create_dashboard
    app = create_dashboard()
    consumer = [v for k, v in app.callback_map.items() if "customer-detail.children" in k]
    assert any(i["id"] == "customer-table" and i["property"] == "selected_row_ids"
               for v in consumer for i in v["inputs"])


def test_row_identity_survives_sort_and_rejects_stale_or_filtered_out_selection():
    from app.workspace_tools import selected_customer
    a, b = {"id": "a"}, {"id": "b"}
    assert selected_customer(["a"], [b, a], ["b", "a"]) == a
    assert selected_customer(["a"], [a, b], ["b"]) is None
    assert selected_customer(["x"], [a, b], None) is None
    assert selected_customer(None, [], None) is None


@pytest.mark.parametrize(("lang", "caption"), [("pt", "Comparar períodos"), ("en", "Compare periods")])
def test_comparison_reports_exact_windows_filters_and_machine_readable_values(lang, caption):
    from app.workspace_tools import period_comparison
    state = FilterState(date(2018, 8, 31), 7, categories=("beleza_saude",), customer_states=("SP",))
    current = dict(revenue=1234.50, orders=2, active_customers=2, average_ticket=617.25)
    previous = dict(revenue=900, orders=3, active_customers=2, average_ticket=300)
    details = period_comparison(state, current, previous, lang)
    assert details.children[0].children == caption
    link = details.children[-1]
    data = list(csv.DictReader(StringIO(unquote(link.href.split(",", 1)[1]).lstrip("\ufeff"))))
    assert len(data) == 4 and link.download.endswith(".csv")
    assert data[0]["metric"] == "item_revenue" and data[0]["unit"] == "BRL"
    assert data[0]["current"] == "1234.50" and data[0]["previous"] == "900.00"
    assert (data[0]["current_start"], data[0]["current_end"]) == ("2018-08-25", "2018-08-31")
    assert (data[0]["previous_start"], data[0]["previous_end"]) == ("2018-08-18", "2018-08-24")
    assert json.loads(data[0]["filters"]) == {"categories": ["beleza_saude"], "customer_states": ["SP"]}
    assert "customer_key" not in link.href


def test_undefined_ticket_not_exported_as_known_zero():
    from app.workspace_tools import period_comparison
    zero = dict(revenue=0, orders=0, active_customers=0, average_ticket=0.0)
    details = period_comparison(FilterState(date(2018, 8, 31), 1), zero, zero, "pt")
    rows = list(csv.DictReader(StringIO(unquote(details.children[-1].href.split(",", 1)[1]).lstrip("\ufeff"))))
    assert rows[-1]["current"] == rows[-1]["previous"] == ""
    assert rows[0]["current"] == "0.00"



@pytest.mark.browser
@pytest.mark.skipif(os.getenv("RUN_BROWSER_E2E") != "1", reason="Set RUN_BROWSER_E2E=1")
def test_open_second_customer_on_sorted_results_then_empty_search(chrome, local_url):
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.common.exceptions import StaleElementReferenceException

    wait = WebDriverWait(chrome, 30, ignored_exceptions=(StaleElementReferenceException,))
    chrome.get(local_url + "?page=customers&lang=pt")
    wait.until(lambda d: len(d.find_elements(By.CSS_SELECTOR, '#customer-table input[type=radio]')) > 1)
    # Use an actual sort transformation before selecting. Row ID must still point to
    # the anonymous customer's own orders, not the original row at the same index.
    sort = chrome.find_element(By.CSS_SELECTOR, '#customer-table th[data-dash-column="Cliente"] .column-header--sort')
    sort.click()
    rows = wait.until(lambda d: (r if len(r := d.find_elements(By.CSS_SELECTOR,
        '#customer-table tr:has(input[type=radio])')) > 1 else False))
    chosen = rows[1].find_element(By.CSS_SELECTOR, 'td[data-dash-column="Cliente"]').text
    radio = rows[1].find_element(By.CSS_SELECTOR, 'input[type=radio]')
    radio.send_keys(Keys.SPACE)
    wait.until(lambda d: f"Cliente {chosen}" in d.find_element(By.ID, "customer-detail").text)
    import duckdb
    from pipeline.config import Settings
    observed = [td.text for td in chrome.find_elements(By.CSS_SELECTOR, "#customer-orders td[data-dash-column=Pedido]")]
    with duckdb.connect(str(Settings.load().duckdb_path), read_only=True) as db:
        expected = [r[0] for r in db.execute(
            "SELECT left(order_id, 12) FROM mart_customer_orders WHERE customer_key = ? "
            "AND purchase_date <= DATE '2018-08-31' ORDER BY purchase_date DESC, order_id LIMIT 6",
            [chosen]).fetchall()]
    assert observed == expected and observed
    assert chrome.find_element(By.CSS_SELECTOR, "#customer-detail .customer-readout").text
    search = chrome.find_element(By.ID, "customer-search")
    search.send_keys("no-match-zzzz", Keys.ENTER)
    wait.until(lambda d: "Nenhum cliente encontrado" in d.find_element(By.ID, "customer-detail").text)
    assert not chrome.find_elements(By.ID, "customer-orders")
    assert not [e['message'] for e in chrome.get_log('browser') if e['level'] == 'SEVERE']


@pytest.mark.browser
@pytest.mark.skipif(os.getenv("RUN_BROWSER_E2E") != "1", reason="Set RUN_BROWSER_E2E=1")
def test_open_filtered_comparison_and_download_in_english(chrome, local_url, tmp_path):
    import duckdb
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.common.exceptions import StaleElementReferenceException
    from pipeline.config import Settings

    wait = WebDriverWait(chrome, 30, ignored_exceptions=(StaleElementReferenceException,))
    chrome.execute_cdp_cmd("Browser.setDownloadBehavior", {"behavior": "allow", "downloadPath": str(tmp_path)})
    chrome.get(local_url + "?page=revenue&lang=en")
    wait.until(lambda d: any(e.text == "Compare periods" for e in d.find_elements(By.CSS_SELECTOR, "details.period-comparison summary")))
    # One-day empty-revenue sentinel has one valid order; zeros must survive the CSV.
    chrome.find_element(By.CSS_SELECTOR, "#window input[value='1']").click()
    wait.until(lambda d: any(e.get_attribute("download") == "mercora-kpis-2018-08-31_2018-08-31.csv" for e in d.find_elements(By.CSS_SELECTOR, ".period-comparison a")))
    chrome.find_element(By.CSS_SELECTOR, ".period-comparison summary").send_keys(Keys.ENTER)
    link = chrome.find_element(By.CSS_SELECTOR, ".period-comparison a")
    assert "Download comparison" in link.text
    link.send_keys(Keys.ENTER)
    target = tmp_path / "mercora-kpis-2018-08-31_2018-08-31.csv"
    wait.until(lambda _: target.exists() and target.stat().st_size > 0)
    with target.open(encoding="utf-8-sig", newline="") as stream:
        rows = {r["metric"]: r for r in csv.DictReader(stream)}
    with duckdb.connect(str(Settings.load().duckdb_path), read_only=True) as db:
        count = db.execute("SELECT count(*) FROM fact_orders WHERE purchase_date=DATE '2018-08-31'").fetchone()[0]
    assert int(rows["orders"]["current"]) == count == 1
    assert rows["item_revenue"]["current"] == "0.00"
    assert rows["orders"]["previous_end"] == "2018-08-30"
    assert not [e['message'] for e in chrome.get_log('browser') if e['level'] == 'SEVERE']


def test_case_route_accepts_only_anonymous_customer_keys():
    from app.workspace_tools import case_route
    assert case_route(["abc123456789"], ["abc123456789", "111111111111"]) == {"page": "customers", "case": "abc123456789"}
    assert case_route(["abc123456789"], []) is None
    assert case_route([], ["abc123456789"]) is None
    assert case_route(["https://example.invalid"], ["https://example.invalid"]) is None


@pytest.mark.browser
@pytest.mark.skipif(os.getenv("RUN_BROWSER_E2E") != "1", reason="Set RUN_BROWSER_E2E=1")
def test_retention_case_round_trip_preserves_scope(chrome, local_url):
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.common.exceptions import StaleElementReferenceException

    wait = WebDriverWait(chrome, 35, ignored_exceptions=(StaleElementReferenceException,))
    chrome.get(local_url + "?page=retention&lang=en")
    wait.until(lambda d: d.find_element(By.ID, "nav-retention").get_attribute("aria-current") == "page")
    chrome.find_element(By.CSS_SELECTOR, "#window input[value='7']").click()
    # Wait for the refreshed seven-day data, rather than racing an old table.
    wait.until(lambda d: not d.find_elements(By.CSS_SELECTOR, '[data-dash-is-loading="true"]')
               and d.find_elements(By.CSS_SELECTOR, "#risk-table input[type=radio]"))
    rows = wait.until(lambda d: (r if len(r := d.find_elements(By.CSS_SELECTOR,
        "#risk-table tr:has(input[type=radio])")) > 1 else False))
    key = rows[1].find_element(By.CSS_SELECTOR, 'td[data-dash-column="Cliente"]').text
    rows[1].find_element(By.CSS_SELECTOR, "input[type=radio]").send_keys(Keys.SPACE)
    wait.until(lambda d: d.find_element(By.ID, "open-risk-case").is_enabled())
    chrome.find_element(By.ID, "open-risk-case").send_keys(Keys.ENTER)
    wait.until(lambda d: f"Customer {key}" in d.find_element(By.ID, "customer-detail").text)
    assert chrome.find_element(By.ID, "customer-search").get_attribute("value") == key
    assert chrome.find_element(By.ID, "nav-customers").get_attribute("aria-current") == "page"
    chrome.find_element(By.ID, "return-to-retention").send_keys(Keys.ENTER)
    wait.until(lambda d: d.find_elements(By.ID, "risk-table"))
    assert chrome.find_element(By.CSS_SELECTOR, "#window input[value='7']").is_selected()
    assert chrome.find_element(By.ID, "nav-retention").get_attribute("aria-current") == "page"
    assert chrome.find_element(By.TAG_NAME, "html").get_attribute("lang") == "en"
