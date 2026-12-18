# resolve

> Resolve a path to its canonical form and immediate symlink target.
> Replaces `realpath` and `readlink`.

- Resolve a file path:

`resolve path/to/file.txt`

- Resolve a symbolic link:

`resolve path/to/link`

- Select the canonical path and target:

`resolve path/to/link | select canonical, target`
