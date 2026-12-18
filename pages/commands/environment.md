# environment

> List environment variables as a typed table of name and value records.
> Replaces `env`, `printenv`, and `set`.

- List all environment variables:

`environment`

- Filter environment records:

`environment | filter name == 'HOME'`

- Select names and values for display:

`environment | select name, value | to-table`
