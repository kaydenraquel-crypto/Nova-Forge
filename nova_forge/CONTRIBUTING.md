# Contributing to Nova Forge

Thank you for your interest in contributing to Nova Forge! This document provides guidelines for contributing to our AI orchestration platform.

## Table of Contents

- [Code of Conduct](#code-of-conduct)
- [Getting Started](#getting-started)
- [Development Workflow](#development-workflow)
- [Coding Standards](#coding-standards)
- [Testing Guidelines](#testing-guidelines)
- [Documentation](#documentation)
- [Submitting Changes](#submitting-changes)
- [Community](#community)

## Code of Conduct

This project adheres to the Contributor Covenant [code of conduct](CODE_OF_CONDUCT.md). By participating, you are expected to uphold this code.

## Getting Started

1. **Fork the repository** on GitHub
2. **Clone your fork** locally:
   ```bash
   git clone https://github.com/your-username/nova-forge.git
   cd nova-forge
   ```
3. **Set up the development environment**:
   ```bash
   # Backend setup
   cd backend/forge_orchestrator
   python -m venv .venv
   .venv\Scripts\activate  # Windows
   pip install -r requirements.txt
   pip install -e .[dev]
   
   # Frontend setup  
   cd ../../ui
   npm install
   ```
4. **Create a feature branch**:
   ```bash
   git checkout -b feature/your-feature-name
   ```

## Development Workflow

### Branch Naming Convention

- Feature branches: `feature/[AGENT]-[TASK_ID]-brief-description`
- Bug fixes: `bugfix/issue-description`
- Documentation: `docs/topic-description`
- Hotfixes: `hotfix/critical-issue`

### Agent Assignment System

Nova Forge uses an agent-based development model:

- **Claude CLI**: Complex architecture, API design, integration planning
- **Codex CLI**: Rapid implementation, algorithms, performance optimization  
- **Gemini CLI**: Testing, security analysis, documentation, QA
- **Special Agents**: Infrastructure, UI development, git operations

When contributing:
1. Check the [task log](docs/project/tracking/task_log.md) for available tasks
2. Update the [work journal](docs/project/tracking/agent_work_journal.md) when starting work
3. Follow the format: `## [TIMESTAMP] | [AGENT_NAME] | [TASK_ID] | [STATUS]`

## Coding Standards

### Python (Backend)

- Follow [PEP 8](https://www.python.org/dev/peps/pep-0008/) style guide
- Use `ruff` for linting and formatting:
  ```bash
  ruff check .
  ruff format .
  ```
- Include type hints for all functions:
  ```bash
  mypy .
  ```
- Minimum 80% test coverage required

### TypeScript/JavaScript (Frontend)

- Follow [Airbnb JavaScript Style Guide](https://github.com/airbnb/javascript)
- Use ESLint and Prettier:
  ```bash
  npm run lint
  npm run format
  ```
- Prefer TypeScript for all new code

### General Guidelines

- Write self-documenting code with clear variable names
- Add docstrings for all public functions and classes
- Keep functions small and focused (max 50 lines)
- Use dependency injection for testability
- Follow SOLID principles

## Testing Guidelines

### Backend Testing

```bash
# Run all tests
pytest tests/

# Run with coverage
pytest tests/ --cov=forge_orchestrator --cov-report=html

# Run specific test types
pytest tests/unit/
pytest tests/integration/
```

### Test Structure

- **Unit tests**: Test individual functions/methods in isolation
- **Integration tests**: Test component interactions
- **End-to-end tests**: Test complete user workflows

### Writing Tests

- Use descriptive test names: `test_should_create_task_when_valid_data_provided`
- Follow AAA pattern (Arrange, Act, Assert)
- Mock external dependencies
- Use fixtures for common test data

## Documentation

### API Documentation

- Use docstrings for all public APIs
- Include parameter types and return values
- Provide usage examples
- Update OpenAPI specs when changing endpoints

### Architecture Documentation

- Document design decisions in `docs/architecture/`
- Include diagrams for complex systems
- Explain trade-offs and alternatives considered

### User Documentation

- Keep README.md up to date
- Provide clear setup instructions
- Include troubleshooting guides
- Document configuration options

## Submitting Changes

### Before Submitting

1. **Run the full test suite**:
   ```bash
   # Backend
   pytest tests/
   mypy .
   ruff check .
   
   # Frontend  
   npm test
   npm run lint
   npm run type-check
   ```

2. **Update documentation** for any API changes

3. **Add changelog entry** in CHANGELOG.md

### Pull Request Process

1. **Create a descriptive PR title**: `[AGENT]-[TASK_ID]: Brief description`

2. **Fill out the PR template** with:
   - Description of changes
   - Testing performed
   - Documentation updates
   - Breaking changes (if any)

3. **Request review** from appropriate team members

4. **Address feedback** promptly and professionally

5. **Squash commits** before merging (if requested)

### PR Review Criteria

- [ ] Code follows style guidelines
- [ ] Tests pass and coverage is maintained
- [ ] Documentation is updated
- [ ] No security vulnerabilities introduced
- [ ] Performance impact considered
- [ ] Backward compatibility maintained

## Release Process

1. **Version Bumping**: Follow [Semantic Versioning](https://semver.org/)
   - MAJOR: Breaking changes
   - MINOR: New features (backward compatible)
   - PATCH: Bug fixes (backward compatible)

2. **Release Notes**: Update CHANGELOG.md with:
   - New features
   - Bug fixes
   - Breaking changes
   - Upgrade instructions

## Community

### Communication Channels

- **Issues**: Bug reports and feature requests
- **Discussions**: General questions and ideas
- **Wiki**: Extended documentation and guides

### Getting Help

- Check existing [documentation](docs/)
- Search [issues](../../issues) for similar problems
- Ask questions in [discussions](../../discussions)
- Review the [troubleshooting guide](docs/development/troubleshooting.md)

### Recognition

Contributors will be recognized in:
- README.md contributors section
- Release notes
- Annual contributor appreciation posts

## Security

For security vulnerabilities:
1. **DO NOT** create public issues
2. Email security concerns to [security contact]
3. Allow time for assessment and patching
4. Follow responsible disclosure practices

---

**Thank you for contributing to Nova Forge!** Your efforts help make AI orchestration more accessible and powerful for everyone.