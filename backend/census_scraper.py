import requests
from bs4 import BeautifulSoup
import csv
import time

BASE_URL = "https://www.censusindia2011.com/gujarat/ahmadabad/ahmadabad-city/ahmadabad-m-corp-ward-no-{:04d}-population.html"

HEADERS = {
    # Some sites block requests that don't look like they're coming from a browser.
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
}


def extract_number(text):
    """
    Pulls out the first number found in a string, ignoring commas.
    e.g. "45,231" -> 45231.0
    Returns None if nothing numeric is found.
    """
    cleaned = "".join(ch for ch in text if ch.isdigit() or ch == ".")
    if cleaned == "":
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def scrape_ward(ward_number):
    """
    Fetches and parses a single ward's census page.
    Returns a dict with population and elderly_pct, or None if the page
    couldn't be parsed (so you can spot which wards need manual entry).
    """
    url = BASE_URL.format(ward_number)

    try:
        response = requests.get(url, headers=HEADERS, timeout=15)
        response.raise_for_status()
    except requests.RequestException as e:
        print(f"Ward {ward_number}: FAILED to fetch page ({e})")
        return None

    soup = BeautifulSoup(response.text, "html.parser")

    population = None
    literacy_pct = None
    sc_pct = None

    # This site's "Population Facts" table uses simple label/value rows.
    # We scan every row looking for the labels we actually need, rather
    # than relying on a fixed table position.
    rows = soup.find_all("tr")
    for row in rows:
        cells = row.find_all(["td", "th"])
        if len(cells) < 2:
            continue

        label = cells[0].get_text(strip=True).lower()
        value_text = cells[1].get_text(strip=True)

        # Match "Population" but NOT "Male Population" / "Female Population"
        # / "Children Population" -- those rows also contain the word
        # "population" so we need to exclude them specifically.
        if (label == "population") and population is None:
            population = extract_number(value_text)

        if label == "literacy" and literacy_pct is None:
            literacy_pct = extract_number(value_text)

        if "scheduled caste" in label or label.startswith("sc "):
            sc_pct = extract_number(value_text)

    if population is None:
        print(f"Ward {ward_number}: could not find 'Population' on the page "
              f"(site layout may differ from expected — check manually: {url})")
        return None

    if literacy_pct is None:
        print(f"Ward {ward_number}: population found ({population}) but no literacy "
              f"figure — you may need to fill it manually for this ward.")

    return {
        "population": population,
        "literacy_pct": literacy_pct if literacy_pct is not None else 0,
        "sc_pct": sc_pct if sc_pct is not None else 0,
    }


def scrape_all_wards(start=1, end=48, delay_seconds=1):
    """
    Loops through ward numbers `start` to `end` and scrapes each page.
    `delay_seconds` adds a pause between requests so we're not hammering
    the site with 48 rapid-fire requests.
    """
    results = {}
    for ward_number in range(start, end + 1):
        print(f"Scraping ward {ward_number}...")
        data = scrape_ward(ward_number)
        results[ward_number] = data
        time.sleep(delay_seconds)
    return results


def write_to_csv(results, output_path="ward_vulnerability_scraped.csv"):
    """
    Writes scraped results to a CSV: ward_id, ward_name, population,
    literacy_pct, sc_pct. These are the fields actually available from
    this census source and used as vulnerability proxies.
    """
    with open(output_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["ward_id", "ward_name", "population", "literacy_pct", "sc_pct"])

        for ward_number, data in results.items():
            if data is None:
                # Page failed to scrape -- write a blank row so it's still
                # visible in the CSV and you know to fill it in by hand.
                writer.writerow([ward_number, f"Ward {ward_number:02d}", 0, 0, 0])
            else:
                writer.writerow([
                    ward_number,
                    f"Ward {ward_number:02d}",
                    data["population"],
                    data["literacy_pct"],
                    data["sc_pct"],
                ])

    print(f"\nSaved results to {output_path}")


if __name__ == "__main__":
    results = scrape_all_wards(1, 48)
    write_to_csv(results)

    failed = [w for w, d in results.items() if d is None]
    if failed:
        print(f"\n{len(failed)} ward(s) failed to scrape and need manual entry: {failed}")
    else:
        print("\nAll 48 wards scraped successfully.")