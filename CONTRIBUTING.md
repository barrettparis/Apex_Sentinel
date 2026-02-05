# Contributing to Apex Sentinel

Thank you for your interest in contributing to Apex Sentinel! We welcome contributions from the security research and developer community.

## Development Process

1.  **Fork the repository** and create your branch from `main`.
2.  **Install dependencies** including development tools:
    ```bash
    pip install -r requirements.txt
    pip install pytest black isort mypy
    ```
3.  **Make your changes**. Ensure you follow the coding style.
4.  **Run tests** (if available) to ensure no regressions.
5.  **Submit a Pull Request**.

## Coding Standards

*   **Python Version**: 3.10+
*   **Style**: We use [Black](https://github.com/psf/black) for formatting.
*   **Type Hinting**: All functions and methods must use Python type hints.
*   **Models**: Use Pydantic v2 models for data structures (`apex_sentinel/models`).
*   **Async**: The core architecture is asynchronous. Ensure new tools and agents use `async/await`.

## Adding a New Tool

1.  Create a new file in `apex_sentinel/tools/<category>/`.
2.  Inherit from `BaseTool` (`apex_sentinel/tools/base.py`).
3.  Implement `execute` and `validate_input`.
4.  Register the tool in `apex_sentinel/tools/registry.py` (optional, if used dynamically).

## Adding a New Agent

1.  Create a new file in `apex_sentinel/agents/`.
2.  Define the Agent State using Pydantic.
3.  Implement the LangGraph workflow (Nodes and Edges).
4.  Expose the agent function in `apex_sentinel/agents/__init__.py`.
5.  Update `apex_sentinel/core/orchestrator.py` to include the new agent in the Supervisor's routing logic.

## Safety Guidelines

*   **No Malicious Payloads**: Do not commit actual malware or dangerous exploits to the repository. Use dummy payloads or standard testing strings (e.g., EICAR) where possible.
*   **Sandbox First**: Ensure any aggressive logic checks the `sandbox_mode` setting before execution.

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
