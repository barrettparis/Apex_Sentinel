# Game Backend Pentest Manager

This tool automates testing of rewarded gaming platform vulnerabilities based on the research in `Gaming_platform_research.md`.

## Setup

1. Ensure ADB and Frida are installed on your system
2. Connect an Android device with USB debugging enabled
3. Set the target package:
   ```bash
   export TARGET_GAME_PACKAGE="com.example.game"
   ```

## Usage

Run the interactive menu:
```bash
python3 scripts/game_pentest_manager.py
```

## Features

- **UsageStats Spoofing**: Hook UsageStatsManager to report artificial playtime
- **HMAC Sniffing**: Capture secret keys used for S2S signature validation
- **Integrity Token Interception**: Capture Play Integrity tokens for replay testing
- **Intent Redirection**: Test for unprotected exported activities
- **Permission Management**: Grant/revoke GET_USAGE_STATS to test tracking failures

## Integration with Apex Sentinel

The Frida scripts are located in `app/src/main/assets/frida_scripts/` and can be deployed directly from the Android app's terminal interface.
