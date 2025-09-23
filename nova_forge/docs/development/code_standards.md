# Code Standards

## Python

- **Style Guide:** We follow the [PEP 8](https://www.python.org/dev/peps/pep-0008/) style guide.
- **Linter:** We use `ruff` for linting and formatting. You can run the linter with the following command:
  ```bash
  ruff check .
  ```
- **Type Hinting:** All new code should include type hints. We use `mypy` to check type hints.
  ```bash
  mypy .
  ```

## TypeScript/JavaScript

- **Style Guide:** We follow the [Airbnb JavaScript Style Guide](https://github.com/airbnb/javascript).
- **Linter:** We use `ESLint` for linting and `Prettier` for formatting. You can run the linter with the following command:
  ```bash
  npm run lint
  ```

## General

- **Commit Messages:** Commit messages should follow the [Conventional Commits](https://www.conventionalcommits.org/) specification.
- **Branching:** Branch names should be in the format `feature/[AGENT]-[TASK_ID]-brief-description`.
- **Pull Requests:** Pull request titles should be in the format `[AGENT]-[TASK_ID]: Description`.
