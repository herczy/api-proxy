# Agens Coding Style Guideline

## Formatting
- All Python code must be **PEP 8 compliant**.
- Use 4 spaces per indentation level.
- Prefer line lengths under 88 characters to maintain readability.

## Type Hints
- Use modern type hint syntax (Python 3.10+). Use `|` for union types (e.g., `str | None`) instead of `Optional` or `Union`.
- Explicitly mark positional-only (`/`) and keyword-only (`*`) parameters to define clear API boundaries.
- Use the `@override` decorator when overriding methods from base classes or protocols.
- Use `typing` module exports (`Iterable`, `Iterator`, `Generator`, `Container`, etc.) for type hinting collections and protocols.

## Documentation
- All public classes, functions, and methods must include docstrings.
- Class constructors (i.e., `__init__`) should not have docstrings; instead, document parameters in the class docstring.
- Class docstrings should describe what the class does, not how construction works.
- Use reStructuredText (Sphinx) style docstrings.
- Explicitly document parameters using `:param name: description`.
- Explicitly document return values using `:return: description` or `:rtype: type`.
- Docstrings should clearly describe the purpose, parameters, and return values.

## Testing
- Unit and integration tests reside in the `tests/` directory.
- Use dedicated mock classes (e.g., `MockInteract`) to isolate dependencies and simulate user interactions or external services.
- Ensure tests verify both expected outcomes and edge cases.
- Run the test suite using `pytest` (or the project's configured test runner).
- Tests are all functions NOT organized into classes.
- Tests are named test_ plus module name plus descriptive name.
- Test function DO NOT have document strings.

## Commit Messages

All commit messages must follow this format:

```
<prefix>: <short description>

<longer description if needed>
```

### Prefixes

- **feat**: A new feature or functionality.
- **refactor**: A code change that neither fixes a bug nor adds a feature, but improves the code structure or readability.
- **fix**: A bug fix.
- **docs**: Documentation changes only.
- **test**: Adding or updating tests.
- **chore**: Maintenance tasks such as updating dependencies, configuration, or build scripts.

### Guidelines

- Use imperative mood in the short description (e.g., "add feature" not "added feature").
- Keep the short description under 72 characters.
- Use the longer description to explain *why* the change was made if not obvious.
- Reference issue numbers when applicable.
