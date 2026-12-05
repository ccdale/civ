Modified by Copilot on 2026-12-05

# Licensing & Compliance Rules (GPL v2)

This project is licensed under the GNU General Public License v2.0 (see `readme.copying`). Whenever creating, modifying, or refactoring files in this repository, you MUST strictly follow these rules:

1. **Preserve Existing Notices:** Never delete, alter, or strip existing copyright headers, author attributions, or license notices from any file.
2. **Document Modifications (GPL v2 Section 2a):** Whenever you modify an existing file, add or update a prominent notice at the top of the file stating that the file was modified, along with today's date (e.g., `Modified by [Your Name] on YYYY-MM-DD`).
3. **Apply License Headers to New Files:** Whenever you create a new source code file, include a standard GPL v2 license header at the top with the current year and my copyright notice, referencing `readme.copying`.
4. **Dependency Compatibility:** Before suggesting or installing any new third-party libraries or packages, verify that their licenses are compatible with GPL v2 (e.g., MIT, BSD-2/3-Clause, or GPL v2). Do NOT introduce Apache 2.0 or proprietary dependencies, as they are incompatible with GPL v2.
5. **Keep License File Intact:** Never rename, move, or modify `readme.copying`.

## VS Code configuration

Before staging files from `.vscode/`, inspect each one for credentials, tokens, environment values, and machine-specific paths. Add only sensitive or local-only files to `.gitignore`; do not ignore the entire directory. Keep safe, team-shared configuration such as `settings.json` eligible for version control, and never commit secrets.
