#!/usr/bin/env python3
"""Derives image and release versions from release tags and pull-request labels.

Releases are the Git tags vX.Y.Z (stable) and vX.Y.Z-rc.N (release candidates).
Every pull request carries one label release:major|minor|patch|none; the highest
label merged since the last stable release decides the next version.

  version.py image                    describe the image for the checked-out commit
  version.py prepare CHANNEL [X.Y.Z]  write the next rc or stable version into the files
  version.py notes VERSION            print the CHANGELOG section of a version

Results are written to $GITHUB_OUTPUT when it is set, otherwise printed.
"""

import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[2]

PROPS = ROOT / "Directory.Build.props"
CHANGELOG = ROOT / "CHANGELOG.md"
HELM_CHART = ROOT / "deploy/helm/steervo/Chart.yaml"
HELM_VALUES = ROOT / "deploy/helm/steervo/values.yaml"

UNRELEASED_HEADING = "## Unveröffentlicht"

TAG_PATTERN = re.compile(r"^v(\d+)\.(\d+)\.(\d+)(?:-rc\.(\d+))?$")
PLAIN_VERSION = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
PROPS_VERSION = re.compile(r"<Version>([^<]+)</Version>")

NONE, PATCH, MINOR, MAJOR = 0, 1, 2, 3
BUMP_LABELS = {
    "release:none": NONE,
    "release:patch": PATCH,
    "release:minor": MINOR,
    "release:major": MAJOR,
}


# --- Git and GitHub ---


def git(*arguments, quiet=False):
    """Run git in the repository and return its trimmed standard output."""
    errors = subprocess.DEVNULL if quiet else None
    return subprocess.check_output(["git", "-C", str(ROOT), *arguments], text=True, stderr=errors).strip()


