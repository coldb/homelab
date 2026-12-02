# Media Manager Main App

| Environment | Kubernetes context | LAN web UI | LAN Agent Gateway | Images PVC | Uploads PVC | Max upload |
| --- | --- | --- | --- | --- | --- | --- |
| Staging | `homelab-staging` | `https://media-manager-staging.colddev.net` | `wss://media-manager-agent-staging.colddev.net` | 3 GiB | 2 GiB | 512 MiB |
| Production | `homelab-prod` | `https://media-manager.colddev.net` | `wss://media-manager-agent.colddev.net` | 10 GiB | 4 GiB | 2 GiB |

## Runtime limits

- Staging caps each video preview at 64 MiB. See the [staging Library Agent setup](../../staging/media-manager/README.md) for the video fixture and activation steps.
- Production uses the release defaults and needs at least 9 GiB of free space to generate a new retained video preview.
- The app keys login limits on Traefik's IP. LAN clients share limits of 5 failures per username and 25 across usernames in each 15-minute window.

## Activating Uploads

Longhorn provisions the volumes as soon as Flux applies the claims. Before merging the change that adds the claims, verify staging can schedule its single 2 GiB replica and production can schedule all three 4 GiB replicas.

1. Once the registry publishes both images for an upload-capable release (`v0.2.0` or later), pin the verified Main App and Library Agent digests for the same release in the staging overlay. In the same change, add `../../base/media-manager/uploads` to the overlay's `components`. This mounts the Uploads PVC root in the web container and applies the staging file limit.
2. Verify a browser upload at the staging file limit through LAN ingress. Recreate the Main App pod and confirm the same original still downloads. Check that the Library Agent reconnects.
3. In a separate PR, copy the verified Main App tag and digest to the production overlay and add the same component there. After the volume attaches, verify all three Longhorn replicas are healthy and test a browser upload at the production file limit through LAN ingress.

Uploads keep the app's 1 GiB free-space reserve. Traefik's 60-second request-read deadline still applies. Uploading a 2 GiB file within it requires about 286 Mbit/s before protocol overhead.

The production Uploads PVC opts into the `daily-backup` Longhorn job, which retains three S3 backups. After reconciliation, check the backing Longhorn Volume for the `recurring-job.longhorn.io/daily-backup: enabled` label. Once there are uploaded originals, keep the volume attached through the scheduled job and verify the first completed backup. Longhorn skips the job while the volume is detached.

Longhorn and PostgreSQL backups run independently. For recovery, pair a Longhorn block-level restore, which preserves filesystem identities, with a PostgreSQL recovery point compatible with the volume snapshot time.
