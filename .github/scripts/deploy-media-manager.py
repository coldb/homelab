import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


MAIN_IMAGE = "forgejo.colddev.net/coldb/media-manager"
AGENT_IMAGE = f"{MAIN_IMAGE}-agent"
STAGING = Path("apps/staging/media-manager/kustomization.yaml")
PRODUCTION = Path("apps/production/media-manager/kustomization.yaml")
PROMOTION_BRANCH = "automation/media-manager-production"
PROMOTION_REF = f"refs/heads/{PROMOTION_BRANCH}"
PULLS_API = "repos/coldb/homelab/pulls"
VERSION = r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
DIGEST = r"sha256:[a-f0-9]{64}"


def command(*args, env=None, data=None):
    return subprocess.run(
        args, check=True, stdout=subprocess.PIPE, input=data, env=env
    ).stdout


def git(*args):
    return command("git", *args).decode().strip()


def version_key(version):
    match = re.fullmatch(VERSION, version)
    if not match:
        raise ValueError(f"Expected a stable version tag, got {version!r}")
    return tuple(map(int, match.groups()))


def read_pins(path, images):
    entries = json.loads(command("yq", "-o=json", ".images", str(path)))
    pins = {}
    for image in images:
        matches = [entry for entry in entries if entry["name"] == image]
        if (
            len(matches) != 1
            or matches[0].keys() != {"name", "newTag"}
            or not re.fullmatch(f"{VERSION}@{DIGEST}", matches[0]["newTag"])
        ):
            raise ValueError(f"Expected one digest-pinned {image} entry in {path}")
        pins[image] = matches[0]["newTag"]
    return pins


def update_pins(path, pins):
    for image, pin in pins.items():
        command(
            "yq", "-i",
            "(.images[] | select(.name == strenv(IMAGE_NAME))).newTag = strenv(IMAGE_PIN)",
            str(path),
            env={**os.environ, "IMAGE_NAME": image, "IMAGE_PIN": pin},
        )
    if read_pins(path, pins) != pins:
        raise ValueError(f"Updated image pins do not match in {path}")
    command("kubectl", "kustomize", str(path.parent))


def verify_image(image, version, digest, revision):
    inspect = ("docker", "buildx", "imagetools", "inspect")
    manifest = command(*inspect, "--raw", f"{image}:{version}")
    if f"sha256:{hashlib.sha256(manifest).hexdigest()}" != digest:
        raise ValueError(f"Registry digest does not match {image}:{version}")
    config = json.loads(command(*inspect, "--format", "{{json .Image}}", f"{image}@{digest}"))
    if (
        config["os"] != "linux"
        or config["architecture"] != "amd64"
        or config["config"]["Labels"]["org.opencontainers.image.revision"] != revision
    ):
        raise ValueError(f"Image platform or source commit does not match {image}:{version}")


def ready_to_update(path, current, desired, release_key):
    versions = {image: version_key(pin.split("@")[0]) for image, pin in current.items()}
    if max(versions.values()) > release_key:
        print(f"Skipping {path.parent}: it already pins a newer release")
        return False
    for image, pin in current.items():
        if versions[image] == release_key and pin != desired[image]:
            raise ValueError(f"A different digest is already pinned for {image}:{pin.split('@')[0]}")
    return True


def ensure_promotion_pr():
    pulls = json.loads(command(
        "gh", "api", "--method", "GET", PULLS_API,
        "-f", f"head=coldb:{PROMOTION_BRANCH}", "-f", "base=main", "-f", "state=open",
    ))
    if len(pulls) > 1:
        raise ValueError("Multiple open Media Manager production promotion PRs")
    if pulls:
        pull = pulls[0]
    else:
        pull = json.loads(command(
            "gh", "api", "--method", "POST", PULLS_API, "--input", "-",
            data=json.dumps({
                "title": "Promote Media Manager to production",
                "body": (
                    "This branch follows the newest Media Manager release sent to staging. "
                    "The PR commit records the version, staging commit, and Media Manager source "
                    "commit. The diff shows the Main App digest.\n\n"
                    "Confirm that Flux rolled out this version in staging and exercise a Library "
                    "Agent connection before merging."
                ),
                "head": PROMOTION_BRANCH,
                "base": "main",
            }).encode(),
        ))
    print(f"Production promotion PR: {pull['html_url']}")


def deploy(release):
    version = release["version"]
    release_key = version_key(version)
    revision = release["revision"]
    digests = {MAIN_IMAGE: release["mainDigest"], AGENT_IMAGE: release["agentDigest"]}
    if not re.fullmatch(r"[a-f0-9]{40}", revision) or any(
        not re.fullmatch(DIGEST, digest) for digest in digests.values()
    ):
        raise ValueError("Expected a full source commit and two SHA-256 image digests")
    staging_pins = {image: f"{version}@{digest}" for image, digest in digests.items()}
    current_staging = read_pins(STAGING, staging_pins)
    if not ready_to_update(STAGING, current_staging, staging_pins, release_key):
        return
    for image, digest in digests.items():
        verify_image(image, version, digest, revision)

    git("config", "user.name", "github-actions[bot]")
    git("config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
    if current_staging != staging_pins:
        update_pins(STAGING, staging_pins)
        git("commit", "-m", f"Deploy Media Manager {version} to staging", "--", str(STAGING))
        git("push", "origin", "HEAD:refs/heads/main")
    staging_commit = git("log", "-1", "--format=%H", "--", str(STAGING))
    if not staging_commit:
        raise ValueError("Could not identify the staging commit")
    print(f"Media Manager {version} pinned in staging at {staging_commit}")

    git("fetch", "origin", "main")
    git("switch", "--detach", "FETCH_HEAD")
    if read_pins(STAGING, staging_pins) != staging_pins:
        raise ValueError("Staging pins changed during the release workflow")
    production_pins = {MAIN_IMAGE: staging_pins[MAIN_IMAGE]}
    current_production = read_pins(PRODUCTION, production_pins)
    if (
        not ready_to_update(PRODUCTION, current_production, production_pins, release_key)
        or current_production == production_pins
    ):
        return
    update_pins(PRODUCTION, production_pins)

    previous_branch = git("ls-remote", "--refs", "origin", PROMOTION_REF).split()
    previous_tip = previous_branch[0] if previous_branch else ""
    base = git("rev-parse", "HEAD")
    git(
        "commit", "-m", f"Promote Media Manager {version} to production",
        "-m", f"Staging commit: {staging_commit}\nMedia Manager source commit: {revision}",
        "--", str(PRODUCTION),
    )
    if previous_tip:
        git("fetch", "origin", PROMOTION_REF)
    if (
        not previous_tip
        or git("rev-parse", f"{previous_tip}^") != base
        or git("rev-parse", f"{previous_tip}^{{tree}}") != git("rev-parse", "HEAD^{tree}")
    ):
        git("push", f"--force-with-lease={PROMOTION_REF}:{previous_tip}", "origin", f"HEAD:{PROMOTION_REF}")
    ensure_promotion_pr()


if __name__ == "__main__":
    try:
        deploy(json.loads(os.environ["RELEASE"]))
    except (KeyError, TypeError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"Media Manager release deployment failed: {error}")
