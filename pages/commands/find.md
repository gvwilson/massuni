# find

> Walk a directory tree and emit path, type, size, and modification records.
> Replaces `find` and `locate`.

- Find everything under the current directory:

`find`

- Find files matching a glob on the basename:

`find path/to/directory --name "*.py"`

- Find entries of a specific type:

`find path/to/directory --type directory`

- Find files under a path:

`find path/to/directory --type file`

- Find symbolic links under a path:

`find path/to/directory --type symlink`
