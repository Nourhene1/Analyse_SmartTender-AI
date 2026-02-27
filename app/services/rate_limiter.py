# app/services/ai/rate_limiter.py
import time
from collections import deque
from threading import Lock


class RateLimiter:
    """
    Simple rate limiter to prevent hitting API limits
    Groq free tier: ~30 requests per minute, ~14400 per day
    """
    def __init__(self, max_requests_per_minute=25, max_requests_per_day=10000):
        self.max_rpm = max_requests_per_minute
        self.max_rpd = max_requests_per_day
        
        # Track request timestamps
        self.minute_window = deque(maxlen=max_requests_per_minute)
        self.day_window = deque(maxlen=max_requests_per_day)
        
        self.lock = Lock()
    
    def wait_if_needed(self):
        """
        Wait if we're about to exceed rate limits
        """
        with self.lock:
            now = time.time()
            
            # Clean old timestamps (older than 60 seconds)
            while self.minute_window and now - self.minute_window[0] > 60:
                self.minute_window.popleft()
            
            # Clean old timestamps (older than 24 hours)
            while self.day_window and now - self.day_window[0] > 86400:
                self.day_window.popleft()
            
            # Check minute limit
            if len(self.minute_window) >= self.max_rpm:
                sleep_time = 60 - (now - self.minute_window[0]) + 1
                if sleep_time > 0:
                    print(f"⏳ Rate limit: waiting {sleep_time:.1f}s before next request...")
                    time.sleep(sleep_time)
                    now = time.time()
                    self.minute_window.clear()
            
            # Check day limit
            if len(self.day_window) >= self.max_rpd:
                sleep_time = 86400 - (now - self.day_window[0]) + 1
                if sleep_time > 0:
                    print(f"⚠️ Daily rate limit reached! Waiting {sleep_time/3600:.1f} hours...")
                    raise Exception(f"Daily Groq API limit reached. Try again in {sleep_time/3600:.1f} hours.")
            
            # Record this request
            self.minute_window.append(now)
            self.day_window.append(now)


# Global rate limiter instance
groq_rate_limiter = RateLimiter(max_requests_per_minute=25, max_requests_per_day=10000)