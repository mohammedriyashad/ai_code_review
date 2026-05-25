import os
from dotenv import load_dotenv

# Load environment variables from .env if present
load_dotenv()

class AppConfig:
    def __init__(self):
        self._gemini_api_key = os.getenv("GEMINI_API_KEY", "")
        self._github_pat = os.getenv("GITHUB_PAT", "")
        self._default_model = os.getenv("DEFAULT_MODEL", "gemini-1.5-flash")
        
    @property
    def gemini_api_key(self):
        return self._gemini_api_key
        
    @gemini_api_key.setter
    def gemini_api_key(self, value):
        self._gemini_api_key = value.strip()
        # Also set it in environment for libraries that check it
        os.environ["GEMINI_API_KEY"] = self._gemini_api_key
        
    @property
    def github_pat(self):
        return self._github_pat
        
    @github_pat.setter
    def github_pat(self, value):
        self._github_pat = value.strip()
        os.environ["GITHUB_PAT"] = self._github_pat
        
    @property
    def default_model(self):
        return self._default_model
        
    @default_model.setter
    def default_model(self, value):
        self._default_model = value.strip()

# Global config instance
config = AppConfig()
