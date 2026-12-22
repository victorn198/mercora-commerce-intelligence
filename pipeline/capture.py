"""Regenerate portfolio screenshots only after each real, localized page renders."""
from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .config import Settings


PAGES = ("command", "revenue", "retention", "customers", "trust")
READY = {
    "command": "#action-table tbody tr, #action-table td",
    "revenue": "#revenue-detail tbody tr, #revenue-detail td",
    "retention": "#cohort-chart .main-svg",
    "customers": "#customer-results td",
    "trust": "#quality-table td",
}


def _url(base_url: str, page: str, lang: str) -> str:
    parts = urlsplit(base_url)
    query = dict(parse_qsl(parts.query))
    query.update(page=page, lang=lang)
    return urlunsplit(parts._replace(query=urlencode(query), fragment=""))


def capture_screenshots(settings: Settings, base_url: str = "http://127.0.0.1:8050/") -> Path:
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait

    from .browser_support import headless_chrome

    output = settings.root / "docs" / "images"
    output.parent.mkdir(parents=True, exist_ok=True)
    # Never remove the existing screenshots because Chrome failed to launch or a
    # translated callback was still loading. Stage all ten before replacing any.
    with TemporaryDirectory(dir=output.parent, prefix=".mercora-images-") as tmp:
        staged = Path(tmp)
        with headless_chrome(width=1440, height=1350) as driver:
            wait = WebDriverWait(driver, 30)
            for lang in ("pt", "en"):
                (staged / lang).mkdir()
                for page in PAGES:
                    driver.get(_url(base_url, page, lang))
                    wait.until(lambda d: d.find_elements(By.CSS_SELECTOR, READY[page]))
                    wait.until(lambda d: "active" in d.find_element(By.ID, f"language-{lang}").get_attribute("class").split())
                    wait.until(lambda d: not d.find_elements(By.CSS_SELECTOR, '[data-dash-is-loading="true"]'))
                    if page in ("command", "revenue", "retention"):
                        wait.until(lambda d: d.execute_script(
                            "const p=[...document.querySelectorAll('#page-content .js-plotly-plot')];"
                            "return p.length>0 && p.every(g=>g._fullLayout && g.querySelector('.main-svg'));"
                        ))
                    target = staged / lang / f"{page}.png"
                    if not driver.save_screenshot(str(target)) or target.stat().st_size < 20_000:
                        raise RuntimeError(f"Incomplete screenshot: {lang}/{page}")
        for png in staged.glob("*/*.png"):
            dest = output / png.relative_to(staged)
            dest.parent.mkdir(parents=True, exist_ok=True)
            png.replace(dest)
    print(f"Screenshots captured: {output}")
    return output
