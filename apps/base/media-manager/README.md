# Media Manager Main App

| Environment | Kubernetes context | LAN web UI | LAN Agent Gateway | Retained storage |
| --- | --- | --- | --- | --- |
| Staging | `homelab-staging` | `https://media-manager-staging.colddev.net` | `wss://media-manager-agent-staging.colddev.net` | 3 GiB |
| Production | `homelab-prod` | `https://media-manager.colddev.net` | `wss://media-manager-agent.colddev.net` | 10 GiB |

## Runtime limits

- A new retained video preview requires at least 9 GiB of free space with the release defaults. Staging cannot generate new retained video previews. Production can generate them while enough space remains available.
- The app keys login limits on Traefik's IP. LAN clients share limits of 5 failures per username and 25 across usernames in each 15-minute window.
