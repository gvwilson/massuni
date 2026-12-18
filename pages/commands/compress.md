# compress

> Compress files into gzip, bzip2, xz, or zip format.
> Replaces `gzip`, `bzip2`, `xz`, and `zip`.

- Compress a file using the default gzip format:

`compress path/to/file.txt`

- Compress using bzip2:

`compress path/to/file.txt --format bzip2`

- Compress using xz and delete the source file:

`compress path/to/file.txt --format xz --remove`

- Compress a directory as a zip archive:

`compress path/to/directory --format zip`
