# Pitchbook Data Scraper

A Python-based web scraper for extracting data from Pitchbook search results tables. Handles virtualized tables with both fixed and scrollable columns, and supports multi-page scraping.

## Features

- **Automated scrolling** to load all rows in virtualized tables
- **Multi-page support** with automatic pagination
- **Dual-table extraction** for fixed columns (like index) and scrollable columns
- **Test mode** for quick validation before full scrapes
- **CSV export** with proper encoding for special characters

## Requirements

```bash
pip install selenium pandas beautifulsoup4
```

You'll also need Chrome and ChromeDriver installed on your system.

## Configuration

Edit these settings at the top of the script:

```python
# Test mode: Set to a number (e.g., 3) to scrape only that many pages
# Set to None to scrape all pages
TEST_MODE = 3

# Output filename
OUTPUT_FILE = "pitchbook_data.csv"
```

## Usage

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

## Output

The script creates a CSV file with:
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