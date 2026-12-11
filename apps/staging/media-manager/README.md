# Staging Library Agent

The agent connects to the in-cluster Agent Gateway using the same release as the staging Main App. It uses a dedicated 3 GiB `longhorn-retain` PVC without scheduled backups. `ReadWriteOncePod` gives the init container and agent exclusive access for the life of the Pod. The volume holds `/config` for Agent State and the media cache, and `/media` for fixture files and Library Claims.

The init container creates three Input Base Paths with JPEGs and PNGs and two empty Output Base Paths. The mixed input also has a four-second H.264 test clip. Staging uses a shared 64 MiB video preview cap for the web app, Gateway, and agent.

| Input Base Paths | Output Base Paths |
| --- | --- |
| `/media/input/camera` | `/media/output/sorted` |
| `/media/input/phone` | `/media/output/export` |
| `/media/input/mixed` | |
