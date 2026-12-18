# test

> Evaluate a file, string, or numeric condition and set the exit status.
> Replaces the shell `test` and `[` commands.

- Test whether a file exists with `-e`:

`test -e path/to/file`

- Test for a regular file with `-f`, a directory with `-d`, or a symlink with `-L` or `-h`:

`test -f path/to/file`
`test -d path/to/directory`
`test -L path/to/link`
`test -h path/to/link`

- Test readable, writable, executable, or non-empty paths with `-r`, `-w`, `-x`, and `-s`:

`test -r path/to/file`
`test -w path/to/file`
`test -x path/to/script`
`test -s path/to/file`

- Test whether a string is empty with `-z` or non-empty with `-n`:

`test -z ""`
`test -n "hello"`

- Compare strings with `=`, `==`, `!=`, `<`, and `>`:

`test a = a`
`test a == a`
`test a != b`
`test a "<" b`
`test b ">" a`

- Compare numbers with `-eq`, `-ne`, `-lt`, `-le`, `-gt`, and `-ge`:

`test 2 -eq 2`
`test 2 -ne 3`
`test 2 -lt 3`
`test 2 -le 2`
`test 3 -gt 2`
`test 3 -ge 3`

- Negate a test with `!` and group expressions with parentheses:

`test ! -f missing.txt`
`test "(" -f path/to/file ")"`

- Combine tests with `-a`/`--and` and `-o`/`--or`:

`test -f path/to/file -a -d path/to/directory`
`test -f path/to/file --and -d path/to/directory`
`test -f missing.txt -o -f path/to/file`
`test -f missing.txt --or -f path/to/file`
