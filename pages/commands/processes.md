# processes

> List running processes as typed records with pid, user, CPU, memory, and command.
> Replaces `ps`.

- List running processes:

`processes`

- Filter processes for a user:

`processes | filter user == 'alice'`

- Sort by CPU usage and take the ten busiest rows:

`processes | sort cpu --numeric | tail 10`
