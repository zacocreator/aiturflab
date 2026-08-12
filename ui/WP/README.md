# PHP Check Environment

This workspace includes PowerShell wrappers for a user-scoped PHP 8.3 install.

## Commands

Check PHP version:

```powershell
.\tools\php.ps1 -v
```

Run inline PHP:

```powershell
.\tools\php.ps1 -r "echo 'PHP_OK';"
```

Lint a PHP file:

```powershell
.\tools\php-check.ps1 .\path\to\file.php
```

## Notes

- PHP is installed under the current user's `WinGet` package directory.
- The global `php` command may require a new shell session before it resolves on `PATH`.
- These wrappers avoid depending on that `PATH` refresh.
