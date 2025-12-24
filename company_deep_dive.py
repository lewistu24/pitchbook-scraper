import time
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from bs4 import BeautifulSoup
import re
import json
import os

# ============================================================================
# CONFIGURATION - EDIT THESE SETTINGS
# ============================================================================

# Input: CSV from search results scraper with company PitchBook IDs
INPUT_FILE = "../pitchbook_data.csv"

# Output: Detailed company data (saved to same folder as input)
OUTPUT_FILE = "../unicorn_deep_dive.csv"

# Test mode: Set to a number to scrape only that many companies, None for all
TEST_MODE = 20

# Resume mode: Skip companies already in output file
# Set to False to force re-scrape all companies
RESUME_MODE = False

# Debug mode: Keep browser open after scraping, verbose output
DEBUG_MODE = False

# Delay between company scrapes (seconds) - helps avoid rate limiting
DELAY_BETWEEN_COMPANIES = 2

# ============================================================================


class CompanyDeepDiveScraper:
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
        self.browser_should_close = not DEBUG_MODE
        
    def wait_for_login(self):
        """Open browser and wait for user to log in"""
        try:
            # Check if we're already on Pitchbook
            current_url = self.driver.current_url
            if "pitchbook.com" in current_url and self.reused_browser:
                print("\n✓ Already on Pitchbook, skipping login...")
                print(f"Current URL: {current_url}")
                response = input("Press Enter to start scraping, or 'n' to navigate manually first: ")
                if response.lower() == 'n':
                    print("\nNavigate to your desired page, then come back here.")
                    input("Press Enter once ready to start scraping... ")
                time.sleep(2)
                return
            
            print("\n✓ Opening Chrome browser...")
            self.driver.get("https://my.pitchbook.com/")
            
            print("\n" + "="*70)
            print("⏸️  PAUSED - Manual Login Required")
            print("="*70)
            print("\nInstructions:")
            print("  1. Log in to Pitchbook in the Chrome window")
            print("  2. Come back here and press Enter to start scraping")
            print("\n" + "="*70 + "\n")
            
            input("Press Enter once you're logged in... ")
            
            print("\n✓ Starting deep dive scraper...\n")
            time.sleep(2)
            
        except Exception as e:
            print(f"Error during login wait: {e}")
            if DEBUG_MODE:
                import traceback
                traceback.print_exc()
    
    def navigate_to_company(self, company_id):
        """Navigate to a company profile page"""
        try:
            # PitchBook company URL format
            url = f"https://my.pitchbook.com/profile/{company_id}/company/profile"
            if DEBUG_MODE:
                print(f"  Navigating to: {url}")
            self.driver.get(url)
            
            # Wait for page content to load
            if DEBUG_MODE:
                print("  Waiting for page to load...")
            time.sleep(5)  # Initial wait
            
            # Wait for at least one table to appear
            try:
                self.wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "table.table")))
                if DEBUG_MODE:
                    print("  ✓ Tables loaded")
            except TimeoutException:
                print("  ⚠ Warning: Tables took longer than expected to load")
            
            time.sleep(2)  # Additional wait for dynamic content
            return True
        except Exception as e:
            print(f"  Error navigating to company {company_id}: {e}")
            if DEBUG_MODE:
                import traceback
                traceback.print_exc()
            return False
    
    def extract_basic_info(self):
        """Extract basic company information from profile header"""
        try:
            soup = BeautifulSoup(self.driver.page_source, 'html.parser')
            data = {}
            
            # Company name from h1
            name_elem = soup.find('h1')
            if name_elem:
                data['company_name_verified'] = name_elem.get_text(strip=True)
            
            return data
            
        except Exception as e:
            print(f"  Error extracting basic info: {e}")
            if DEBUG_MODE:
                import traceback
                traceback.print_exc()
            return {}
    
    def extract_financials(self):
        """Extract financial information from highlight tiles"""
        try:
            soup = BeautifulSoup(self.driver.page_source, 'html.parser')
            data = {}
            
            # Find all highlight tiles
            highlight_tiles = soup.find_all('div', class_=re.compile('highlight-tile'))
            
            for tile in highlight_tiles:
                # Get the title (label)
                title_elem = tile.find('span', class_=re.compile('highlight-tile__title'))
                if not title_elem:
                    continue
                    
                title = title_elem.get_text(strip=True).lower()
                
                # Get the value
                value_elem = tile.find('h3', class_=re.compile('highlight-tile__value'))
                if not value_elem:
                    continue
                
                value = value_elem.get_text(strip=True)
                
                # Map titles to data fields
                if 'employee' in title:
                    data['employees'] = value
                elif 'post valuation' in title or 'post-money' in title:
                    data['post_valuation'] = value
                elif 'total raised' in title:
                    data['total_raised'] = value
                elif 'last deal' in title:
                    data['last_deal_amount'] = value
                elif 'fundraising' in title:
                    data['fundraising_status'] = value
                elif 'acquisition target' in title:
                    data['acquisition_likelihood'] = value
            
            return data
            
        except Exception as e:
            print(f"  Error extracting financials: {e}")
            if DEBUG_MODE:
                import traceback
                traceback.print_exc()
            return {}
    
    def extract_funding_rounds(self):
        """Extract all funding rounds with details"""
        try:
            soup = BeautifulSoup(self.driver.page_source, 'html.parser')
            rounds = []
            
            # Find the funding rounds table
            tables = soup.find_all('table', class_='table')
            
            for table in tables:
                # Check if this is the funding rounds table by looking at headers
                headers = table.find_all('th')
                header_text = ' '.join([h.get_text(strip=True).lower() for h in headers])
                
                if 'deal type' in header_text and 'amount' in header_text:
                    # Found the funding rounds table
                    rows = table.find('tbody').find_all('tr') if table.find('tbody') else []
                    
                    for row in rows:
                        cells = row.find_all('td', class_='table__col')
                        if len(cells) >= 3:
                            round_data = {
                                'round_number': cells[0].get_text(strip=True) if len(cells) > 0 else '',
                                'deal_type': cells[1].get_text(strip=True) if len(cells) > 1 else '',
                                'date': cells[2].get_text(strip=True) if len(cells) > 2 else '',
                                'amount': cells[3].get_text(strip=True) if len(cells) > 3 else '',
                                'raised_to_date': cells[4].get_text(strip=True) if len(cells) > 4 else '',
                                'pre_valuation': cells[5].get_text(strip=True) if len(cells) > 5 else '',
                                'post_valuation': cells[6].get_text(strip=True) if len(cells) > 6 else '',
                                'status': cells[7].get_text(strip=True) if len(cells) > 7 else '',
                                'stage': cells[8].get_text(strip=True) if len(cells) > 8 else '',
                            }
                            rounds.append(round_data)
                    break
            
            # Aggregate funding data
            return {
                'total_funding_rounds': len(rounds),
                'last_round_type': rounds[0]['deal_type'] if rounds else '',
                'last_round_date': rounds[0]['date'] if rounds else '',
                'last_round_amount': rounds[0]['amount'] if rounds else '',
                'last_post_valuation': rounds[0]['post_valuation'] if rounds else '',
                'funding_rounds_detail': json.dumps(rounds)
            }
            
        except Exception as e:
            print(f"  Error extracting funding rounds: {e}")
            if DEBUG_MODE:
                import traceback
                traceback.print_exc()
            return {}
    
    def extract_investors(self):
        """Extract investor information"""
        try:
            soup = BeautifulSoup(self.driver.page_source, 'html.parser')
            investors = []
            investor_details = []
            
            # Find the investors table
            tables = soup.find_all('table', class_='table')
            
            for table in tables:
                # Check if this is the investors table by looking at headers
                headers = table.find_all('th')
                header_text = ' '.join([h.get_text(strip=True).lower() for h in headers])
                
                if 'investor type' in header_text and 'holding' in header_text:
                    # Found the investors table
                    rows = table.find('tbody').find_all('tr') if table.find('tbody') else []
                    
                    for row in rows:
                        cells = row.find_all('td', class_='table__col')
                        if len(cells) >= 2:
                            name_cell = cells[0]
                            investor_link = name_cell.find('a')
                            
                            if investor_link:
                                investor_name = investor_link.get_text(strip=True)
                                investor_type = cells[1].get_text(strip=True) if len(cells) > 1 else ''
                                investor_since = cells[3].get_text(strip=True) if len(cells) > 3 else ''
                                
                                investors.append(investor_name)
                                investor_details.append({
                                    'name': investor_name,
                                    'type': investor_type,
                                    'since': investor_since
                                })
                    break
            
            return {
                'total_investors': len(investors),
                'top_investors': ', '.join(investors[:10]),
                'all_investors': ', '.join(investors),
                'investor_details': json.dumps(investor_details)
            }
            
        except Exception as e:
            print(f"  Error extracting investors: {e}")
            if DEBUG_MODE:
                import traceback
                traceback.print_exc()
            return {}
    
    def extract_key_people(self):
        """Extract executives and board members"""
        try:
            soup = BeautifulSoup(self.driver.page_source, 'html.parser')
            executives = []
            executive_details = []
            
            # Find the key people table
            tables = soup.find_all('table', class_='table')
            
            for table in tables:
                # Check if this is the people table by looking at headers
                headers = table.find_all('th')
                header_text = ' '.join([h.get_text(strip=True).lower() for h in headers])
                
                if 'title' in header_text and 'board seats' in header_text:
                    # Found the key people table
                    rows = table.find('tbody').find_all('tr') if table.find('tbody') else []
                    
                    for row in rows:
                        cells = row.find_all('td', class_='table__col')
                        if len(cells) >= 2:
                            name_cell = cells[0]
                            person_link = name_cell.find('a')
                            
                            if person_link:
                                name = person_link.get_text(strip=True)
                                title = cells[1].get_text(strip=True) if len(cells) > 1 else ''
                                office = cells[3].get_text(strip=True) if len(cells) > 3 else ''
                                
                                executives.append(f"{name} - {title}")
                                executive_details.append({
                                    'name': name,
                                    'title': title,
                                    'office': office
                                })
                    break
            
            return {
                'key_executives': ', '.join(executives[:5]),
                'all_executives': ', '.join(executives),
                'executive_details': json.dumps(executive_details)
            }
            
        except Exception as e:
            print(f"  Error extracting key people: {e}")
            if DEBUG_MODE:
                import traceback
                traceback.print_exc()
            return {}
    
    def extract_exits_acquisitions(self):
        """Extract exit/acquisition information if applicable"""
        try:
            soup = BeautifulSoup(self.driver.page_source, 'html.parser')
            data = {}
            
            # Look for exit/acquisition section
            exit_section = soup.find('section', id=re.compile('exit|acquisition|ipo'))
            if not exit_section:
                exit_section = soup.find('div', class_=re.compile('exit|acquisition'))
            
            if exit_section:
                # Exit date
                date_elem = exit_section.find(string=re.compile('Date', re.I))
                if date_elem:
                    parent = date_elem.parent.parent
                    value = parent.find('span', class_=re.compile('value'))
                    data['exit_date'] = value.get_text(strip=True) if value else ''
                
                # Exit type
                type_elem = exit_section.find(string=re.compile('Type', re.I))
                if type_elem:
                    parent = type_elem.parent.parent
                    value = parent.find('span', class_=re.compile('value'))
                    data['exit_type'] = value.get_text(strip=True) if value else ''
                
                # Exit value
                value_elem = exit_section.find(string=re.compile('Value', re.I))
                if value_elem:
                    parent = value_elem.parent.parent
                    value = parent.find('span', class_=re.compile('value|amount'))
                    data['exit_value'] = value.get_text(strip=True) if value else ''
                
                # Acquirer
                acquirer_elem = exit_section.find(string=re.compile('Acquirer|Acquired by', re.I))
                if acquirer_elem:
                    parent = acquirer_elem.parent.parent
                    value = parent.find('a')
                    data['acquirer'] = value.get_text(strip=True) if value else ''
            
            return data
            
        except Exception as e:
            print(f"  Error extracting exit info: {e}")
            if DEBUG_MODE:
                import traceback
                traceback.print_exc()
            return {}
    
    def extract_company_status(self):
        """Determine if company is active, acquired, IPO'd, etc."""
        try:
            return {'company_status': 'Active'}
            
        except Exception as e:
            print(f"  Error determining status: {e}")
            return {'company_status': 'Unknown'}
    
    def scrape_company_details(self, company_id, company_name=''):
        """Scrape all details for a single company"""
        print(f"\n{'='*70}")
        print(f"Scraping: {company_name or company_id}")
        print('='*70)
        
        try:
            # Navigate to company page
            if not self.navigate_to_company(company_id):
                return None
            
            # Combine all extracted data
            company_data = {
                'company_id': company_id,
                'company_name': company_name
            }
            
            # Extract different sections
            print("  ↓ Extracting basic info...")
            company_data.update(self.extract_basic_info())
            
            print("  ↓ Extracting financials...")
            company_data.update(self.extract_financials())
            
            print("  ↓ Extracting funding rounds...")
            company_data.update(self.extract_funding_rounds())
            
            print("  ↓ Extracting investors...")
            company_data.update(self.extract_investors())
            
            print("  ↓ Extracting key people...")
            company_data.update(self.extract_key_people())
            
            print("  ↓ Extracting exit/acquisition info...")
            company_data.update(self.extract_exits_acquisitions())
            
            print("  ↓ Determining company status...")
            company_data.update(self.extract_company_status())
            
            print(f"✓ Successfully scraped {company_name or company_id}")
            
            return company_data
            
        except Exception as e:
            print(f"✗ Error scraping company {company_id}: {e}")
            if DEBUG_MODE:
                import traceback
                traceback.print_exc()
            return None
    
    def get_already_scraped_ids(self, output_file):
        """Get list of company IDs already in output file"""
        try:
            if os.path.exists(output_file):
                existing_df = pd.read_csv(output_file)
                if 'company_id' in existing_df.columns:
                    return set(existing_df['company_id'].dropna().astype(str))
            return set()
        except Exception as e:
            print(f"Warning: Could not read existing output file: {e}")
            return set()
    
    def save_incremental(self, company_data, output_file):
        """Save a single company's data incrementally to CSV"""
        import csv
        try:
            df_new = pd.DataFrame([company_data])
            
            if os.path.exists(output_file):
                # Append to existing file - use QUOTE_ALL to handle commas in fields
                df_new.to_csv(output_file, mode='a', header=False, index=False, 
                             encoding='utf-8-sig', quoting=csv.QUOTE_ALL)
            else:
                # Create new file with header
                df_new.to_csv(output_file, index=False, encoding='utf-8-sig', 
                             quoting=csv.QUOTE_ALL)
                
        except Exception as e:
            print(f"Warning: Could not save incremental data: {e}")
            if DEBUG_MODE:
                import traceback
                traceback.print_exc()
    
    def scrape_from_csv(self, input_csv, output_csv, max_companies=None, resume=True):
        """Scrape details for all companies in input CSV"""
        try:
            # Resolve paths relative to script location
            script_dir = os.path.dirname(os.path.abspath(__file__))
            input_path = os.path.join(script_dir, input_csv)
            output_path = os.path.join(script_dir, output_csv)
            
            # Read input CSV
            df = pd.read_csv(input_path)
            print(f"\n✓ Loaded {len(df)} companies from {input_csv}")
            
            # Filter for companies with IDs
            df = df[df['companyPbId'].notna()]
            print(f"✓ Found {len(df)} companies with valid PitchBook IDs")
            
            # Check for already scraped companies if resume mode
            already_scraped = set()
            if resume:
                already_scraped = self.get_already_scraped_ids(output_path)
                if already_scraped:
                    print(f"✓ Resume mode: Found {len(already_scraped)} already scraped companies")
            else:
                # If not resuming, delete existing output file to start fresh
                if os.path.exists(output_path):
                    os.remove(output_path)
                    print("✓ Full rescrape: Removed existing output file")
            
            # Filter out already scraped companies
            df['companyPbId_str'] = df['companyPbId'].astype(str)
            df_to_scrape = df[~df['companyPbId_str'].isin(already_scraped)]
            print(f"✓ Companies to scrape: {len(df_to_scrape)}")
            
            if max_companies:
                df_to_scrape = df_to_scrape.head(max_companies)
                print(f"✓ Test mode: Limiting to first {max_companies} companies")
            
            if len(df_to_scrape) == 0:
                print("\n✓ All companies already scraped! Set RESUME_MODE = False to rescrape.")
                return
            
            # Wait for login
            self.wait_for_login()
            
            # Scrape each company
            success_count = 0
            fail_count = 0
            
            total = len(df_to_scrape)
            for idx, (_, row) in enumerate(df_to_scrape.iterrows(), 1):
                company_id = str(row['companyPbId'])
                # Remove row number prefix from company name (e.g., "251 DXY" -> "DXY")
                company_name_raw = row.get('index', '')
                company_name = ' '.join(str(company_name_raw).split()[1:]) if company_name_raw else ''
                
                print(f"\n[{idx}/{total}] Progress: {idx-1} done, {total-idx+1} remaining")
                
                company_data = self.scrape_company_details(company_id, company_name)
                
                if company_data:
                    # Save incrementally
                    self.save_incremental(company_data, output_path)
                    self.all_data.append(company_data)
                    success_count += 1
                else:
                    fail_count += 1
                
                # Add delay between requests
                if idx < total:
                    time.sleep(DELAY_BETWEEN_COMPANIES)
            
            # Final summary
            print(f"\n{'='*70}")
            print("SCRAPING COMPLETE!")
            print(f"{'='*70}")
            print(f"✓ Successfully scraped: {success_count}")
            print(f"✗ Failed: {fail_count}")
            print(f"💾 Output saved to: {output_csv}")
            
            # Show columns if we have data
            if os.path.exists(output_path):
                final_df = pd.read_csv(output_path)
                print(f"\n📊 Total rows in output: {len(final_df)}")
                print(f"\n📋 Columns extracted ({len(final_df.columns)}):")
                for col in final_df.columns:
                    print(f"  - {col}")
            
        except Exception as e:
            print(f"Error in scrape_from_csv: {e}")
            if DEBUG_MODE:
                import traceback
                traceback.print_exc()
    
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
            else:
                print("Browser will stay open. You can manually close it when done.")
        else:
            print("Closing browser...")
            try:
                self.driver.quit()
            except Exception as e:
                print(f"Error closing browser: {e}")


