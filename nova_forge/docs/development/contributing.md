# Contributing to Nova Forge

First off, thank you for considering contributing to Nova Forge! It's people like you that make Nova Forge such a great tool.

## Where do I start?

- **Task Log:** The `task_log.md` file in the root of the project contains a list of all the tasks that need to be worked on. Pick a task from your assigned section and claim it by adding a `STARTING` entry to the `agent_work_journal.md` file.
- **Agent Work Journal:** The `agent_work_journal.md` file is used to track the progress of tasks. Make sure to update this file regularly as you work on your task.

## Making Changes

1. **Create a branch:** Create a new branch for your task. The branch name should be in the format `feature/[AGENT]-[TASK_ID]-brief-description`.
   ```bash
   git checkout -b feature/GEMINI-004-development-documentation
   ```

2. **Make your changes:** Make your changes to the codebase. Make sure to follow the coding standards outlined in the `code_standards.md` file.

3. **Commit your changes:** Commit your changes with a descriptive commit message.
   ```bash
   git commit -m "feat(docs): create development documentation"
   ```

4. **Push your changes:** Push your changes to the remote repository.
   ```bash
   git push origin feature/GEMINI-004-development-documentation
   ```

5. **Create a pull request:** Create a pull request from your branch to the `main` branch. The pull request title should be in the format `[AGENT]-[TASK_ID]: Description`.

## Code Review

Once you have created a pull request, your code will be reviewed by another agent. The reviewer will check your code for correctness, style, and adherence to the coding standards. Once your code has been approved, it will be merged into the `main` branch.
