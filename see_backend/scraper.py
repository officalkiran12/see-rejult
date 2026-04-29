import time
import random
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup

class SEEScraper:
    def __init__(self, headless=True, use_mock=False):
        self.url = "https://see.ntc.net.np/results/grade"
        self.headless = headless
        self.use_mock = use_mock

    def get_captcha(self):
        """Fetches the real captcha image from the official portal."""
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context()
            page = context.new_page()
            try:
                page.goto(self.url)
                # Find the captcha image element (placeholder selector)
                captcha_img = page.wait_for_selector("img[alt='captcha']", timeout=5000)
                if captcha_img:
                    img_base64 = captcha_img.screenshot()
                    import base64
                    return base64.b64encode(img_base64).decode('utf-8')
                return None
            finally:
                browser.close()

    def scrape(self, symbol, dob, captcha_value=None):
        """
        Scrapes the SEE result from Nepal Telecom portal.
        """
        if self.use_mock:
            print("Using Mock Mode for testing...")
            return self.get_mock_data(symbol, dob)

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=self.headless)
            context = browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            page = context.new_page()
            
            try:
                print(f"Navigating to {self.url}...")
                page.goto(self.url, wait_until="networkidle")
                
                # Fill the form
                # Note: These selectors are based on common patterns and might need adjustment 
                # if the portal structure changes.
                page.fill("input[name='symbol']", symbol)
                page.fill("input[name='dob']", dob)
                
                # CAPTCHA Handling
                if captcha_value:
                    print(f"Filling CAPTCHA with: {captcha_value}")
                    page.fill("input[name='captcha']", captcha_value)
                else:
                    if not self.headless:
                        print("Please solve the CAPTCHA manually in the browser window...")
                        # Wait for user to fill captcha and click submit
                        # We wait for the result table to appear
                        page.wait_for_selector(".result-table", timeout=60000)
                    else:
                        raise Exception("CAPTCHA required but no value provided and running in headless mode.")

                # Click submit if not already done by manual interaction
                if page.is_visible("button[type='submit']"):
                    page.click("button[type='submit']")
                
                # Wait for result to load
                print("Waiting for result page...")
                page.wait_for_selector(".result-table", timeout=10000)
                
                # Extract HTML
                html_content = page.content()
                return self.parse_html(html_content, symbol, dob)

            except Exception as e:
                print(f"Scraping error: {e}")
                # Save screenshot for debugging
                page.screenshot(path="error_screenshot.png")
                return None
            finally:
                browser.close()

    def parse_html(self, html, symbol, dob):
        """Parses the result page HTML to extract structured data."""
        soup = BeautifulSoup(html, 'html.parser')
        
        # This parsing logic depends on the specific table structure of the site
        # We assume a standard table structure for the demonstration
        try:
            # Example extraction (Mocking the exact selectors based on typical result portals)
            # In a real scenario, you'd inspect the actual result table
            
            # Find student info (usually in a specific div or table)
            # Use 'string' instead of 'text' for modern BS4
            name_label = soup.find(string=lambda s: s and "Student's Name" in s)
            name = name_label.find_next().get_text(strip=True) if name_label else "N/A"
            
            school_label = soup.find(string=lambda s: s and "School" in s)
            school = school_label.find_next().get_text(strip=True) if school_label else "N/A"
            
            # Find subjects and grades
            subjects = {}
            # Try to find any table if .result-table is missing
            table = soup.find('table', class_='result-table') or soup.find('table')
            if table:
                rows = table.find_all('tr')[1:] # Skip header
                for row in rows:
                    cols = row.find_all('td')
                    if len(cols) >= 2:
                        subject_name = cols[0].text.strip()
                        grade = cols[1].text.strip()
                        subjects[subject_name] = grade
            
            # Calculate GPA and final result based on Nepali SEE rules
            # Rules: If any subject has 'NG', 'E', or '00', it is a FAIL/NON GRADED.
            # Minimum passing grade is usually 'D' (1.6 grade point)
            
            is_pass = True
            for grade in subjects.values():
                if grade in ["NG", "E", "00", "0", "F"]:
                    is_pass = False
                    break
            
            # Find GPA (placeholder for extraction logic)
            gpa_element = soup.find(string=lambda s: s and "GPA" in s)
            gpa = gpa_element.find_next().get_text(strip=True) if gpa_element else "0.00"
            
            # If any subject failed, the overall result is NG
            final_result = "PASS" if is_pass else "NON GRADED (NG)"
            
            return {
                "name": name,
                "symbol_number": symbol,
                "school": school,
                "dob": dob,
                "subjects": subjects,
                "gpa": gpa,
                "result": final_result
            }
        except Exception as e:
            print(f"Parsing error: {e}")
            return None

    def get_mock_data(self, symbol, dob):
        """Returns realistic mock data for testing."""
        time.sleep(2) # Simulate delay
        
        # If symbol ends in '99', return a FAIL case for testing
        is_fail_test = symbol.endswith('99')
        
        return {
            "name": "RAM KUMAR SHARMA",
            "symbol_number": symbol,
            "school": "SHREE JANATA SECONDARY SCHOOL, KATHMANDU",
            "dob": dob,
            "subjects": {
                "Compulsory English": "A",
                "Compulsory Nepali": "A+",
                "Compulsory Mathematics": "A+" if not is_fail_test else "00",
                "Compulsory Science": "B+",
                "Social Studies": "A",
                "Optional Mathematics": "A+"
            },
            "gpa": "3.45" if not is_fail_test else "1.20",
            "result": "PASS" if not is_fail_test else "NON GRADED (NG)"
        }

if __name__ == "__main__":
    # Test scrape (Manual mode)
    scraper = SEEScraper(headless=False)
    result = scraper.scrape("00100200", "2065-05-12")
    print(result)
