# usage

> Report recursive size and file counts for paths as typed records.
> Replaces `du`.

- Measure a path:

`usage path/to/directory`

- Measure several paths:

`usage path/to/dir1 path/to/dir2`

- Select size and file count:

`usage path/to/directory | select path, size, files`
