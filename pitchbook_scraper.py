import time
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from bs4 import BeautifulSoup
import re

# CONFIGURATION - EDIT THESE SETTINGS
# ============================================================================

# Output filename (saved to parent folder)
OUTPUT_FILE = "../pitchbook_data.csv"

TEST_MODE = None

# ============================================================================

DEBUG_MODE = False

class PitchbookScraper:
    def __init__(self, driver_path=None, reuse_browser=False):
        """Initialize the scraper with Chrome driver"""
        options = webdriver.ChromeOptions()
        options.add_argument('--start-maximized')
        options.add_argument('--disable-blink-features=AutomationControlled')
        
        # In debug mode, enable remote debugging to allow reuse
        if DEBUG_MODE and reuse_browser:
            options.add_experimental_option("debuggerAddress", "127.0.0.1:9222")
            try:
                self.driver = webdriver.Chrome(options=options)
                print("✓ Connected to existing Chrome instance")
                self.reused_browser = True
            except Exception as e:
                print(f"Could not connect to existing browser: {e}")
                print("Starting new browser instance...")
                options = webdriver.ChromeOptions()
                options.add_argument('--start-maximized')
                options.add_argument('--disable-blink-features=AutomationControlled')
                options.add_argument('--remote-debugging-port=9222')
                if driver_path:
                    self.driver = webdriver.Chrome(executable_path=driver_path, options=options)
                else:
                    self.driver = webdriver.Chrome(options=options)
                self.reused_browser = False
        else:
            # Enable remote debugging port for future reuse
            if DEBUG_MODE:
                options.add_argument('--remote-debugging-port=9222')
            
            if driver_path:
                self.driver = webdriver.Chrome(executable_path=driver_path, options=options)
            else:
                self.driver = webdriver.Chrome(options=options)
            self.reused_browser = False
        
        self.wait = WebDriverWait(self.driver, 20)
        self.all_data = []
        self.browser_should_close = not DEBUG_MODE  # Default behavior
        
    def extract_headers(self):
        """Extract column headers from both fixed and scrollable tables"""
        try:
            # Wait for headers to load
            self.wait.until(EC.presence_of_element_located(
                (By.CLASS_NAME, "data-table__headers")
            ))
            
            soup = BeautifulSoup(self.driver.page_source, 'html.parser')
            
            all_headers = []
            
            if DEBUG_MODE:
                print("\n" + "="*80)
                print("DEBUG: EXTRACTING HEADERS")
                print("="*80)
            
            # First, get headers from fixed table (index column)
            fixed_header = soup.find('div', id='search-results-data-table-fixed-table')
            if fixed_header:
                fixed_thead = fixed_header.find('div', class_='data-table__thead')
                if fixed_thead:
                    fixed_cells = fixed_thead.find_all('div', class_=re.compile('data-table__cell'))
                    if DEBUG_MODE:
                        print(f"DEBUG: Found {len(fixed_cells)} fixed header cells")
                    for i, cell in enumerate(fixed_cells):
                        header_text = cell.get('data-id', '')
                        if not header_text:
                            header_text = cell.get_text(strip=True)
                        if not header_text:
                            header_text = 'index'
                        all_headers.append(header_text)
                        if DEBUG_MODE:
                            print(f"  Fixed Header {i}: '{header_text}'")
            
            # Then, get headers from scrollable table (other columns)
            header_container = soup.find('div', class_='data-table__thead')
            if not header_container:
                header_container = soup.find('div', class_=re.compile('data-table__headers'))
            
            if header_container:
                header_cells = header_container.find_all('div', class_=re.compile('data-table__cell'))
                if DEBUG_MODE:
                    print(f"DEBUG: Found {len(header_cells)} scrollable header cells")
                for i, cell in enumerate(header_cells):
                    header_text = cell.get('data-id', '')
                    if not header_text:
                        header_text = cell.get_text(strip=True)
                    if header_text:
                        all_headers.append(header_text)
                        if DEBUG_MODE:
                            print(f"  Scrollable Header {i}: '{header_text}'")
            
            # Fallback: extract from first row's data-id attributes
            if not all_headers:
                if DEBUG_MODE:
                    print("DEBUG: No headers found, using fallback from first row")
                first_row = soup.find('div', id='search-results-data-table-row-0')
                if first_row:
                    cells = first_row.find_all('div', class_=re.compile('data-table__cell'))
                    for cell in cells:
                        data_id = cell.get('data-id', f'column_{len(all_headers)}')
                        all_headers.append(data_id)
            
            print(f"\n✓ Extracted {len(all_headers)} column headers")
            if DEBUG_MODE:
                print(f"DEBUG: Headers: {all_headers}")
            return all_headers
            
        except Exception as e:
            print(f"Error extracting headers: {e}")
            if DEBUG_MODE:
                import traceback
                traceback.print_exc()
            return []
    
    def scroll_table_to_load_all_rows(self):
        """Scroll through the virtualized table to load all rows"""
        try:
            # Find the main scrollable container
            scrollable_selectors = [
                "div[class*='scrollable-area'][class*='data-table']",
                "div.scrollable-area",
                "div[id*='search-results-data-table']"
            ]
            
            scrollable_area = None
            for selector in scrollable_selectors:
                try:
                    scrollable_area = self.driver.find_element(By.CSS_SELECTOR, selector)
                    if scrollable_area:
                        if DEBUG_MODE:
                            print(f"DEBUG: Found scrollable area with selector: {selector}")
                        break
                except:
                    continue
            
            if not scrollable_area:
                print("Warning: Could not find scrollable area, data may be incomplete")
                return
            
            last_height = 0
            scroll_pause = 0.5
            max_attempts = 100
            attempt = 0
            
            print("Scrolling to load all rows...")
            
            while attempt < max_attempts:
                # Scroll down within the container
                self.driver.execute_script(
                    "arguments[0].scrollTop = arguments[0].scrollHeight", 
                    scrollable_area
                )
                time.sleep(scroll_pause)
                
                # Check if we've reached the bottom
                new_height = self.driver.execute_script(
                    "return arguments[0].scrollTop", 
                    scrollable_area
                )
                
                if new_height == last_height:
                    break
                    
                last_height = new_height
                attempt += 1
                
                if attempt % 10 == 0:
                    print(f"  Scrolling... {attempt} scrolls")
            
            # Scroll back to top to ensure all data is accessible
            self.driver.execute_script(
                "arguments[0].scrollTop = 0", 
                scrollable_area
            )
            time.sleep(1)
            
            print(f"✓ Completed scrolling after {attempt} scrolls")
            
        except Exception as e:
            print(f"Error during scrolling: {e}")
            if DEBUG_MODE:
                import traceback
                traceback.print_exc()
            print("Proceeding with available data...")
    
    def extract_table_data(self, headers):
        """Extract all visible table data from both fixed and scrollable columns"""
        soup = BeautifulSoup(self.driver.page_source, 'html.parser')
        
        if DEBUG_MODE:
            print("\n" + "="*80)
            print("DEBUG: EXTRACTING TABLE DATA")
            print("="*80)
        
        # Find all regular rows (scrollable columns)
        rows = soup.find_all('div', id=re.compile(r'search-results-data-table-row-\d+'))
        
        # Find all fixed rows (index column)
        fixed_rows = soup.find_all('div', id=re.compile(r'search-results-data-table-fixed-row-\d+'))
        
        print(f"Found {len(rows)} regular rows and {len(fixed_rows)} fixed rows")
        
        if DEBUG_MODE:
            print(f"\nDEBUG: Regular row IDs found:")
            for row in rows[:10]:  # Show first 10
                print(f"  {row.get('id')}")
            if len(rows) > 10:
                print(f"  ... and {len(rows) - 10} more")
            
            print(f"\nDEBUG: Fixed row IDs found:")
            for row in fixed_rows[:10]:  # Show first 10
                print(f"  {row.get('id')}")
            if len(fixed_rows) > 10:
                print(f"  ... and {len(fixed_rows) - 10} more")
        
        # Create dictionaries mapping row number to row element
        fixed_rows_dict = {}
        for fixed_row in fixed_rows:
            row_id = fixed_row.get('id', '')
            match = re.search(r'fixed-row-(\d+)$', row_id)
            if match:
                row_num = int(match.group(1))
                fixed_rows_dict[row_num] = fixed_row
                if DEBUG_MODE and row_num < 5:
                    print(f"DEBUG: Mapped fixed row {row_num} from ID '{row_id}'")
            elif DEBUG_MODE:
                print(f"DEBUG WARNING: Could not parse fixed row ID: '{row_id}'")
        
        rows_dict = {}
        for row in rows:
            row_id = row.get('id', '')
            match = re.search(r'data-table-row-(\d+)$', row_id)
            if match:
                row_num = int(match.group(1))
                rows_dict[row_num] = row
                if DEBUG_MODE and row_num < 5:
                    print(f"DEBUG: Mapped regular row {row_num} from ID '{row_id}'")
            elif DEBUG_MODE:
                print(f"DEBUG WARNING: Could not parse regular row ID: '{row_id}'")
        
        # Get all unique row numbers
        all_row_nums = sorted(set(list(fixed_rows_dict.keys()) + list(rows_dict.keys())))
        
        print(f"\nProcessing {len(all_row_nums)} unique rows")
        if DEBUG_MODE:
            print(f"DEBUG: Row numbers found: {all_row_nums[:20]}")  # Show first 20
            if len(all_row_nums) > 20:
                print(f"  ... and {len(all_row_nums) - 20} more")
            print(f"DEBUG: Fixed row numbers: {sorted(fixed_rows_dict.keys())[:20]}")
            print(f"DEBUG: Regular row numbers: {sorted(rows_dict.keys())[:20]}")
        
        page_data = []
        
        # Process each row by matching row numbers
        for row_num in all_row_nums:
            row_data = {}
            col_index = 0
            
            if DEBUG_MODE and row_num < 5:
                print(f"\n--- Processing Row {row_num} ---")
            
            # Extract from fixed row (index column) first
            if row_num in fixed_rows_dict:
                fixed_row = fixed_rows_dict[row_num]
                fixed_cells = fixed_row.find_all('div', class_=re.compile('data-table__cell'))
                
                if DEBUG_MODE and row_num < 5:
                    print(f"  Fixed row has {len(fixed_cells)} cells")
                
                for cell in fixed_cells:
                    col_name = cell.get('data-id', '')
                    if not col_name and col_index < len(headers):
                        col_name = headers[col_index]
                    elif not col_name:
                        col_name = f'fixed_column_{col_index}'
                    
                    # Extract cell content
                    cell_content = cell.find('div', class_=re.compile('cell-editable__content|custom-cell-format'))
                    if cell_content:
                        text = cell_content.get_text(strip=True, separator=' ')
                        text = text.replace('\xa0', '').strip()
                    else:
                        text = cell.get_text(strip=True, separator=' ')
                        text = text.replace('\xa0', '').strip()
                    
                    row_data[col_name] = text
                    col_index += 1
                    
                    if DEBUG_MODE and row_num < 3:
                        print(f"    Fixed cell: {col_name} = '{text[:50]}'")
            else:
                if DEBUG_MODE and row_num < 5:
                    print(f"  WARNING: No fixed row found for row {row_num}")
            
            # Extract from regular row (scrollable columns)
            if row_num in rows_dict:
                row = rows_dict[row_num]
                cells = row.find_all('div', class_=re.compile('data-table__cell'))
                
                if DEBUG_MODE and row_num < 5:
                    print(f"  Regular row has {len(cells)} cells")
                
                for cell in cells:
                    col_name = cell.get('data-id', '')
                    if not col_name and col_index < len(headers):
                        col_name = headers[col_index]
                    elif not col_name:
                        col_name = f'column_{col_index}'
                    
                    # Extract cell content
                    cell_content = cell.find('div', class_=re.compile('cell-editable__content'))
                    if cell_content:
                        text = cell_content.get_text(strip=True, separator=' ')
                        text = text.replace('\xa0', '').strip()
                    else:
                        text = cell.get_text(strip=True, separator=' ')
                        text = text.replace('\xa0', '').strip()
                    
                    row_data[col_name] = text
                    col_index += 1
                    
                    if DEBUG_MODE and row_num < 3:
                        print(f"    Regular cell: {col_name} = '{text[:50]}'")
            else:
                if DEBUG_MODE and row_num < 5:
                    print(f"  WARNING: No regular row found for row {row_num}")
            
            if row_data:  # Only add non-empty rows
                page_data.append(row_data)
                if DEBUG_MODE and row_num < 3:
                    print(f"  ✓ Row {row_num} added with {len(row_data)} columns")
            else:
                if DEBUG_MODE:
                    print(f"  ✗ Row {row_num} SKIPPED - no data extracted")
        
        if DEBUG_MODE:
            print(f"\nDEBUG: Total rows extracted: {len(page_data)}")
            print(f"DEBUG: Expected rows: {len(all_row_nums)}")
            if len(page_data) < len(all_row_nums):
                print(f"WARNING: Missing {len(all_row_nums) - len(page_data)} rows!")
        
        return page_data
    
    def has_next_page(self):
        """Check if there's a next page available"""
        try:
            # Look for next page button
            next_buttons = self.driver.find_elements(
                By.CSS_SELECTOR, 
                "li.pagination__next button, button[aria-label*='next' i]"
            )
            
            for button in next_buttons:
                if button.is_enabled() and button.is_displayed():
                    return True
            
            # Alternative: look for page number buttons
            current_page = self.driver.find_element(
                By.CSS_SELECTOR, 
                "button[aria-current='page']"
            )
            current_num = int(current_page.text)
            
            # Check if there's a higher page number
            all_page_buttons = self.driver.find_elements(
                By.CSS_SELECTOR, 
                "li.pagination__button button"
            )
            
            for button in all_page_buttons:
                try:
                    page_num = int(button.text)
                    if page_num > current_num:
                        return True
                except:
                    continue
            
            return False
            
        except Exception as e:
            print(f"Error checking for next page: {e}")
            return False
    
    def go_to_next_page(self):
        """Navigate to the next page"""
        try:
            # Try to find and click the next page button
            next_button = self.wait.until(
                EC.element_to_be_clickable((
                    By.CSS_SELECTOR, 
                    "li.pagination__next button"
                ))
            )
            next_button.click()
            
            # Wait for page to load
            time.sleep(2)
            
            # Wait for table to update
            self.wait.until(EC.presence_of_element_located(
                (By.CSS_SELECTOR, "div[id^='search-results-data-table-row-']")
            ))
            
            time.sleep(1)
            return True
            
        except TimeoutException:
            print("Next button not found or not clickable")
            return False
        except Exception as e:
            print(f"Error navigating to next page: {e}")
            return False
    
    def wait_for_login(self):
        """Open browser and wait for user to log in and navigate"""
        try:
            # Check if we're already on Pitchbook
            current_url = self.driver.current_url
            if "pitchbook.com" in current_url and self.reused_browser:
                print("\n✓ Already on Pitchbook, skipping login...")
                print(f"Current URL: {current_url}")
                
                # Check if we're on a valid page
                if "search" in current_url or "profile" in current_url:
                    print("✓ On a valid Pitchbook page, ready to scrape")
                    response = input("Press Enter to start scraping, or 'n' to navigate manually first: ")
                    if response.lower() == 'n':
                        print("\nNavigate to your desired page, then come back here.")
                        input("Press Enter once ready to start scraping... ")
                    time.sleep(2)
                    return
            
            # If not reused browser or not on Pitchbook, do full login flow
            print("\n✓ Opening Chrome browser...")
            self.driver.get("https://my.pitchbook.com/")
            
            print("\n" + "="*70)
            print("⏸️  PAUSED - Manual Login Required")
            print("="*70)
            print("\nInstructions:")
            print("  1. Log in to Pitchbook in the Chrome window")
            print("  2. Navigate to your search results page")
            print("  3. Come back here and press Enter to start scraping")
            print("\n" + "="*70 + "\n")
            
            input("Press Enter once you're ready to start scraping... ")
            
            print("\n✓ Starting scraper from current page...\n")
            time.sleep(2)
            
        except Exception as e:
            print(f"Error during login wait: {e}")
            if DEBUG_MODE:
                import traceback
                traceback.print_exc()
    
    def scrape_all_pages(self, max_pages=None):
        """Main method to scrape all pages"""
        try:
            # Wait for manual login first
            self.wait_for_login()
            
            current_url = self.driver.current_url
            print(f"Scraping from: {current_url}\n")
            
            # Wait for initial page load
            time.sleep(3)
            
            # Extract headers once
            headers = self.extract_headers()
            if not headers:
                print("Warning: Could not extract headers, proceeding anyway")
            
            page_num = 1
            
            while True:
                print(f"\n{'='*50}")
                print(f"Scraping page {page_num}")
                print(f"{'='*50}")
                
                # Scroll to load all rows on current page
                self.scroll_table_to_load_all_rows()
                
                # Extract data from current page
                page_data = self.extract_table_data(headers)
                print(f"Extracted {len(page_data)} rows from page {page_num}")
                
                self.all_data.extend(page_data)
                
                # Check if we should continue
                if max_pages and page_num >= max_pages:
                    print(f"Reached maximum page limit: {max_pages}")
                    break
                
                # Check for next page
                if not self.has_next_page():
                    print("No more pages available")
                    break
                
                # Go to next page
                if not self.go_to_next_page():
                    print("Could not navigate to next page")
                    break
                
                page_num += 1
                time.sleep(2)  # Brief pause between pages
            
            print(f"\n{'='*50}")
            print(f"Scraping complete! Total rows: {len(self.all_data)}")
            print(f"{'='*50}")
            
            return self.all_data
            
        except Exception as e:
            print(f"Error during scraping: {e}")
            if DEBUG_MODE:
                import traceback
                traceback.print_exc()
            return self.all_data
    
    def save_to_csv(self, filename='../pitchbook_data.csv'):
        """Save scraped data to CSV"""
        import os
        if not self.all_data:
            print("No data to save")
            return
        
        # Resolve path relative to script location
        script_dir = os.path.dirname(os.path.abspath(__file__))
        output_path = os.path.join(script_dir, filename)
        
        df = pd.DataFrame(self.all_data)
        df.to_csv(output_path, index=False, encoding='utf-8-sig')
        print(f"Data saved to {output_path}")
        print(f"Shape: {df.shape}")
        return df
    
    def close(self):
        """Close the browser"""
        if not self.browser_should_close:
            print("\n" + "="*70)
            print("DEBUG MODE: Browser left open for inspection")
            print("="*70)
            print("\nOptions:")
            print("  - Press Enter to keep browser open and exit script")
            print("  - Type 'close' to close browser and exit")
            print("  - Type 'continue' to run another scrape")
            print("="*70)
            
            choice = input("Choice: ").lower().strip()
            
            if choice == 'close':
                print("Closing browser...")
                try:
                    self.driver.quit()
                except:
                    pass
            elif choice == 'continue':
                print("Browser will stay open. Run the script again with reuse_browser=True")
                print("You can navigate to a different page now if needed.")
            else:
                print("Browser will stay open. You can manually close it when done.")
        else:
            print("Closing browser...")
            try:
                self.driver.quit()
            except Exception as e:
                print(f"Error closing browser: {e}")


