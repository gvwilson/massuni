# signal

> Send a signal to processes by pid or executable name.
> Replaces `kill`, `killall`, and `pkill`.

- Send the default TERM signal to a pid:

`signal 1234`

- Choose a named signal with `--signal`:

`signal 1234 --signal KILL`

- Choose a numeric signal:

`signal 1234 --signal 9`

- Signal processes by executable name:

`signal python --signal HUP`
