# permit

> Change mode, owner, or group of paths and emit resulting permissions.
> Replaces `chmod`, `chown`, and `chgrp`.

- Set permission bits in octal:

`permit path/to/script --mode 755`

- Change the owner:

`permit path/to/file --owner alice`

- Change the group:

`permit path/to/file --group staff`

- Change mode, owner, and group together:

`permit path/to/file --mode 640 --owner alice --group staff`
