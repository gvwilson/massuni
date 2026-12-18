# run

> Run a command with niceness, a timeout, or in a detached session.
> Replaces `nice`, `timeout`, and `nohup`.

- Run a command:

`run echo hello`

- Run a command with scheduling niceness:

`run --nice 10 long-command`

- Stop a command after a timeout:

`run --timeout 5 sleep 10`

- Start a command detached in its own session:

`run --detach server --port 8080`
