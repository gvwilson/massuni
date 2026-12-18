# expand

> Decompress gzip, bzip2, xz, or zip files and emit expanded paths.
> Replaces `gunzip`, `bunzip2`, `unxz`, and `unzip`.

- Expand a gzip-compressed file:

`expand path/to/file.txt.gz`

- Expand a bzip2 file using an explicit format:

`expand path/to/file.txt.bz2 --format bzip2`

- Write the result to a chosen output path:

`expand path/to/file.gz --output path/to/output.txt`

- Expand an xz file and remove the source:

`expand path/to/file.txt.xz --format xz --remove`
