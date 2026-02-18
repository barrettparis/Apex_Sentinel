# Update the `execute` method to use the actual tool implementation
async def execute(self, command: str, **kwargs) -> Dict[str, Any]:
    """
    Execute a command using the registered tool.
    
    Args:
        command: Command to execute
        **kwargs: Additional arguments for the tool
        
    Returns:
        Dict with stdout, stderr, exit_code
    """
    try:
        # Use the actual tool from the registry
        tool = registry.get("shell")
        if not tool:
            return {"error": "Shell tool not available"}
        
        result = await tool.execute(command, **kwargs)
        return {"stdout": result["stdout"], "stderr": result["stderr"], "exit_code": result["exit_code"]}
    except Exception as e:
        logger.error(f"Command execution failed: {e}")
        return {"error": str(e)}
