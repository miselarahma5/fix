"""
Forex Factory News Scraper - IMPROVED VERSION
With better timeout, retry mechanism, and Cloudflare bypass
"""

import requests
from bs4 import BeautifulSoup
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import time
import json
import random


class ImprovedForexFactoryNewsScraper:
    """Improved scraper with better reliability"""
    
    def __init__(self):
        """Initialize improved scraper"""
        self.base_url = "https://www.forexfactory.com"
        self.calendar_url = f"{self.base_url}/calendar"
        
        # Rotating user agents untuk bypass detection
        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        ]
        
        # Session untuk connection pooling
        self.session = requests.Session()
        
        # Cache
        self.cache = {}
        self.cache_duration = 300  # 5 minutes
        
        # Impact levels
        self.impact_levels = {
            'high': 3,
            'medium': 2,
            'low': 1,
            'holiday': 0
        }
        
        self.processed_events = set()
    
    def _get_headers(self) -> Dict:
        """Get randomized headers"""
        return {
            'User-Agent': random.choice(self.user_agents),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Cache-Control': 'max-age=0',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Sec-Fetch-User': '?1',
            'DNT': '1'
        }
    
    def get_calendar_events(self, date: Optional[str] = None, max_retries: int = 3) -> List[Dict]:
        """
        Get events with retry mechanism
        
        Args:
            date: Date in format 'YYYY-MM-DD'
            max_retries: Max retry attempts
        
        Returns:
            List of events
        """
        if date is None:
            date = datetime.now().strftime('%Y-%m-%d')
        
        # Check cache first
        cache_key = f"events_{date}"
        if cache_key in self.cache:
            cache_time, cached_data = self.cache[cache_key]
            if time.time() - cache_time < self.cache_duration:
                print(f"✅ Using cached data (age: {int(time.time() - cache_time)}s)")
                return cached_data
        
        # Format date untuk URL
        date_obj = datetime.strptime(date, '%Y-%m-%d')
        month = date_obj.strftime('%b').lower()
        day = date_obj.day
        year = date_obj.year
        
        url = f"{self.calendar_url}?day={month}{day}.{year}"
        
        # Retry mechanism
        for attempt in range(max_retries):
            try:
                print(f"📡 Attempt {attempt + 1}/{max_retries}: Fetching {url}")
                
                # Use session with timeout
                response = self.session.get(
                    url,
                    headers=self._get_headers(),
                    timeout=30,  # Increased from 10 to 30
                    allow_redirects=True
                )
                
                if response.status_code == 200:
                    soup = BeautifulSoup(response.content, 'html.parser')
                    events = self._parse_calendar_table(soup, date_obj)
                    
                    # Cache results
                    self.cache[cache_key] = (time.time(), events)
                    
                    print(f"✅ Successfully fetched {len(events)} events")
                    return events
                
                elif response.status_code == 403:
                    print(f"⚠️ Access forbidden (403). Trying with different user-agent...")
                    time.sleep(2)
                    continue
                
                elif response.status_code == 503:
                    print(f"⚠️ Service unavailable (503). Retrying in 5 seconds...")
                    time.sleep(5)
                    continue
                
                else:
                    print(f"❌ HTTP {response.status_code}")
                    if attempt < max_retries - 1:
                        time.sleep(3)
                        continue
            
            except requests.exceptions.Timeout:
                print(f"⏱️ Timeout on attempt {attempt + 1}")
                if attempt < max_retries - 1:
                    print(f"   Retrying in {(attempt + 1) * 2} seconds...")
                    time.sleep((attempt + 1) * 2)
                    continue
            
            except requests.exceptions.ConnectionError as e:
                print(f"🔌 Connection error on attempt {attempt + 1}: {str(e)[:100]}")
                if attempt < max_retries - 1:
                    print(f"   Retrying in {(attempt + 1) * 3} seconds...")
                    time.sleep((attempt + 1) * 3)
                    continue
            
            except Exception as e:
                print(f"❌ Unexpected error on attempt {attempt + 1}: {str(e)[:100]}")
                if attempt < max_retries - 1:
                    time.sleep(3)
                    continue
        
        # All retries failed
        print("❌ All retry attempts failed")
        
        # Return cached data if available (even if expired)
        if cache_key in self.cache:
            print("⚠️ Using expired cached data as fallback")
            return self.cache[cache_key][1]
        
        return []
    
    def _parse_calendar_table(self, soup: BeautifulSoup, date: datetime) -> List[Dict]:
        """Parse calendar table - same as before"""
        events = []
        calendar_rows = soup.find_all('tr', class_='calendar__row')
        
        if not calendar_rows:
            return []
        
        current_time = None
        
        for row in calendar_rows:
            try:
                time_cell = row.find('td', class_='calendar__time')
                if time_cell and time_cell.text.strip():
                    current_time = time_cell.text.strip()
                
                currency_cell = row.find('td', class_='calendar__currency')
                if not currency_cell:
                    continue
                currency = currency_cell.text.strip()
                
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
                
                event_cell = row.find('td', class_='calendar__event')
                if not event_cell:
                    continue
                event_name = event_cell.text.strip()
                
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
    
    def test_connection(self) -> bool:
        """Test if can connect to Forex Factory"""
        try:
            print("🔍 Testing connection to Forex Factory...")
            response = self.session.get(
                self.base_url,
                headers=self._get_headers(),
                timeout=15
            )
            
            if response.status_code == 200:
                print("✅ Connection successful!")
                return True
            else:
                print(f"⚠️ Connection returned status {response.status_code}")
                return False
        
        except Exception as e:
            print(f"❌ Connection test failed: {str(e)[:100]}")
            return False


# Keep the analyzer class same as before
class ForexFactoryNewsAnalyzer:
    """Analyzer untuk convert events ke trading signals"""
    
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
        """Analyze event - same as before"""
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


# Demo
if __name__ == "__main__":
    print("""
    ╔═══════════════════════════════════════════════════════════════════╗
    ║     FOREX FACTORY SCRAPER - IMPROVED VERSION - TEST              ║
    ╚═══════════════════════════════════════════════════════════════════╝
    """)
    
    scraper = ImprovedForexFactoryNewsScraper()
    
    # Test connection first
    print("\n🔍 Testing connection...")
    if scraper.test_connection():
        print("\n✅ Connection OK! Trying to fetch calendar...")
        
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
            print("\n⚠️ No events found (might be weekend/holiday)")
    
    else:
        print("\n❌ Connection test failed")
        print("\nPossible solutions:")
        print("1. Check your internet connection")
        print("2. Try using VPN")
        print("3. Check if ForexFactory.com is accessible in your browser")
        print("4. Use alternative news source (Investing.com)")