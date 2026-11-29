# Media Manager Main App deployment

The operator confirmed this agreement for implementation and review.

## Confirmed scope

- Use Homelab `main` as the base and use the existing CloudNativePG database in each environment.
- Run the web server and Agent Gateway in one single-replica pod in staging and production. Library Agent deployment is separate work.
- Use the `v0.1.0` Main App image published by Media Manager at `forgejo.colddev.net/coldb/media-manager` for the migration, web server, and Gateway. Pin the verified release digest before activating either environment.

## LAN access

| Environment | Web UI | Agent Gateway |
| --- | --- | --- |
| Staging | `https://media-manager-staging.colddev.net` | `wss://media-manager-agent-staging.colddev.net` |
| Production | `https://media-manager.colddev.net` | `wss://media-manager-agent.colddev.net` |

- Route both hosts through the existing private Traefik ingress to ClusterIP Services and use the `letsencrypt-prod` DNS-01 issuer for TLS. Point the LAN DNS overrides to the respective ingress addresses. LAN reachability relies on the existing private router boundary. Omit Cloudflare tunnel resources. The existing K3s load balancer masks LAN client addresses, so the app's per-IP login bucket is shared behind Traefik.
- The setup page at `/setup` is available to LAN clients until the first account is created. The operator will complete that setup later.

## Migrations and storage

- Use a `Recreate` Deployment. On upgrade, the existing pod stops before the replacement runs the release image's `migrate` command as an init container. Both runtime containers wait for migration success. Kubernetes retries failures, and the migrator serializes calls with a PostgreSQL advisory lock. The app is unavailable during a failed or pending migration.
- Reuse the existing `media-manager-db-app` CloudNativePG credentials and connect to `media-manager-db-rw.media-manager.svc` with TLS using the database cluster's CA.
- Share one expandable, retained Longhorn volume between the web server and Agent Gateway. Provision 3 GiB in staging and 10 GiB in production. Keep the app's default preview settings and 1 GiB free-space reserve. The pinned release needs at least 9 GiB available to admit the first new retained video preview. Staging cannot generate them, and production can admit them while the filesystem has enough space. Retained files have no automatic eviction.

## Registry access and rollout

- Reuse each environment's SOPS-managed `shared-secrets/docker-registry-auth` Secret. Reflector copies its data into the `kubernetes.io/dockerconfigjson` Secret `media-manager-registry` in the Media Manager namespace. Flux creates the mirror when absent, and Reflector manages its data. The separate name and type allow the kubelet to use the existing credentials while the shared source remains `Opaque`.
- Add both environments to Flux in a suspended state. If the registry is unavailable during implementation, use the `v0.1.0` tag in the suspended manifests and document how to pin the verified digest before activation.
- Activate staging once its shared registry Secret permits reflection to `media-manager` and has pull credentials for `forgejo.colddev.net`, the release digest is pinned, and its LAN DNS overrides are ready. Activate production with that same digest after staging passes its rollout checks and the corresponding production prerequisites are ready.

## Acceptance and recovery

- Before publication, render both environments and their Flux entry points. Verify suspended reconciliation, image and credential wiring, migration ordering, shared volume capacity and mounts, and the private HTTPS and WSS routes. Run Kubernetes validation where possible and record any checks that depend on live reflection or activation.
- On staging activation, verify the registry mirror has received the source version, the exact image digest was pulled, `migrate` completed successfully before either process started, both processes became ready, the intended hostnames serve trusted TLS from the LAN, the web app presents first-admin setup, and the Gateway answers WebSocket connection attempts. Verify the two endpoints are unreachable from outside the LAN. Use the same checks in production after staging passes.
- On migration failure, inspect the init container result and correct the cause before attempting activation or upgrade again. The app stays unavailable until the migration succeeds. Reverting an image does not roll back the database schema.

## Starting state

- Base commit `1b0c18b8cbe62be39982edaf7d247956c96aefff` on Homelab `main`.
- Working branch `feat/media-manager-app` started clean from that commit.
