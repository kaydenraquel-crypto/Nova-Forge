# Nova Forge Repository Restructuring Plan

## Current Issues Identified

### 1. Root Directory Clutter
- Multiple loose markdown files creating visual noise
- Mixed file types and purposes at root level
- Hard to distinguish between project files and documentation

### 2. Inconsistent Naming Conventions
- Some directories use underscores (`nova_forge`, `task_log`)
- Others use hyphens (`k8s`, `argocd`)
- Mixed casing in file names

### 3. Scattered Test Organization
- Tests in `/tests` at root level
- Additional tests in `backend/forge_orchestrator/tests`
- Integration tests separate from unit tests

### 4. Missing Standard Files
- No CONTRIBUTING.md
- No CHANGELOG.md
- No proper LICENSE file
- No CODE_OF_CONDUCT.md

### 5. Documentation Scattered
- Important docs mixed with operational files
- No clear documentation hierarchy
- API docs buried in `/docs/api`

## Proposed Structure

```
nova_forge/
├── .github/              # GitHub workflows and templates
├── .vscode/              # VS Code settings (if needed)
├── backend/              # Backend services
│   └── forge-orchestrator/  # Renamed with hyphens
├── frontend/             # Renamed from 'ui' for clarity
├── infrastructure/       # Kubernetes, Helm, ArgoCD
│   ├── k8s/
│   ├── helm/
│   └── argocd/
├── docs/                 # All documentation
│   ├── api/              # API documentation
│   ├── architecture/     # Architecture documents
│   ├── development/      # Development guides
│   └── operations/       # Operational guides
├── tests/                # All tests
│   ├── unit/
│   ├── integration/
│   ├── e2e/
│   └── fixtures/
├── scripts/              # Build and utility scripts
├── monitoring/           # Monitoring configurations
├── security/             # Security policies and tools
├── .project/             # Project management files
│   ├── handoffs/
│   ├── planning/
│   └── tracking/
├── CONTRIBUTING.md
├── CHANGELOG.md
├── LICENSE
├── README.md
└── WARP.md
```

## Restructuring Steps

### Phase 1: Documentation Consolidation
1. Create `/docs/architecture/` and move foundation docs
2. Create `/docs/operations/` and move operational docs
3. Create `/docs/project/` and move project management files
4. Create standard files (CONTRIBUTING.md, etc.)

### Phase 2: Infrastructure Organization
1. Create `/infrastructure/` directory
2. Move `k8s/`, `helm/`, `argocd/` under infrastructure
3. Standardize naming conventions

### Phase 3: Test Organization
1. Consolidate all tests under `/tests/`
2. Organize by test type (unit, integration, e2e)
3. Move test data and fixtures

### Phase 4: Frontend Rename
1. Rename `ui/` to `frontend/` for clarity
2. Update all references and import paths

### Phase 5: Cleanup
1. Remove temporary files and artifacts
2. Update .gitignore
3. Update documentation references

## Impact Analysis

### Minimal Risk Changes
- Moving documentation files
- Creating new directories
- Adding standard files

### Medium Risk Changes
- Renaming directories (requires import updates)
- Consolidating test structure
- Infrastructure reorganization

### High Risk Changes
- Moving core backend files
- Changing import paths in code

## Implementation Strategy

1. **Start with low-risk changes** (documentation moves)
2. **Update references incrementally**
3. **Test after each major change**
4. **Preserve git history** where possible
5. **Update CI/CD workflows** to match new structure

## Benefits

1. **Improved Navigation**: Clear hierarchy and consistent naming
2. **Better Developer Experience**: Easier to find relevant files
3. **Standard Compliance**: Follows open-source project conventions  
4. **Reduced Clutter**: Clean root directory with essential files only
5. **Better Organization**: Logical grouping of related files
6. **Enhanced Maintainability**: Easier to onboard new developers