# Usage example
if __name__ == "__main__":
    # Check if we should try to reuse existing browser
    reuse = False
    if DEBUG_MODE:
        print("\n" + "="*70)
        print("Browser Reuse Option")
        print("="*70)
        print("If you already have Chrome open from a previous run,")
        print("you can reuse it to save time.")
        choice = input("Reuse existing browser? (y/n): ").lower().strip()
        reuse = choice == 'y'
        print("="*70 + "\n")
    
    # Initialize scraper
    scraper = PitchbookScraper(reuse_browser=reuse)
    
    try:
        print("\n" + "="*70)
        if TEST_MODE:
            print(f"🧪 TEST MODE: Will scrape first {TEST_MODE} page(s)")
        else:
            print(f"📊 FULL MODE: Will scrape all pages")
        if DEBUG_MODE:
            print(f"🐛 DEBUG MODE: Enabled (browser will stay open)")
        print(f"💾 Output: {OUTPUT_FILE}")
        print("="*70)
        
        # Scrape pages (browser will open and wait for manual login)
        data = scraper.scrape_all_pages(max_pages=TEST_MODE)
        
        # Save to CSV
        df = scraper.save_to_csv(OUTPUT_FILE)
        
        # Display summary
        if df is not None:
            print("\n" + "="*70)
            print("✅ SCRAPING COMPLETE!")
            print("="*70)
            print("\nData Preview:")
            print(df.head(10))
            print(f"\n📋 Columns ({len(df.columns)}): {list(df.columns)}")
            print(f"📊 Total rows: {len(df)}")
            print(f"💾 Saved to: {OUTPUT_FILE}")
            print("="*70)
            
            if TEST_MODE:
                print(f"\n💡 This was a test run ({TEST_MODE} page(s)).")
                print("   To scrape all pages, set TEST_MODE = None at the top of the script")
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Scraping interrupted by user")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        if DEBUG_MODE:
            import traceback
            traceback.print_exc()
    finally:
        print("\n🔒 Handling browser...")
        scraper.close()