# space

> Report filesystem sizes and free space as typed records.
> Replaces `df`.

- Report all filesystems:

`space`

- Report a specific path or filesystem:

`space path/to/mount`

- Filter low-space filesystems:

`space | filter available < 1073741824`

- Select filesystem, size, and available bytes:

`space | select filesystem, size, available`
