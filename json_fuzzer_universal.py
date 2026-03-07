# ==============================================================================
#                      Mobile Offerwall - IDOR Case Study
#            Supporting Exploit: In-Game Currency Manipulation via MitM
#
# Author: Alaqmar Morawala
# Date: August 2025
#
# Description:
# This mitmproxy script exploits an IDOR vulnerability in the game's configuration
# delivery. It intercepts the response for a specific JSON configuration file
# and modifies it in transit to alter core game mechanics.
#
# The modified configuration sets gift cooldowns to zero and multiplies rewards
# by a massive factor, enabling the infinite generation of in-game currency.
# It also blocks all analytics traffic to provide a "stealth mode" for the user
# while they are collecting resources.
# ==============================================================================

import mitmproxy.http
import json

# --- 1. CONFIGURATION ---

# The specific URL of the configuration file we want to modify
TARGET_JSON_URL = "https://rtkofficial.s3.us-west-2.amazonaws.com/ForestCleaner/ForestCleanerAdUnitsIOS.json"

# The malicious JSON payload we will inject into the response
MODIFIED_JSON_PAYLOAD = """
{
  "InAppPurchases": [
    { "name": "Banner", "AdUnit": ["263212dcfb0b53e5"] },
    { "name": "Inter", "AdUnit": ["67c126528d7fd466"] },
    { "name": "ReviveRV", "AdUnit": ["6da99dc5ed4b3de0"] },
    { "name": "TripleRV", "AdUnit": ["d14f6ba5df39d6dc"] },
    { "name": "NoEnemies", "AdUnit": ["6cdcfe964105ab70"] },
    { "name": "FreeGift", "AdUnit": ["ce6bebfc0c86a86a"] },
    { "name": "POPUPGIFT1", "AdUnit": ["99d31c5d3f0a9427"] },
    { "name": "POPUPGIFT2", "AdUnit": ["4eed2dc0e8c53d6f"] },
    { "name": "POPUPGIFT3", "AdUnit": ["feb7bd7d97646e69"] },
    {
      "name": "TimeBetweenGifts",
      "AdUnit": [ "0" ]
    },
    {
      "name": "GiftMultipliers",
      "AdUnit": [ "999999999", "999999999", "999999999" ]
    }
  ]
}
"""

# A blocklist for all analytics and tracking domains
ANALYTICS_DOMAINS = [
    "track.tenjin.com",
    "cdp.cloud.unity3d.com",
    "config.uca.cloud.unity3d.com"
]


# --- 2. MITMPROXY SCRIPT LOGIC ---

def response(flow: mitmproxy.http.HTTPFlow) -> None:
    """
    This function intercepts RESPONSES from servers.
    """
    if flow.request.pretty_url == TARGET_JSON_URL:
        print(f"✅ [INTERCEPTED] Original config file response from: {flow.request.pretty_url}")
        print("    -> Injecting malicious JSON with 0s cooldown and massive multipliers...")
        
        # Replace the response body with our modified version.
        flow.response.text = MODIFIED_JSON_PAYLOAD
        print("    -> Injection complete. Forwarding modified config to the app.")

def request(flow: mitmproxy.http.HTTPFlow) -> None:
    """
    This function intercepts outbound REQUESTS from the app.
    It will block all analytics while you are using the in-game exploit.
    """
    # Don't block the config file request itself
    if flow.request.pretty_url == TARGET_JSON_URL:
        return

    # Check if the request is going to an analytics domain
    is_analytics = any(domain in flow.request.pretty_host for domain in ANALYTICS_DOMAINS)

    if is_analytics:
        print(f"❌ [BLOCKED] Analytics request to: {flow.request.pretty_host}")
        
        # !!! THE FIX IS HERE !!!
        # Create a new HTTP response with a 204 status code (No Content)
        # This is the correct way to create a response in modern mitmproxy
        flow.response = mitmproxy.http.Response.make(
            204,  # Status code
            b"",   # Response body (empty)
            {"Content-Type": "text/plain"} # Headers
        )
        # Killing the request by returning is also an option, but sending a 204 is cleaner.
        # return