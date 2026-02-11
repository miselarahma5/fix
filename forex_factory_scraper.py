"""
Forex Factory Selenium Scraper
Browser-based scraping to bypass Cloudflare and blocking
"""

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import time


class SeleniumForexFactoryScraper:
    """Selenium-based scraper for Forex Factory"""
    
    def __init__(self, headless: bool = True):
        """
        Initialize Selenium scraper
        
        Args:
            headless: Run browser in headless mode (invisible)
        """
        self.base_url = "https://www.forexfactory.com"
        self.calendar_url = f"{self.base_url}/calendar"
        self.driver = None
        self.headless = headless
        
        self.impact_levels = {
            'high': 3,
            'medium': 2,
            'low': 1,
            'holiday': 0
        }
        
        self.processed_events = set()
        self._setup_driver()
    
    def _setup_driver(self):
        """Setup Chrome driver with options"""
        try:
            chrome_options = Options()
            
            if self.headless:
                chrome_options.add_argument('--headless')
            
            # Anti-detection options
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--disable-blink-features=AutomationControlled')
            chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
            chrome_options.add_experimental_option('useAutomationExtension', False)
            
            # User agent
            chrome_options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
            
            # Install and setup driver
            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service, options=chrome_options)
            
            # Additional anti-detection
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            
            print("✅ Chrome driver initialized")
        
        except Exception as e:
            print(f"❌ Failed to setup Chrome driver: {e}")
            print("\nTrying Firefox as fallback...")
            self._setup_firefox()
    
    def _setup_firefox(self):
        """Fallback to Firefox if Chrome fails"""
        try:
            from selenium.webdriver.firefox.service import Service as FirefoxService
            from selenium.webdriver.firefox.options import Options as FirefoxOptions
            from webdriver_manager.firefox import GeckoDriverManager
            
            firefox_options = FirefoxOptions()
            if self.headless:
                firefox_options.add_argument('--headless')
            
            service = FirefoxService(GeckoDriverManager().install())
            self.driver = webdriver.Firefox(service=service, options=firefox_options)
            
            print("✅ Firefox driver initialized")
        
        except Exception as e:
            print(f"❌ Failed to setup Firefox driver: {e}")
            self.driver = None
    
    def get_calendar_events(self, date: Optional[str] = None) -> List[Dict]:
        """
        Get calendar events using Selenium
        
        Args:
            date: Date in format 'YYYY-MM-DD'
        
        Returns:
            List of events
        """
        if not self.driver:
            print("❌ No browser driver available")
            return []
        
        if date is None:
            date = datetime.now().strftime('%Y-%m-%d')
        
        date_obj = datetime.strptime(date, '%Y-%m-%d')
        month = date_obj.strftime('%b').lower()
        day = date_obj.day
        year = date_obj.year
        
        url = f"{self.calendar_url}?day={month}{day}.{year}"
        
        try:
            print(f"🌐 Loading {url} with Selenium...")
            self.driver.get(url)
            
            # Wait for page load
            time.sleep(3)
            
            # Wait for calendar table
            try:
                WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located((By.CLASS_NAME, "calendar__row"))
                )
            except:
                print("⚠️ Calendar table not found immediately, continuing anyway...")
            
            # Get page source
            page_source = self.driver.page_source
            
            # Parse with BeautifulSoup
            soup = BeautifulSoup(page_source, 'html.parser')
            events = self._parse_calendar_table(soup, date_obj)
            
            print(f"✅ Selenium scraping successful: {len(events)} events")
            return events
        
        except Exception as e:
            print(f"❌ Selenium scraping error: {e}")
            return []
    
    def _parse_calendar_table(self, soup: BeautifulSoup, date: datetime) -> List[Dict]:
        """Parse calendar table from HTML"""
        events = []
        calendar_rows = soup.find_all('tr', class_='calendar__row')
        
        if not calendar_rows:
            print("⚠️ No calendar rows found")
            return []
        
        current_time = None
        
        for row in calendar_rows:
            try:
                # Get time
                time_cell = row.find('td', class_='calendar__time')
                if time_cell and time_cell.text.strip():
                    current_time = time_cell.text.strip()
                
                # Get currency
                currency_cell = row.find('td', class_='calendar__currency')
                if not currency_cell:
                    continue
                currency = currency_cell.text.strip()
                
                # Get impact
                impact_cell = row.find('td', class_='calendar__impact')
                impact = 'low'
                if impact_cell:
                    impact_span = impact_cell.find('span')
                    if impact_span:
                        impact_class = impact_span.get('class', [])
                        if 'icon--ff-impact-red' in impact_class:
                            impact = 'high'
                        elif 'icon--ff-impact-ora' in impact_class:
                            impact = 'medium'
                        elif 'icon--ff-impact-yel' in impact_class:
                            impact = 'low'
                
                # Get event name
                event_cell = row.find('td', class_='calendar__event')
                if not event_cell:
                    continue
                event_name = event_cell.text.strip()
                
                # Get values
                actual_cell = row.find('td', class_='calendar__actual')
                forecast_cell = row.find('td', class_='calendar__forecast')
                previous_cell = row.find('td', class_='calendar__previous')
                
                actual = actual_cell.text.strip() if actual_cell else None
                forecast = forecast_cell.text.strip() if forecast_cell else None
                previous = previous_cell.text.strip() if previous_cell else None
                
                event_id = f"{date.strftime('%Y%m%d')}_{current_time}_{currency}_{event_name}"
                
                if event_id in self.processed_events:
                    continue
                
                event = {
                    'id': event_id,
                    'date': date.strftime('%Y-%m-%d'),
                    'time': current_time,
                    'currency': currency,
                    'impact': impact,
                    'impact_score': self.impact_levels.get(impact, 0),
                    'event': event_name,
                    'actual': actual,
                    'forecast': forecast,
                    'previous': previous,
                    'source': 'ForexFactory'
                }
                
                events.append(event)
                self.processed_events.add(event_id)
            
            except Exception:
                continue
        
        return events
    
    def get_high_impact_events(self, hours_ahead: int = 2) -> List[Dict]:
        """Get upcoming high impact events"""
        today_events = self.get_calendar_events()
        high_impact = [e for e in today_events if e['impact'] == 'high']
        
        now = datetime.now()
        upcoming = []
        
        for event in high_impact:
            try:
                event_time_str = event['time']
                if event_time_str and event_time_str != 'All Day':
                    event_datetime = datetime.strptime(
                        f"{event['date']} {event_time_str}",
                        '%Y-%m-%d %I:%M%p'
                    )
                    
                    time_diff = (event_datetime - now).total_seconds() / 3600
                    if -1 <= time_diff <= hours_ahead:
                        upcoming.append(event)
            except:
                continue
        
        return upcoming
    
    def close(self):
        """Close browser"""
        if self.driver:
            self.driver.quit()
            print("✅ Browser closed")
    
    def __del__(self):
        """Cleanup on deletion"""
        self.close()


