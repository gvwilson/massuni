# search

> Find lines matching a regular expression in files or stdin.
> Replaces `grep`, `egrep`, `fgrep`, and `zgrep`.

- Search one file for a pattern:

`search "needle" path/to/file.txt`

- Treat the pattern as literal text with `--literal`:

`search "n.*e" path/to/file.txt --literal`

- Search multiple files by giving paths:

`search "needle" path/to/file1.txt path/to/file2.txt`
