# Staging Library Agent

The agent connects to the in-cluster Agent Gateway using the same release as the staging Main App. It uses a dedicated 3 GiB `longhorn-retain` PVC without scheduled backups. `ReadWriteOncePod` gives the init container and agent exclusive access for the life of the Pod. The volume holds `/config` for Agent State and the media cache, and `/media` for fixture files and Library Claims.

The init container creates three Input Base Paths with JPEGs and PNGs and two empty Output Base Paths. The mixed input also has a four-second H.264 test clip. Staging uses a shared 64 MiB video preview cap for the web app, Gateway, and agent.

| Input Base Paths | Output Base Paths |
| --- | --- |
| `/media/input/camera` | `/media/output/sorted` |
| `/media/input/phone` | `/media/output/export` |
| `/media/input/mixed` | |

## Release deployment

The Media Manager publishing job dispatches the [release workflow](../../../.github/workflows/media-manager-release.yml)
after verifying both image digests. The workflow pins the Main App and Library
Agent in one staging commit on `main`. Flux reconciles that commit. The same
workflow opens or refreshes one PR with the staging Main App digest for
production. Verify the staging rollout and exercise a Library Agent connection
before merging the production PR.

To enable the handoff, allow GitHub Actions to create pull requests in Homelab.
Merge the Homelab workflow, close superseded Media Manager Renovate PRs, and
configure the Forgejo `HOMELAB_DISPATCH_TOKEN` secret with a Homelab-scoped
credential that has Actions write permission. Then merge the publishing
workflow change in Media Manager.

Rerun the Homelab workflow if the release pins land in staging but updating the
production PR fails. A rerun reuses matching staging pins and skips versions
older than the current staging pins.
