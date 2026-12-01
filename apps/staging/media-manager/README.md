# Staging Library Agent

The agent connects to the in-cluster Agent Gateway using the same release as the staging Main App. It uses a dedicated 3 GiB `longhorn-retain` PVC without scheduled backups. `ReadWriteOncePod` gives the init container and agent exclusive access for the life of the Pod. The volume holds `/config` for Agent State and the media cache, and `/media` for fixture files and Library Claims.

The init container creates three Input Base Paths with JPEGs and PNGs and two empty Output Base Paths. The mixed input also has a four-second H.264 test clip. Staging uses a shared 64 MiB video preview cap for the web app, Gateway, and agent.

| Input Base Paths | Output Base Paths |
| --- | --- |
| `/media/input/camera` | `/media/output/sorted` |
| `/media/input/phone` | `/media/output/export` |
| `/media/input/mixed` | |

## First activation

1. As a Catalog Owner, create a Library Agent in the staging Media Catalog and copy its show-once token.
2. From the repository root, open `apps/staging/media-manager/agent-token.enc.yaml` with SOPS. The repository selects the staging age recipient.

   ```sh
   sops edit --encrypted-regex '^(data|stringData)$' \
     apps/staging/media-manager/agent-token.enc.yaml
   ```

   Enter the following Secret in the SOPS editor, substituting the staging token.

   ```yaml
   apiVersion: v1
   kind: Secret
   metadata:
     name: media-manager-agent-token
   type: Opaque
   stringData:
     token: "<staging-agent-token>"
   ```

3. Add `agent-token.enc.yaml` to `resources` in `kustomization.yaml` and set `replicas: 1` in `agent.yaml` in the same Git change. Once Flux reconciles, check that the agent is online in the Media Catalog and register the roots you want to test as Media Libraries.
4. Open `/media/input/mixed/video/test-card.mp4` from the mixed library and verify playback and seeking.

## Reset the fixtures

Ordinary Pod replacements reuse the volume and preserve test edits. To restore the starting files, set `MEDIA_FIXTURE_RESET_GENERATION` in `agent.yaml` higher than any previous reset of this volume and reconcile the Git change. The replacement Pod deletes test-added files and empty subdirectories across all five roots, then restores the sample inputs. It keeps the base roots, Library Claims and their directories, Agent State, and the catalog configuration in PostgreSQL. If a reset is interrupted, the next Pod finishes it before starting the agent, even after a Git rollback.
