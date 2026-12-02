# Media Manager Main App

| Environment | Kubernetes context | LAN web UI | LAN Agent Gateway | Images PVC | Uploads PVC | Max upload |
| --- | --- | --- | --- | --- | --- | --- |
| Staging | `homelab-staging` | `https://media-manager-staging.colddev.net` | `wss://media-manager-agent-staging.colddev.net` | 3 GiB | 2 GiB | 512 MiB |
| Production | `homelab-prod` | `https://media-manager.colddev.net` | `wss://media-manager-agent.colddev.net` | 10 GiB | 4 GiB | 2 GiB |

## Runtime limits

- Staging caps each video preview at 64 MiB. See the [staging Library Agent setup](../../staging/media-manager/README.md) for the video fixture and activation steps.
- Production uses the release defaults and needs at least 9 GiB of free space to generate a new retained video preview.
- The app keys login limits on Traefik's IP. LAN clients share limits of 5 failures per username and 25 across usernames in each 15-minute window.
