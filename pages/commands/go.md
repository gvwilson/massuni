# go

> Resolve a directory path to a canonical absolute path for `cd`.
> Replaces `cd` in shells that use `cd "$(go ...)"`.

- Resolve the current directory:

`go .`

- Resolve a named directory:

`go path/to/directory`

- Resolve the home directory with no arguments:

`go`
