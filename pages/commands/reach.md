# reach

> Test whether a host responds to ping and emit one reachability record.
> Replaces `ping` for reachability checks.

- Test a host with one probe:

`reach example.com`

- Send multiple probes with `--count`:

`reach example.com --count 3`

- Select the reachability and latency fields:

`reach example.com | select host, reachable, latency`
