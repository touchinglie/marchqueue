# Development Guide

> This document is for contributors to this project.
> Last updated: [2026-12-15]

## 1. Project Overview

- **Project name**: marchqueue
- **One-line description**: A lib aims to make queues of functions efficiently.
- **Tech stack**: Python / multiprocessing / threading / setuptools

## 2. Requirements

| Tool       | Version   | Notes                                             |
| ---------- | --------- | ------------------------------------------------- |
| [Python]   | [>= 3.9] | [If applicable]                                   |

## 3. Quick Start

```bash
# 1. Clone the repository (better replace the links with your fork)
git clone https://github.com/touchinglie/marchqueue.git
cd marchqueue

# 2. Create venv
python -m venv ../marchqueue-venv
source ../marchqueue-venv/bin/activate # Windows: ..\marchqueue-venv\Scripts\activate

# 3. Install develop dependencies
pip install pytest build

# 4. Install this lib through editable mode
pip install -e .

# 5. Test
pytest -v

# 6. Code what you want
....

# 7. Build the wheel or commit
python -m build # or the git command
```

## 4. Directory Structure

```text
marchqueue/
├── LICENSE
├── README.md
├── DEVELOP.md
├── pyproject.toml
├── test/
└── src/
    └── marchqueue/
        ├── __init__.py 
        ├── _version.py
        ├── _exceptions.py
        ├── _types.py
        ├── _pickle.py
        ├── _worker.py
        └── _queue.py 
```

## 5. Branching & Collaboration

### Branch Strategy

- `main`: stable branch, always releasable
- `dev`: integration branch
- `feat-[feature-name]`: feature development
- `fix-[issue-name]`: bug fixes
- `docs-[summary]`: docs change
- 
### Development Workflow

1. Pull the latest from `[dev/main]` and create a branch: `git checkout -b feat-xxx`
2. Implement the change and test it locally
3. Run `[test]` before committing
4. Open a Pull Request with a change summary and linked issue
5. Merge after at least [1] Code Review approval
6. Delete the temporary branch after merging

## 6. Commit Convention

Follow [Conventional Commits](https://www.conventionalcommits.org/):

```text
<type>(<scope>): <subject>

[optional body]

[optional footer]
```

Common `type` values:

| type       | Meaning                      |
| ---------- | ---------------------------- |
| `feat`     | New feature                  |
| `fix`      | Bug fix                      |
| `docs`     | Documentation changes        |
| `style`    | Formatting (no logic change) |
| `refactor` | Refactoring                  |
| `test`     | Test-related changes         |
| `chore`    | Build / dependencies / misc  |

Example: `feat(auth): support phone-number OTP login`

## 7. Coding Standards

- **Naming/Formatting**: [LLVM Coding Standards](https://llvm.org/docs/CodingStandards.html)
- **Directory organization**: [src layout vs flat layout - Python Packaging User Guide](https://packaging.python.org/en/latest/discussions/src-layout-vs-flat-layout/)
- **Comments**: Public functions must document parameters and return values.

## 8. Testing

- **Unit tests**: Pytest

How to run:

```bash
pytest -v
```

## 9. Debugging

- **Logging**: [logging — Logging facility for Python — Python 3.15.3 documentation](https://docs.python.org/3/library/logging.html)
- **Logging Level Configuration**: DEBUG 

## 10. Release & Deployment

- **Versioning**: [Semantic Versioning 2.0.0 | Semantic Versioning](https://semver.org/)
- **Release steps**:
  1. Update CHANGELOG
  2. Tag the release: `git tag vX.Y.Z`
  3. The release will trigger CI/CD or run the deploy script automatically.

## 11. FAQ

**Q: [Dependency installation fails?]**
A: Check the registry mirror / clear cache, make sure you are using python3-dev.

## 12. References & Contacts

- Maintainer: touchinglie / touchlifexie@foxmail.com
- Feedback: [New issue](https://github.com/touchinglie/marchqueue/issues/new)