class ForexFactoryNewsAnalyzer:
    """Analyzer untuk convert events ke signals"""
    
    def __init__(self):
        self.bullish_events = {
            'nfp': 0.8, 'non-farm': 0.8, 'employment': 0.6,
            'unemployment': -0.6, 'jobless': -0.6,
            'gdp': 0.7, 'retail sales': 0.6, 'manufacturing': 0.5,
            'pmi': 0.5, 'cpi': 0.5, 'inflation': 0.5,
            'interest rate': 0.9, 'rate decision': 0.9,
            'fomc': 0.8, 'ecb': 0.8, 'boe': 0.8,
        }
    
    def analyze_event(self, event: Dict) -> Dict:
        """Analyze event and generate signal"""
        currency = event['currency']
        event_name = event['event'].lower()
        actual = event.get('actual')
        forecast = event.get('forecast')
        impact = event['impact']
        
        sentiment = 'NEUTRAL'
        sentiment_score = 0.0
        strength = 'weak'
        
        if actual and forecast:
            try:
                actual_clean = actual.replace('%', '').replace('K', '').replace('M', '').replace('B', '')
                forecast_clean = forecast.replace('%', '').replace('K', '').replace('M', '').replace('B', '')
                
                actual_val = float(actual_clean)
                forecast_val = float(forecast_clean)
                
                diff_pct = ((actual_val - forecast_val) / abs(forecast_val)) * 100 if forecast_val != 0 else 0
                
                event_multiplier = 0.5
                for keyword, multiplier in self.bullish_events.items():
                    if keyword in event_name:
                        event_multiplier = multiplier
                        break
                
                if diff_pct > 0:
                    sentiment_score = min(diff_pct / 100 * event_multiplier, 1.0)
                    sentiment = 'LONG' if sentiment_score > 0.3 else 'NEUTRAL'
                elif diff_pct < 0:
                    sentiment_score = max(diff_pct / 100 * event_multiplier, -1.0)
                    sentiment = 'SHORT' if sentiment_score < -0.3 else 'NEUTRAL'
                
                if impact == 'high':
                    sentiment_score *= 1.5
                elif impact == 'medium':
                    sentiment_score *= 1.0
                else:
                    sentiment_score *= 0.5
                
                sentiment_score = max(min(sentiment_score, 1.0), -1.0)
                
                abs_score = abs(sentiment_score)
                if abs_score >= 0.7:
                    strength = 'very_strong'
                elif abs_score >= 0.5:
                    strength = 'strong'
                elif abs_score >= 0.3:
                    strength = 'moderate'
                else:
                    strength = 'weak'
            except:
                pass
        
        return {
            'event': event,
            'sentiment_score': round(sentiment_score, 3),
            'signal': sentiment,
            'strength': strength,
            'affected_currencies': [currency],
            'news_text': f"{currency} {event['event']}: {sentiment}",
            'source': 'ForexFactory'
        }


# Test
if __name__ == "__main__":
    print("""
    ╔═══════════════════════════════════════════════════════════════════╗
    ║     SELENIUM FOREX FACTORY SCRAPER - TEST                        ║
    ╚═══════════════════════════════════════════════════════════════════╝
    """)
    
    print("\n🌐 Initializing browser (Chrome/Firefox)...")
    scraper = SeleniumForexFactoryScraper(headless=True)
    
    if scraper.driver:
        print("\n✅ Browser ready! Fetching calendar...")
        
        events = scraper.get_calendar_events()
        
        if events:
            print(f"\n✅ SUCCESS! Found {len(events)} events\n")
            
            high_impact = [e for e in events if e['impact'] == 'high']
            print(f"🔴 HIGH IMPACT: {len(high_impact)} events")
            for event in high_impact[:5]:
                print(f"   • {event['time']} - {event['currency']} - {event['event']}")
                if event.get('actual'):
                    print(f"     Actual: {event['actual']} | Forecast: {event.get('forecast', 'N/A')}")
        else:
            print("\n⚠️ No events found")
        
        scraper.close()
    else:
        print("\n❌ Failed to initialize browser")
        print("\nMake sure you have Chrome or Firefox installed!")