def github_get(path):
    """Read one JSON resource from the GitHub REST API with the workflow token."""
    api = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    token = os.environ.get("GH_TOKEN") or os.environ["GITHUB_TOKEN"]
    request = urllib.request.Request(
        f"{api}{path}",
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def release_tags():
    """Return every release tag as {tag: (major, minor, patch, rc or None)}."""
    tags = {}

    for tag in git("tag", "--list", "v*").splitlines():
        match = TAG_PATTERN.match(tag)

        if match:
            major, minor, patch, rc = match.groups()
            tags[tag] = (int(major), int(minor), int(patch), int(rc) if rc else None)

    return tags


def last_stable_release():
    """Return the nearest stable tag reachable from HEAD, or None before the first release."""
    try:
        return git("describe", "--tags", "--abbrev=0", "--match", "v*", "--exclude", "v*-*", "HEAD", quiet=True)
    except subprocess.CalledProcessError:
        return None


def commits_since(tag):
    """List the commits on HEAD after the tag (all commits when there is no tag yet)."""
    revision_range = f"{tag}..HEAD" if tag else "HEAD"
    return git("rev-list", revision_range).splitlines()


def bump_of_commit(sha):
    """Read the release label of the pull request that produced the commit.

    A commit without a merged pull request (a direct push) or without a label counts as a patch,
    as does a commit GitHub does not know (422), such as a local one.
    """
    repository = os.environ["GITHUB_REPOSITORY"]

    try:
        pulls = github_get(f"/repos/{repository}/commits/{sha}/pulls")
    except urllib.error.HTTPError as error:
        if error.code != 422:
            raise
        return PATCH

    merged = [pull for pull in pulls if pull.get("merged_at")]
    own = [pull for pull in merged if pull.get("merge_commit_sha") == sha] or merged

    if not own:
        return PATCH

    labels = [label["name"] for label in own[0]["labels"]]
    bumps = [BUMP_LABELS[label] for label in labels if label in BUMP_LABELS]

    return max(bumps) if bumps else PATCH


# --- Version arithmetic ---


def parse_stable(tag):
    """Return (major, minor, patch) of a stable tag, or (0, 0, 0) before the first release."""
    if not tag:
        return (0, 0, 0)

    major, minor, patch, _ = release_tags()[tag]
    return (major, minor, patch)


def parse_plain(version):
    """Return (major, minor, patch) of a version such as 1.2.3."""
    match = PLAIN_VERSION.match(version or "")

    if not match:
        raise SystemExit(f"Directory.Build.props declares no plain X.Y.Z version: {version}")

    return tuple(int(part) for part in match.groups())


def bumped(version, bump):
    """Apply a SemVer bump; a release always needs at least a patch increment."""
    major, minor, patch = version

    if bump == MAJOR:
        return (major + 1, 0, 0)

    if bump == MINOR:
        return (major, minor + 1, 0)

    return (major, minor, patch + 1)


def format_version(version):
    return ".".join(str(part) for part in version)


def next_stable_version():
    """Compute the next stable version and the number of commits since the last release.

    Before the first release, the version in Directory.Build.props is the next one.
    """
    base_tag = last_stable_release()
    commits = commits_since(base_tag)

    if base_tag:
        bump = max((bump_of_commit(sha) for sha in commits), default=PATCH)
        version = bumped(parse_stable(base_tag), bump)
    else:
        version = parse_plain(read_props_version())

    # A hotfix on a release branch may already have taken this number; skip ahead.
    existing = {tag[:3] for tag in release_tags().values() if tag[3] is None}

    while version in existing:
        version = bumped(version, PATCH)

    return version, base_tag, commits


def is_highest_stable(version):
    """Tell whether no existing stable release is newer than this version."""
    stable = [tag[:3] for tag in release_tags().values() if tag[3] is None]
    return all(version >= other for other in stable)


# --- Repository files ---


def read_props_version(revision=None):
    """Read <Version> from Directory.Build.props, at HEAD or at an earlier revision."""
    if revision:
        try:
            text = git("show", f"{revision}:Directory.Build.props")
        except subprocess.CalledProcessError:
            return None
    else:
        text = PROPS.read_text()

    match = PROPS_VERSION.search(text)
    return match.group(1) if match else None


def replace_once(path, pattern, replacement):
    """Replace the single line matching the pattern; stop if the file no longer matches."""
    text = path.read_text()
    updated, count = re.subn(pattern, replacement, text, count=1, flags=re.M)

    if count != 1:
        raise SystemExit(f"{path.relative_to(ROOT)} does not contain the expected line.")

    path.write_text(updated)


def write_release_files(version, channel):
    """Record the version in the project, the Helm chart and, for stable releases, the changelog."""
    replace_once(PROPS, r"<Version>[^<]+</Version>", f"<Version>{version}</Version>")

    if HELM_CHART.exists():
        replace_once(HELM_CHART, r"^version: .*$", f"version: {version}")
        replace_once(HELM_CHART, r"^appVersion: .*$", f'appVersion: "{version}"')
        replace_once(HELM_VALUES, r"^  tag: .*$", f'  tag: "{version}"')

    if channel == "stable":
        date = datetime.date.today().isoformat()
        replace_once(CHANGELOG, f"^{UNRELEASED_HEADING}$", f"{UNRELEASED_HEADING}\n\n## {version} — {date}")


def changelog_section(version):
    """Return the entries below '## VERSION — date' up to the next heading, or ''."""
    if not CHANGELOG.exists():
        return ""

    section = []
    inside = False

    for line in CHANGELOG.read_text().splitlines():
        if line.startswith("## "):
            if inside:
                break
            inside = line.startswith(f"## {version} ")
            continue

        if inside:
            section.append(line)

    return "\n".join(section).strip()


# --- Output ---


def write_outputs(values):
    """Hand the values to later workflow steps, or print them for local use."""
    output_file = os.environ.get("GITHUB_OUTPUT")
    lines = []

    for key, value in values.items():
        if "\n" in value:
            lines.append(f"{key}<<END_OF_VALUE\n{value}\nEND_OF_VALUE")
        else:
            lines.append(f"{key}={value}")

    if output_file:
        with open(output_file, "a") as output:
            output.write("\n".join(lines) + "\n")
    else:
        print("\n".join(lines))


# --- Commands ---


def release_in_head():
    """Return the version a merged release pull request declared, or None.

    A release is a commit that changes <Version> to a value that has no tag yet.
    """
    version = read_props_version()
    previous_version = read_props_version("HEAD^")

    if previous_version is None or version == previous_version:
        return None

    if f"v{version}" in release_tags():
        return None

    if not TAG_PATTERN.match(f"v{version}"):
        raise SystemExit(f"Directory.Build.props declares an invalid release version: {version}")

    return version


def image_tags_for_release(version):
    """Tags of a release image: the version, moving channel tags and 'latest' if newest."""
    major, minor, patch, rc = TAG_PATTERN.match(f"v{version}").groups()

    if rc:
        return "rc", [version, "rc"], False

    tags = [version, f"{major}.{minor}"]

    if int(major) > 0:
        tags.append(major)

    latest = is_highest_stable((int(major), int(minor), int(patch)))

    if latest:
        tags.append("latest")

    return "stable", tags, latest


def describe_image():
    """Decide the version and tags of the image for the checked-out commit."""
    branch = os.environ.get("GITHUB_REF_NAME", git("rev-parse", "--abbrev-ref", "HEAD"))
    release_version = release_in_head()

    if release_version:
        channel, tags, latest = image_tags_for_release(release_version)
        version = release_version
    else:
        stable, base_tag, commits = next_stable_version()

        if not commits:
            write_outputs({"skip": "true"})
            print(f"No commits since {base_tag}; nothing to build.", file=sys.stderr)
            return

        version = f"{format_version(stable)}-preview.{len(commits)}"
        channel = "preview"
        tags = [version] + (["preview"] if branch == "main" else [])
        latest = False

    write_outputs(
        {
            "skip": "false",
            "version": version,
            "channel": channel,
            "tags": "\n".join(tags),
            "latest": str(latest).lower(),
            "created": git("show", "-s", "--format=%cI", "HEAD"),
        }
    )
    print(f"{channel} image {version}: {', '.join(tags)}", file=sys.stderr)


def prepare_release(channel, requested_version):
    """Write the next release version into the repository files for a release pull request."""
    if channel not in ("rc", "stable"):
        raise SystemExit("The channel must be rc or stable.")

    if requested_version:
        if not PLAIN_VERSION.match(requested_version):
            raise SystemExit("The requested version must look like 1.2.3.")

        stable = parse_plain(requested_version)

        if stable <= parse_stable(last_stable_release()):
            raise SystemExit("The requested version must be newer than the last release.")
    else:
        stable, _, _ = next_stable_version()

    version = format_version(stable)

    if channel == "rc":
        candidates = [tag[3] for tag in release_tags().values() if tag[:3] == stable and tag[3]]
        version = f"{version}-rc.{max(candidates, default=0) + 1}"

    if f"v{version}" in release_tags():
        raise SystemExit(f"Version {version} is already released.")

    if channel == "stable" and CHANGELOG.exists() and not unreleased_entries():
        print(f"::warning::{CHANGELOG.name} has no entries under '{UNRELEASED_HEADING}'.")

    write_release_files(version, channel)
    write_outputs({"version": version})


def unreleased_entries():
    """Return the non-empty lines below the unreleased heading."""
    entries = []
    inside = False

    for line in CHANGELOG.read_text().splitlines():
        if line.startswith("## "):
            if inside:
                break
            inside = line == UNRELEASED_HEADING
            continue

        if inside and line.strip():
            entries.append(line)

    return entries


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else ""

    if command == "image":
        describe_image()
    elif command == "prepare" and len(sys.argv) in (3, 4):
        requested = sys.argv[3] if len(sys.argv) == 4 else ""
        prepare_release(sys.argv[2], requested.strip())
    elif command == "notes" and len(sys.argv) == 3:
        print(changelog_section(sys.argv[2]))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
