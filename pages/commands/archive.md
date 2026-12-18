# archive

> Create, extract, or list tar and zip archives as typed records.
> Replaces `tar`, `cpio`, and `zip`.

- Create a tar archive from files:

`archive path/to/file1 path/to/file2 --create --file path/to/archive.tar`

- Create a gzip-compressed tar archive:

`archive path/to/directory --create --file path/to/archive.tar.gz --compress`

- List archive members as records:

`archive path/to/archive.tar --list`

- Extract an archive into a destination directory:

`archive path/to/archive.tar --extract --directory path/to/destination`
