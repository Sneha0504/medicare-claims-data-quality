"""Download the CMS DE-SynPUF files we need for the project.

For each sample we grab:
  - the 2008, 2009 and 2010 Beneficiary Summary files
  - the 2008-2010 Inpatient Claims file
  - the 2008-2010 Outpatient Claims file

The file names on the CMS site are not consistent (the Sample 1 2010
beneficiary link even uses a "sample_20" slug), so instead of guessing the
names we open each sample's download page and scrape the real .zip links.

If the network is blocked the script prints the pages to open and the target
folder, then exits without an error so the rest of the pipeline can be run by
hand later.
"""

import os
import re
import sys
import zipfile
from urllib.parse import urljoin

import requests

# the two sample download pages (CMS redirects these to the current URLs)
BASE = "https://www.cms.gov"
SAMPLE_PAGES = {
    1: BASE + "/research-statistics-data-and-systems/downloadable-public-use-files/synpufs/desample01",
    2: BASE + "/research-statistics-data-and-systems/downloadable-public-use-files/synpufs/desample02",
}

# where the zips and csvs go
RAW_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "raw")
RAW_DIR = os.path.abspath(RAW_DIR)

# a friendly browser-ish header so the site does not block us
HEADERS = {"User-Agent": "Mozilla/5.0 (data-quality-project)"}


def get_page(url):
    """Return the html of a page, or None if we cannot reach it."""
    try:
        r = requests.get(url, headers=HEADERS, timeout=60, allow_redirects=True)
        r.raise_for_status()
        return r.text
    except requests.exceptions.RequestException as err:
        print("Could not reach", url)
        print("  reason:", err)
        return None


def find_zip_links(html):
    """Pull the de1_0 .zip hrefs we care about out of a page.

    Returns a dict like {"bene_2008": url, "bene_2009": url, "bene_2010": url,
    "inpatient": url, "outpatient": url}. Each sample page has exactly one link
    per category, so taking the first match is enough and it also handles the
    sample_20 quirk on the Sample 1 2010 beneficiary file.
    """
    hrefs = re.findall(r'href="([^"]+\.zip)"', html, flags=re.IGNORECASE)

    wanted = {}
    for href in hrefs:
        low = href.lower()
        if "de1_0" not in low:
            continue
        if "2008_beneficiary" in low and "bene_2008" not in wanted:
            wanted["bene_2008"] = urljoin(BASE, href)
        elif "2009_beneficiary" in low and "bene_2009" not in wanted:
            wanted["bene_2009"] = urljoin(BASE, href)
        elif "2010_beneficiary" in low and "bene_2010" not in wanted:
            wanted["bene_2010"] = urljoin(BASE, href)
        elif "inpatient_claims" in low and "inpatient" not in wanted:
            wanted["inpatient"] = urljoin(BASE, href)
        elif "outpatient_claims" in low and "outpatient" not in wanted:
            wanted["outpatient"] = urljoin(BASE, href)
    return wanted


def csv_already_there(sample, key):
    """Check if we have already unzipped a csv for this sample and category.

    The csv names inside the zips follow the DE1_0_..._Sample_N.csv pattern, so
    we look for a matching file in data/raw to keep the script idempotent.
    """
    year = key.split("_")[-1] if key.startswith("bene") else None
    for name in os.listdir(RAW_DIR):
        low = name.lower()
        if not low.endswith(".csv"):
            continue
        if f"sample_{sample}" not in low:
            continue
        if key.startswith("bene") and year is not None and f"{year}_beneficiary" in low:
            return os.path.join(RAW_DIR, name)
        if key == "inpatient" and "inpatient" in low:
            return os.path.join(RAW_DIR, name)
        if key == "outpatient" and "outpatient" in low:
            return os.path.join(RAW_DIR, name)
    return None


def download_zip(url, dest):
    """Stream a zip file to disk."""
    r = requests.get(url, headers=HEADERS, timeout=600, stream=True, allow_redirects=True)
    r.raise_for_status()
    with open(dest, "wb") as f:
        for chunk in r.iter_content(chunk_size=1024 * 256):
            if chunk:
                f.write(chunk)


def unzip_csv(zip_path):
    """Extract the csv(s) from a zip into data/raw and return the paths."""
    out = []
    with zipfile.ZipFile(zip_path) as z:
        for member in z.namelist():
            if member.lower().endswith(".csv"):
                z.extract(member, RAW_DIR)
                out.append(os.path.join(RAW_DIR, member))
    return out


def count_rows(csv_path):
    """Count data rows in a csv (minus the header), reading line by line."""
    with open(csv_path, "r", encoding="utf-8", errors="replace") as f:
        n = sum(1 for _ in f)
    return max(n - 1, 0)


def handle_one(sample, key, url):
    """Download + unzip one file if we do not already have the csv."""
    existing = csv_already_there(sample, key)
    if existing:
        rows = count_rows(existing)
        print(f"  skip (already have) {key:<12} {os.path.basename(existing)}  rows={rows}")
        return rows

    zip_name = url.split("/")[-1]
    zip_path = os.path.join(RAW_DIR, f"sample{sample}_{zip_name}")
    print(f"  downloading {key:<12} from {url}")
    download_zip(url, zip_path)
    csvs = unzip_csv(zip_path)
    os.remove(zip_path)

    total = 0
    for c in csvs:
        rows = count_rows(c)
        total += rows
        print(f"    unzipped {os.path.basename(c)}  rows={rows}")
    return total


def print_manual_instructions():
    """Tell the user exactly what to download by hand if the network is blocked."""
    print()
    print("Network looks blocked. Download these pages in a browser and grab the")
    print("de1_0 .zip links, then unzip the CSVs into:")
    print("  ", RAW_DIR)
    print()
    for sample, page in SAMPLE_PAGES.items():
        print(f"Sample {sample} page: {page}")
    print()
    print("From each page you need: 2008, 2009 and 2010 Beneficiary Summary,")
    print("the Inpatient Claims file, and the Outpatient Claims file.")


def main():
    os.makedirs(RAW_DIR, exist_ok=True)
    grand_total = 0
    reached_any = False

    for sample, page in SAMPLE_PAGES.items():
        print(f"Sample {sample}: {page}")
        html = get_page(page)
        if html is None:
            continue
        reached_any = True

        links = find_zip_links(html)
        needed = ["bene_2008", "bene_2009", "bene_2010", "inpatient", "outpatient"]
        missing = [k for k in needed if k not in links]
        if missing:
            print("  WARNING could not find links for:", ", ".join(missing))

        for key in needed:
            if key in links:
                grand_total += handle_one(sample, key, links[key])
        print()

    if not reached_any:
        print_manual_instructions()
        sys.exit(0)

    print("Done. Rows downloaded/confirmed across all files (incl. beneficiary):", grand_total)


if __name__ == "__main__":
    main()
