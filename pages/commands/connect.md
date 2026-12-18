# connect

> Open an SSH session to a host by replacing the process with `ssh`.
> Replaces `ssh`.

- Connect to a host:

`connect example.com`

- Connect as a specific user:

`connect example.com --user alice`

- Connect on a non-default port with a private key:

`connect example.com --port 2222 --identity path/to/key`

- Run a remote command after the host:

`connect example.com -- ls -l`
