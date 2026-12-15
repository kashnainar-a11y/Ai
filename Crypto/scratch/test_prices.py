import sys
sys.path.insert(0, r"c:\Users\AnnaM\OneDrive\Documents\Ai\Crypto")
import json
from crypto_helper import fetch_live_crypto_prices

prices = fetch_live_crypto_prices()
print("Live prices count:", len(prices))
