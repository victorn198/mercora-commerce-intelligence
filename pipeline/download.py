from __future__ import annotations

import hashlib
import shutil
import tempfile
import zipfile
from pathlib import Path

import requests

from .config import Settings
from .publish import publish_files, writer_lock

DATASET_URL = (
    "https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce"
)
# Hash the individual CSV bytes, not mutable ZIP container metadata. Update only after source review.
SOURCE_FILES = {
    "olist_customers_dataset.csv": (
        9033957,
        "983a422239e1712ded753b3bf9ecf47dc73f144d306029dcfa99e70a226883d2",
    ),
    "olist_geolocation_dataset.csv": (
        61273883,
        "b514f6fc991b9566aeba02aa5d67e2c3630f034b60a0e05aa0d082a3b66d88d6",
    ),
    "olist_order_items_dataset.csv": (
        15438671,
        "0bc4d068c4fe38cbb01bd90e8746e3c613fe7b4baef75fab7b0e329701c3e279",
    ),
    "olist_order_payments_dataset.csv": (
        5777138,
        "4f713964f2815dbbaa40b9488268c55aac3627bfce5aa96cf58d1f3616de3cc0",
    ),
    "olist_order_reviews_dataset.csv": (
        14451670,
        "012b61c7593e34f51fa614efdf802b9c7056ce6aae5307ddb93236e7cfc797d7",
    ),
    "olist_orders_dataset.csv": (
        17654914,
        "8df58ef3d2d7e9944010f7beecd9b75367f5588ec6e3c91cec19ae3345ef9ecf",
    ),
    "olist_products_dataset.csv": (
        2379446,
        "3e6569628a17fbc75fd206ee357b59e20364b9afa90f5b6cd5b4d624c58aa9cc",
    ),
    "olist_sellers_dataset.csv": (
        174703,
        "1f643d2b950373b85735e7794b20986f528d7a000432e7c6f9bcbb44d0846a0e",
    ),
    "product_category_name_translation.csv": (
        2613,
        "a81f0d1f27b27e7293f761bc79e3ce8f348ee39c4b3ed3e49bde38f478586278",
    ),
}
MAX_ARCHIVE_BYTES = 80 * 1024 * 1024


def source_is_complete(directory: Path) -> bool:
    for name, (length, digest) in SOURCE_FILES.items():
        path = directory / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size != length:
            return False
        h = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                h.update(chunk)
        if h.hexdigest() != digest:
            return False
    return True


def _extract_verified(archive: Path, stage: Path) -> None:
    if archive.stat().st_size > MAX_ARCHIVE_BYTES:
        raise ValueError("Olist archive exceeds its expected size limit")
    with zipfile.ZipFile(archive) as bundle:
        members = bundle.infolist()
        if sorted(i.filename for i in members) != sorted(SOURCE_FILES):
            raise ValueError(
                "Olist archive does not contain exactly the nine expected source files"
            )
        for info in members:
            if info.file_size != SOURCE_FILES[info.filename][0]:
                raise ValueError(f"Unexpected size for {info.filename}")
            with bundle.open(info) as src, (stage / info.filename).open("wb") as dst:
                shutil.copyfileobj(src, dst)
    if not source_is_complete(stage):
        raise ValueError(
            "Olist source fingerprint failed; existing files have not been replaced"
        )


def download_dataset(settings: Settings, force: bool = False) -> None:
    raw = settings.raw_dir
    raw.mkdir(parents=True, exist_ok=True)
    with writer_lock(raw / ".download.lock"):
        if not force and source_is_complete(raw):
            print("All nine Olist source files match the pinned release.")
            return
        with tempfile.TemporaryDirectory(dir=raw) as directory:
            stage = Path(directory)
            archive = raw / "olist.zip"
            use_cached = not force and archive.is_file() and not archive.is_symlink()
            if use_cached:
                try:
                    _extract_verified(archive, stage)
                except (zipfile.BadZipFile, ValueError, EOFError):
                    use_cached = False
            if not use_cached:
                archive = stage / "olist.zip"
                with requests.get(
                    DATASET_URL, stream=True, timeout=(15, 120)
                ) as response:
                    response.raise_for_status()
                    with archive.open("wb") as out:
                        for chunk in response.iter_content(chunk_size=1024 * 1024):
                            if out.tell() + len(chunk) > MAX_ARCHIVE_BYTES:
                                raise ValueError(
                                    "Olist download exceeds its expected size limit"
                                )
                            out.write(chunk)
                _extract_verified(archive, stage)
            replacements = [(stage / name, raw / name) for name in SOURCE_FILES]
            if not use_cached:
                replacements.append((archive, raw / "olist.zip"))
            publish_files(replacements)
    print("All nine verified Olist source files are ready.")
