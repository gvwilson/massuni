# mounts

> List mounted filesystems as device, mountpoint, type, and options records.
> Replaces `mount` listings.

- List mounted filesystems:

`mounts`

- Filter mounts by filesystem type:

`mounts | filter fstype == 'ext4'`

- Select mountpoints and devices:

`mounts | select device, mountpoint`
