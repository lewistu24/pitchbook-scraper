# Pitchbook Data Scraper

A Python-based web scraper suite for extracting data from Pitchbook. Includes two scrapers:

1. **Search Results Scraper** (`pitchbook_scraper.py`) - Scrapes company lists from search results
2. **Deep Dive Scraper** (`company_deep_dive.py`) - Scrapes detailed company profiles

## Features

### Search Results Scraper
- **Automated scrolling** to load all rows in virtualized tables
- **Multi-page support** with automatic pagination
- **Dual-table extraction** for fixed columns (like index) and scrollable columns
- **Test mode** for quick validation before full scrapes
- **CSV export** with proper encoding for special characters

### Deep Dive Scraper
- **Profile scraping** for detailed company information
- **Incremental saving** - progress saved after each company
- **Resume mode** - skip already scraped companies
- **Extracts**: financials, funding rounds, investors, key people, exit info

## Requirements

```bash
pip install selenium pandas beautifulsoup4
```

You'll also need Chrome and ChromeDriver installed on your system.

## Workflow

### Step 1: Scrape Search Results

First, use the search results scraper to get a list of companies:

```bash
python pitchbook_scraper.py
```

This creates `pitchbook_data.csv` in the parent folder with company IDs.

### Step 2: Deep Dive on Companies

Then, use the deep dive scraper to get detailed info on each company:

```bash
python company_deep_dive.py
```

This reads from `pitchbook_data.csv` and creates `unicorn_deep_dive.csv`.

---

## Search Results Scraper Configuration

Edit settings at the top of `pitchbook_scraper.py`:

```python
# Test mode: Set to a number (e.g., 3) to scrape only that many pages
# Set to None to scrape all pages
TEST_MODE = 3

# Output filename
OUTPUT_FILE = "pitchbook_data.csv"
```

## Search Results Scraper Usage

1. **Run the script:**
   ```bash
   python pitchbook_scraper.py
   ```

2. **Login manually:**
   - Chrome will open to Pitchbook's login page
   - Reload page manually if login doesn't load 
   - Log in with your credentials
   - Navigate to your desired search results page
   - Return to the terminal and press Enter

3. **Wait for completion:**
   - The scraper will automatically scroll through all rows
   - Extract data from all visible columns
   - Navigate through all pages (or the number specified in TEST_MODE)
   - Save results to CSV

---

## Deep Dive Scraper Configuration

Edit settings at the top of `company_deep_dive.py`:

```python
# Input: CSV from search results scraper
INPUT_FILE = "../pitchbook_data.csv"

# Output: Detailed company data
OUTPUT_FILE = "../unicorn_deep_dive.csv"

# Test mode: Set to a number to scrape only that many companies
TEST_MODE = 5  # Set to None for all companies

# Resume mode: Skip companies already scraped
# Set to False to force re-scrape all companies
RESUME_MODE = True

# Debug mode: Keep browser open, verbose output
DEBUG_MODE = False
```

## Deep Dive Scraper Usage

1. **Run the script:**
   ```bash
   python company_deep_dive.py
   ```

2. **Login manually** when Chrome opens

3. **Wait for completion** - progress is saved after each company

### Resume vs Full Rescrape

- **Resume mode** (`RESUME_MODE = True`): Skips companies already in output CSV
- **Full rescrape** (`RESUME_MODE = False`): Deletes existing output and starts fresh

This is useful if you update the scraper logic and need to re-scrape all companies.

### Deep Dive Output Fields

| Field | Description |
|-------|-------------|
| `company_id` | PitchBook ID |
| `company_name` | Company name from input |
| `company_name_verified` | Name from profile page |
| `employees` | Employee count |
| `post_valuation` | Post-money valuation |
| `total_raised` | Total funding raised |
| `total_funding_rounds` | Number of funding rounds |
| `last_round_type` | Type of most recent round |
| `last_round_date` | Date of most recent round |
| `last_round_amount` | Amount of most recent round |
| `total_investors` | Number of investors |
| `top_investors` | Top 10 investors |
| `key_executives` | Top 5 executives |
| `funding_rounds_detail` | JSON of all funding rounds |
| `investor_details` | JSON of all investors |
| `executive_details` | JSON of all executives |

---

## Output

The search scraper creates a CSV file with:
- All columns from the Pitchbook search results table
- One row per result
- UTF-8 encoding with BOM for Excel compatibility

**Example output:**
```
Shape: (100, 6)
Columns: ['index', 'preferredVerticals', 'hqLocation', 'legalName', 'capitalUnderManagement', 'description']
```

## How It Works

1. **Header Extraction:** Identifies column names from both fixed and scrollable table sections
2. **Row Loading:** Scrolls vertically to trigger lazy-loading of all table rows
3. **Data Extraction:** Matches row numbers between fixed and scrollable tables, extracting cell contents
4. **Pagination:** Automatically clicks through pages until all results are collected
5. **CSV Export:** Combines all data and exports to a structured CSV file

## Test Mode

To quickly test the scraper without processing all pages:

```python
TEST_MODE = 3  # Scrape only first 3 pages
```

Once validated, set to `None` for full scraping:

```python
TEST_MODE = None  # Scrape all pages
```

## Tips

- **First run:** Use TEST_MODE to validate the scraper is working correctly
- **Large datasets:** The scraper handles hundreds of pages, but may take time
- **Network issues:** If the scraper fails mid-run, the partial data is still saved
- **Column names:** Headers are extracted from `data-id` attributes or cell text

## Troubleshooting

**Issue:** Missing rows in output
- Check that the table is fully loaded before starting
- Increase scroll pause time in `scroll_table_to_load_all_rows()`

**Issue:** Can't find elements
- Pitchbook may have updated their HTML structure
- Check the CSS selectors in `extract_headers()` and `extract_table_data()`

**Issue:** Pagination not working
- Verify the "next page" button selectors in `has_next_page()` and `go_to_next_page()`

## License

Free to use and modify as needed.