# send

> Copy files to or from a remote host using `scp`.
> Replaces `scp`, `sftp`, and `rsync` file transfers.

- Copy a local file to a remote host:

`send path/to/file.txt user@host:path/to/destination`

- Copy with a specific user:

`send path/to/file.txt host:path/to/destination --user alice`

- Use a non-default port and identity file:

`send path/to/file.txt host:path/to/destination --port 2200 --identity path/to/key`
