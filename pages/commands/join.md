# join

> Join a typed table from stdin with another table file on a key field.
> Replaces relational `join` and `comm`-style lookups.

- Join a left table with a right JSON file on `id`:

`from-json < left.json | join path/to/right.json --on id`

- Join on multiple fields:

`from-json < left.json | join path/to/right.csv --on team,role`

- Join and select the merged fields:

`from-json < left.json | join path/to/right.json --on id | select id, name, score`
