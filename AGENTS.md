# AGENT CODING STANDARDS AND COMMANDS

This document outlines the essential commands and comprehensive coding standards for contributing to the \`rag-quality-tester\` repository. Adherence to these standards is mandatory for all agent-based contributions to ensure code quality and consistency.

## I. DEVELOPMENT COMMANDS

### A. Environment Setup

This project uses Python 3.12+ and \`uv\` for dependency management, as indicated by \`pyproject.toml\`.

| Action | Command | Notes |
| :--- | :--- | :--- |
| **Install Dependencies** | \`uv sync\` | Creates a virtual environment (if needed) and installs dependencies from \`pyproject.toml\`. |
| **Activate Virtual Env** | \`source .venv/bin/activate\` | Enter the project's virtual environment created by \`uv\`. |
| **Run Main Script** | \`python main.py\` | Execute the primary application entry point. |

### B. Testing (using pytest)

The project utilizes \`pytest\` for running tests, often requiring \`uv run\` for execution, as indicated in \`README.md\`.

| Action | Command | Notes |
| :--- | :--- | :--- |
| **Run All Tests (Option 1)** | \`uv run python -m pytest\` | Standard execution method. |
| **Run All Tests (Option 2)** | \`PYTHONPATH=. uv run pytest\` | Alternative for ensuring module discovery. |
| **Run Specific File** | \`uv run pytest tests/test_my_module.py\` | Execute all tests within a single file. |
| **Run Single Test/Method** | \`uv run pytest <path>::<Class>::<method>\` | **CRITICAL:** Use this pattern for focused development. Example: \`uv run pytest tests/test_dummy_ep.py::TestEndpointLocal::test_simple_text_match\` |
| **Filter by Keyword** | \`uv run pytest -k "name_of_test"\` | Runs tests whose names contain the keyword. |
| **Run with Verbosity** | \`uv run pytest -v\` | Shows more detailed information about test execution. |
| **Disable Cache** | \`uv run pytest --cache-clear\` | Clear the pytest cache before running. |

### C. Linting & Formatting

No dedicated tools like Black or Ruff are currently configured. **You MUST enforce these standards manually.**

| Action | Standard Enforcement | Command | Notes |
| :--- | :--- | :--- | :--- |
| **Formatting** | PEP-8 standard. | N/A (Manual enforcement) | Use 4 spaces for indentation. Limit lines to 88 characters. |
| **Linting** | Standard Python practices. | N/A (Manual enforcement) | Check for unused imports, unreachable code, and variable shadowing. |
| **Type Checking** | Enforce mypy-level strictness. | N/A (Manual enforcement) | Ensure all new and modified functions have comprehensive type hints. |

## II. CODING STANDARDS (PYTHON)

### A. General Principles

1.  **Readability:** Code must be clear, simple, and self-documenting.
2.  **Explicit over Implicit:** Explicitly handle configurations, dependencies, and imports.
3.  **DRY (Don't Repeat Yourself):** Avoid code duplication; abstract common logic into functions or classes.
4.  **Error Handling:** Never swallow exceptions. Handle specific errors rather than broad \`except Exception:\` blocks.

### B. Naming Conventions (PEP 8 Strict Adherence)

| Entity | Convention | Example |
| :--- | :--- | :--- |
| **Modules/Files** | \`snake_case\` (lowercase) | \`data_processor.py\` |
| **Classes** | \`PascalCase\` | \`YamlQuestionRepository\` |
| **Functions/Methods** | \`snake_case\` | \`_load_from_config_file\`, \`get_endpoint\` |
| **Variables** | \`snake_case\` | \`config_file_path\`, \`test_question\` |
| **Constants** | \`UPPER_SNAKE_CASE\` | \`DEFAULT_TIMEOUT = 30\` |
| **Private/Internal** | Single leading underscore | \`_create_endpoint\` (for internal methods) |

### C. Imports

1.  **Absolute Imports:** All local imports must be absolute (e.g., \`from src.kpi import ...\`). Relative imports are forbidden.
2.  **Import Ordering (Standard Groupings):** Imports must be grouped in the following order, with a blank line between each group:
    *   Standard library imports (e.g., \`os\`, \`sys\`, \`abc\`).
    *   Third-party imports (e.g., \`yaml\`, \`pytest\`).
    *   Local application/project imports (e.g., \`from src.endpoint import ...\`).
3.  **\`abc\` usage:** When defining an Abstract Base Class, import \`ABC\` (e.g., \`from abc import ABC\`).

### D. Typing and Type Hints

1.  **Mandatory Typing:** All function arguments and return values for public interfaces must be fully type-hinted. For internal methods (\`_method\`), typing is strongly encouraged.
2.  **Complex Types:** Use standard Python type hinting (e.g., \`list[str]\`) preferring the modern Python 3.9+ syntax for generics.
3.  **Strictness:** Treat missing type hints as a bug. Ensure type compatibility across module boundaries.
4.  **ABC:** Use type hinting for return types that are Abstract Base Classes (e.g., \`-> Endpoint\` where \`Endpoint\` is an ABC).

### E. Error Handling and Exceptions

1.  **Raise Specific Exceptions:** Do not raise generic \`Exception\`. Use built-in exceptions like \`ValueError\`, \`TypeError\`, or define custom exceptions where domain-specific errors occur.
    *   Example: \`raise ValueError(f"Unknown endpoint type: {endpoint_type}")\` (Existing convention).
2.  **Abstract Methods:** Use \`raise NotImplementedError()\` for any method in an Abstract Base Class that must be overridden by a concrete implementation.
3.  **Context Managers:** Use \`with open(...)\` for file operations to ensure proper resource cleanup.

### F. Object-Oriented Patterns

1.  **Abstract Base Classes (ABCs):** Use ABCs (\`from abc import ABC\`) to define clear interfaces, as seen in \`src/endpoint/endpoint.py\`. New interfaces must follow this pattern.
2.  **\`__init__\` Methods:** Be explicit about dependency injection in \`__init__\` methods. Avoid complex logic; use a separate method (e.g., \`_load_...\`) for complex setup.