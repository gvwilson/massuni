# sleep

> Pause for a number of seconds and produce no output.
> Replaces `sleep`.

- Sleep for one second:

`sleep 1`

- Sleep for several durations in sequence:

`sleep 0.5 1.5`

- Sleep between pipeline stages:

`echo start | sleep 0.1 | echo done`
