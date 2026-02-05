import logging
import asyncio
from typing import Dict, Any

logger = logging.getLogger(__name__)

class HumanApprovalNode:
    async def request_approval(self, action: str, details: Dict[str, Any]) -> bool:
        """Request human approval before proceeding"""
        print("\n" + "!"*80)
        print(f"CRITICAL ACTION APPROVAL REQUIRED: {action}")
        print("!"*80)
        print("Details:")
        for key, value in details.items():
            print(f"  - {key}: {value}")
        print("!"*80)
        
        # In a real async web app, this would send a notification and wait for API response
        # For CLI, we use input() but need to run it in a thread to not block asyncio loop
        loop = asyncio.get_running_loop()
        response = await loop.run_in_executor(None, input, "Approve execution? (yes/no): ")
        
        approved = response.lower().strip() == "yes"
        if approved:
            logger.info(f"Action '{action}' APPROVED by user")
        else:
            logger.warning(f"Action '{action}' DENIED by user")
            
        return approved
