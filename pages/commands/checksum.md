# checksum

> Hash files and emit path, algorithm, and digest records.
> Replaces `md5sum`, `sha256sum`, and `cksum`.

- Compute the default SHA-256 digest of a file:

`checksum path/to/file`

- Compute an MD5 digest:

`checksum path/to/file --algorithm md5`

- Hash several files in one table:

`checksum path/to/file1 path/to/file2 --algorithm sha256`
