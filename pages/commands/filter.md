# filter

> Keep rows of a typed table whose predicate expression is true.
> Replaces column-aware `awk` filtering.

- Keep rows with scores above 100:

`from-json < scores.json | filter "score > 100"`

- Combine conditions with boolean operators:

`read data.json --string | from-json | filter "team == 'red' and score >= 50"`

- Filter rows with a string comparison:

`from-json < rows.json | filter "name == 'Bob'"`