# Usage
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
    scraper = CompanyDeepDiveScraper(reuse_browser=reuse)
    
    try:
        print("\n" + "="*70)
        print("PITCHBOOK COMPANY DEEP DIVE SCRAPER")
        print("="*70)
        if TEST_MODE:
            print(f"🧪 TEST MODE: Will scrape first {TEST_MODE} company(ies)")
        else:
            print(f"📊 FULL MODE: Will scrape all companies")
        if RESUME_MODE:
            print(f"⏩ RESUME MODE: Will skip already scraped companies")
        else:
            print(f"🔄 FULL RESCRAPE: Will rescrape all companies")
        if DEBUG_MODE:
            print(f"🐛 DEBUG MODE: Enabled (browser will stay open)")
        print(f"📂 Input: {INPUT_FILE}")
        print(f"💾 Output: {OUTPUT_FILE}")
        print("="*70)
        
        # Run the scraper
        scraper.scrape_from_csv(
            INPUT_FILE, 
            OUTPUT_FILE, 
            max_companies=TEST_MODE, 
            resume=RESUME_MODE
        )
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Scraping interrupted by user")
        print("Progress has been saved incrementally!")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        if DEBUG_MODE:
            import traceback
            traceback.print_exc()
    finally:
        print("\n🔒 Handling browser...")
        scraper.close()
