import argparse
import csv
import json
import math
import os
import re
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import List, Optional, Tuple

from datetime import datetime
import requests
from bs4 import BeautifulSoup

BASE_URL = "https://sipp.pn-padang.go.id"
DEFAULT_LIST_PATH = "/list_perkara"
DEFAULT_LIST_URL = f"{BASE_URL}{DEFAULT_LIST_PATH}"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)
DEFAULT_OUTPUT_DIR = os.getenv("SIPP_OUTPUT_DIR", "data")
DEFAULT_MAX_PAGES = int(os.getenv("SIPP_MAX_PAGES", "1"))
DEFAULT_START_PAGE = int(os.getenv("SIPP_START_PAGE", "1"))
DEFAULT_DELAY = float(os.getenv("SIPP_PAGE_DELAY", "0"))
DEFAULT_SORT_COL = os.getenv("SIPP_SORT_COL", "2")
DEFAULT_FETCH_RETRIES = int(os.getenv("SIPP_FETCH_RETRIES", "3"))
DEFAULT_FETCH_BACKOFF = float(os.getenv("SIPP_FETCH_BACKOFF", "2"))


@dataclass
class CaseRecord:
    nomor: str
    tanggal_register: str
    klasifikasi: str
    para_pihak: str
    status: str
    lama_proses: str
    detail_link: Optional[str]


def create_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
        }
    )
    return session


def fetch_html(
    url: str,
    *,
    session: requests.Session,
    referer: Optional[str] = None,
    retries: int = DEFAULT_FETCH_RETRIES,
    backoff: float = DEFAULT_FETCH_BACKOFF,
) -> str:
    attempt = 0
    while True:
        attempt += 1
        headers = {}
        if referer:
            headers["Referer"] = referer

        response = session.get(url, timeout=45, headers=headers)

        try:
            response.raise_for_status()
            return response.text
        except requests.HTTPError as exc:
            status_code = exc.response.status_code if exc.response else None
            retriable = status_code in {403, 415, 429, 500, 502, 503, 504}
            if attempt >= max(1, retries) or not retriable:
                raise
            sleep_time = backoff * attempt
            print(
                f"[SIPP Scraper] Permintaan ke {url} gagal (status {status_code}). Ulangi dalam {sleep_time:.1f} detik..."
            )
            time.sleep(sleep_time)


def _find_cases_table(soup: BeautifulSoup):
    table = soup.select_one("#tablePerkaraAll")
    if table:
        return table
    return soup.select_one("table.cssTable")



def parse_cases(html: str, source_url: str = "") -> List[CaseRecord]:
    soup = BeautifulSoup(html, "html.parser")
    table = _find_cases_table(soup)
    if not table:
        raise RuntimeError(
            f"Tabel data perkara tidak ditemukan pada halaman {source_url or 'SIPP'}."
        )

    records: List[CaseRecord] = []
    for row in table.select("tbody tr"):
        cols = [col.get_text(separator=" ", strip=True) for col in row.find_all("td")]
        if len(cols) < 7:
            continue
        if cols[0].strip().lower() == "no":
            continue

        # Handle different date formats (e.g., '28 Nov 2025' or '28-11-2025')
        try:
            tanggal_register = datetime.strptime(cols[2], "%d %b %Y")  # Handling '28 Nov 2025'
        except ValueError:
            try:
                tanggal_register = datetime.strptime(cols[2], "%d-%m-%Y")  # Handling '28-11-2025'
            except ValueError:
                print(f"Format tanggal tidak dikenali: {cols[2]}")
                continue

        # Only add records from 2020 onward
        if tanggal_register.year >= 2020:
            link_tag = row.select_one("td a[href]")
            detail_link = link_tag["href"] if link_tag else None

            record = CaseRecord(
                nomor=cols[1],
                tanggal_register=cols[2],
                klasifikasi=cols[3],
                para_pihak=cols[4],
                status=cols[5],
                lama_proses=cols[6],
                detail_link=detail_link,
            )
            records.append(record)

    return records



def extract_page_context(html: str) -> Tuple[Optional[str], Optional[int], Optional[int]]:
    soup = BeautifulSoup(html, "html.parser")

    enc_input = soup.select_one('input[name="enc"]')
    enc_value = (
        enc_input["value"].strip() if enc_input and enc_input.get("value") else None
    )

    pagination_script = ""
    for script in soup.find_all("script"):
        text = script.string or ""
        if "pagination" in text and "totalPage" in text:
            pagination_script = text
            break

    total_items = None
    items_per_page = None

    if pagination_script:
        total_match = re.search(r"var\s+totalPage\s*=\s*'(\d+)'", pagination_script)
        if total_match:
            total_items = int(total_match.group(1))

        per_match = re.search(r"itemsOnPage\s*:\s*(\d+)", pagination_script)
        if per_match:
            items_per_page = int(per_match.group(1))

    return enc_value, total_items, items_per_page


def build_page_url(base_url: str, page_number: int, enc: str, sort_col: str) -> str:
    base = base_url.rstrip("/")
    if page_number <= 1:
        return base
    if not enc:
        raise ValueError("Parameter 'enc' tidak ditemukan; tidak dapat membuka halaman berikutnya.")
    return f"{base}/page/{page_number}/{enc}/key/col/{sort_col}"


