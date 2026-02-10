import logging
import asyncio
import json
import os
from pathlib import Path
from typing import Dict, Any

logger = logging.getLogger(__name__)

class HumanApprovalNode:
    def __init__(self, approval_dir: str = "./approvals"):
        self.approval_dir = Path(approval_dir)
        self.approval_dir.mkdir(parents=True, exist_ok=True)

    async def request_approval(self, action: str, details: Dict[str, Any], timeout: int = 300) -> bool:
        """
        Request human approval via File IPC.
        Writes a request file and waits for a response file.
        """
        request_id = os.urandom(4).hex()
        request_file = self.approval_dir / f"req_{request_id}.json"
        response_file = self.approval_dir / f"resp_{request_id}.json"
        
        # 1. Write Request
        request_data = {
            "id": request_id,
            "action": action,
            "details": details,
            "status": "pending",
            "timestamp": asyncio.get_running_loop().time()
        }
        
        try:
            with open(request_file, "w") as f:
                json.dump(request_data, f, indent=2)
            
            logger.warning(f"APPROVAL REQUIRED: {action} (ID: {request_id})")
            logger.info(f"Waiting for approval file: {response_file}")
            
            # 2. Wait for Response (Polling)
            start_time = asyncio.get_running_loop().time()
            while (asyncio.get_running_loop().time() - start_time) < timeout:
                if response_file.exists():
                    try:
                        with open(response_file, "r") as f:
                            response = json.load(f)
                        
                        approved = response.get("approved", False)
                        user = response.get("user", "unknown")
                        
                        # Cleanup
                        request_file.unlink(missing_ok=True)
                        response_file.unlink(missing_ok=True)
                        
                        if approved:
                            logger.info(f"Action '{action}' APPROVED by {user}")
                            return True
                        else:
                            logger.warning(f"Action '{action}' DENIED by {user}")
                            return False
                            
                    except json.JSONDecodeError:
                        logger.error("Invalid JSON in approval response file")
                
                await asyncio.sleep(1)
            
            # 3. Timeout
            logger.error(f"Approval request {request_id} TIMED OUT")
            request_file.unlink(missing_ok=True)
            return False
            
        except Exception as e:
            logger.error(f"Error in approval process: {e}")
            return False
