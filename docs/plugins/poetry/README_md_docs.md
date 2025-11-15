# README.md

## File Metadata
- **Path**: `plugins/poetry/README.md`
- **Size**: 4,802 bytes (4.69 KB)
- **Lines**: 43
- **Words**: 477
- **Extension**: `.md`

## Overview
This file is part of the repository and contains configuration or documentation.

## Content Analysis
- **Functions**: 0
- **Classes**: 0
- **Imports/Dependencies**: 0

## Source Code

```md
# Poetry Plugin

This plugin automatically installs [Poetry](https://python-poetry.org/)'s completions for you, and keeps them up to date as your Poetry version changes.

To use it, add `poetry` to the plugins array in your zshrc file:

```zsh
plugins=(... poetry)
```

## Aliases

| Alias | Command                                            | Description    
|:----- |--------------------------------------------------- |:--------------------------------------------------------------------------------------- |
| pad   | `poetry add`                                       | Add packages to `pyproject.toml` and install them                                       |
| pbld  | `poetry build`                                     | Build the source and wheels archives                                                    |
| pch   | `poetry check`                                     | Validate the content of the `pyproject.toml` and its consistency with the `poetry.lock` |
| pcmd  | `poetry list`                                      | Display all the available Poetry commands                                               |
| pconf | `poetry config --list`                             | Allow you to edit poetry config settings and repositories                               |
| pexp  | `poetry export --without-hashes > requirements.txt | Export the lock file to `requirements.txt`                                              |
| pin   | `poetry init`                                      | Create a `pyproject.toml` interactively                                                 |
| pinst | `poetry install`                                   | Read the `pyproject.toml`, resolve the dependencies, and install them                   |
| plck  | `poetry lock`                                      | Lock the dependencies in `pyproject.toml` without installing                            |
| pnew  | `poetry new`                                       | Create a directory structure suitable for most Python projects                          |
| ppath | `poetry env info --path`                           | Get the path of the currently activated virtualenv`                                     |
| pplug | `poetry self show plugins`                         | List all the installed Poetry plugins                                                   |
| ppub  | `poetry publish`                                   | Publish the builded (`poetry build` command) package to the remote repository           |
| prm   | `poetry remove`                                    | Remove packages from `pyproject.toml` and uninstall them                                |
| prun  | `poetry run`                                       | Executes the given command inside the project’s virtualenv                              |
| psad  | `poetry self add`                                  | Add the Poetry plugin and install dependencies to make it work                          |
| psh   | `poetry shell`                                     | Spawns a shell within the virtual environment. If one doesn’t exist, it will be created |
| pshw  | `poetry show`                                      | List all the available dependencies                                                     |
| pslt  | `poetry show --latest`                             | List lastest version of the dependencies                                                |
| psup  | `poetry self update`                               | Update Poetry to the latest version (default) or to the specified version               |
| psync | `poetry install --sync`                            | Synchronize your environment with the `poetry.lock`                                     |
| ptree | `poetry show --tree`                               | List the dependencies as tree                                                           |
| pup   | `poetry update`                                    | Get the latest versions of the dependencies and to update the `poetry.lock`             |
| pvinf | `poetry env info`                                  | Get basic information about the currently activated virtualenv                          |
| pvoff | `poetry config virtualenvs.create false`           | Disable automatic virtualenv creation                                                   |
| pvrm  | `poetry env remove`                                | Delete existing virtualenvs                                                             |
| pvrma | `poetry env remove --all`                          | Delete all existing virtualenvs                                                         |
| pvu   | `poetry env use`                                   | Switch between existing virtualenvs                                                     |

```



## Detailed Walkthrough

### Functions
No functions detected.

### Classes
No classes detected.

### Dependencies
No imports detected.


## Usage Examples
This file can be used by including or sourcing it in the appropriate context for this repository.

## Performance Notes
- File size: 4.69 KB
- Complexity: Low

## Security Notes
- Review for hardcoded credentials or sensitive data
- Ensure proper input validation if this file handles user input

## Related Files
See folder index for related files in the same directory.

## Testing
Refer to repository test suite for testing this component.

---
*Generated by Repo Book Generator*