def save_as_json(records: List[CaseRecord], output_path: Path) -> None:
    data = [asdict(record) for record in records]
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def save_as_csv(records: List[CaseRecord], output_path: Path) -> None:
    with output_path.open("w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(
            csvfile,
            fieldnames=[
                "nomor",
                "tanggal_register",
                "klasifikasi",
                "para_pihak",
                "status",
                "lama_proses",
                "detail_link",
            ],
        )
        writer.writeheader()
        for record in records:
            writer.writerow(asdict(record))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scraper data perkara SIPP PN Padang.")
    parser.add_argument(
        "--url",
        default=os.getenv("SIPP_LIST_URL", DEFAULT_LIST_URL),
        help="URL dasar daftar perkara (default: %(default)s)",
    )
    parser.add_argument(
        "--output-dir",
        default=DEFAULT_OUTPUT_DIR,
        help="Folder output penyimpanan data (default: %(default)s)",
    )
    parser.add_argument(
        "--start-page",
        type=int,
        default=DEFAULT_START_PAGE,
        help="Halaman awal yang akan diambil (default: %(default)s)",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=DEFAULT_MAX_PAGES,
        help="Jumlah halaman yang akan diambil. Nilai <=0 berarti seluruh halaman (default: %(default)s)",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=DEFAULT_DELAY,
        help="Jeda (detik) antar permintaan halaman (default: %(default)s)",
    )
    parser.add_argument(
        "--sort-col",
        default=DEFAULT_SORT_COL,
        help="Kolom pengurutan yang digunakan oleh endpoint SIPP (default: %(default)s)",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=DEFAULT_FETCH_RETRIES,
        help="Jumlah percobaan ulang saat permintaan halaman gagal (default: %(default)s)",
    )
    parser.add_argument(
        "--backoff",
        type=float,
        default=DEFAULT_FETCH_BACKOFF,
        help="Faktor jeda eksponensial antar percobaan ulang (default: %(default)s)",
    )
    return parser.parse_args()


def determine_last_page(
    total_items: Optional[int],
    items_per_page: Optional[int],
    start_page: int,
    max_pages: int,
) -> Optional[int]:
    total_pages = (
        math.ceil(total_items / items_per_page)
        if total_items and items_per_page
        else None
    )
    if max_pages <= 0:
        return total_pages
    target_last = start_page + max_pages - 1
    if total_pages:
        return min(target_last, total_pages)
    return target_last


def scrape_pages(
    base_url: str,
    first_page_html: str,
    enc: Optional[str],
    start_page: int,
    last_page: Optional[int],
    sort_col: str,
    delay: float,
    session: requests.Session,
    retries: int,
    backoff: float,
) -> List[CaseRecord]:
    records: List[CaseRecord] = []
    current_page = start_page
    final_page = last_page if last_page and last_page >= start_page else start_page
    first_page_used = False
    previous_url: Optional[str] = None

    while current_page <= final_page:
        if current_page == 1 and not first_page_used:
            page_url = base_url
            html = first_page_html
            first_page_used = True
        else:
            page_url = build_page_url(base_url, current_page, enc or "", sort_col)
            html = fetch_html(
                page_url,
                session=session,
                referer=previous_url or base_url,
                retries=retries,
                backoff=backoff,
            )

        print(f"[SIPP Scraper] Memproses halaman {current_page} ({page_url})")
        page_records = parse_cases(html, page_url)
        records.extend(page_records)

        previous_url = page_url
        current_page += 1
        if delay > 0 and current_page <= final_page:
            time.sleep(delay)

    return records


def main() -> None:
    args = parse_args()

    if args.start_page < 1:
        raise ValueError("start-page harus >= 1")

    session = create_session()

    print("[SIPP Scraper] Mengambil metadata halaman awal...")
    first_page_html = fetch_html(
        args.url,
        session=session,
        retries=args.retries,
        backoff=args.backoff,
    )
    enc, total_items, items_per_page = extract_page_context(first_page_html)
    print(
        f"[SIPP Scraper] Parameter enc ditemukan: {bool(enc)} | total perkara: {total_items} | per halaman: {items_per_page}"
    )

    last_page = determine_last_page(
        total_items=total_items,
        items_per_page=items_per_page,
        start_page=args.start_page,
        max_pages=args.max_pages,
    )

    if last_page is None:
        print("[SIPP Scraper] Total halaman tidak diketahui; scraper akan berhenti di halaman awal.")
        last_page = args.start_page

    cases = scrape_pages(
        base_url=args.url,
        first_page_html=first_page_html,
        enc=enc,
        start_page=args.start_page,
        last_page=last_page,
        sort_col=args.sort_col,
        delay=args.delay,
        session=session,
        retries=args.retries,
        backoff=args.backoff,
    )

    print(
        f"[SIPP Scraper] Selesai mengambil {len(cases)} perkara dari halaman {args.start_page} hingga {last_page}."
    )

    output_dir = Path(args.output_dir)
    output_dir.mkdir(exist_ok=True)

    json_path = output_dir / "sipp_cases.json"
    csv_path = output_dir / "sipp_cases.csv"

    save_as_json(cases, json_path)
    save_as_csv(cases, csv_path)

    print(f"[SIPP Scraper] Data tersimpan pada:\n- {json_path}\n- {csv_path}")


if __name__ == "__main__":
    main()

