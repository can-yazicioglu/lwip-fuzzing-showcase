#!/usr/bin/env python3
"""Check that every link in the given Markdown files resolves.

Links are read from inline links and images, [text](target), from reference
definitions, [label]: target, from the HTML attributes href, src and srcset,
and from bare http(s) URLs in the text. Fenced code blocks and code spans are
skipped, because what they hold is code, not links. Four kinds of target are
checked.

- A path inside the repository must name a file that git tracks, or a folder
  that holds one, relative to the Markdown file that links to it. A
  #fragment that points into a Markdown file must match one of its headings,
  turned into an anchor the way GitHub does it, or an HTML id in it.
- A github.com link to a repository, to /tree/REF/PATH or /blob/REF/PATH
  in one, or to /commit/SHA, is checked through git, which proves the same
  thing as the web page: the repository exists, and REF and PATH, or the
  commit, exist in it. REF may be a branch, a tag or a full commit hash. Some
  build machines sit behind a proxy that lets git through but not GitHub's
  pages.
- A link to a workflow of this repository on GitHub Actions, or to its
  status badge, must name a workflow file under .github/workflows that git
  tracks. GitHub shows those pages to signed-in readers only while the
  repository is private, so they are checked in the repository itself.
- Any other http(s) link must answer 2xx or 3xx to curl.

A host that gives no answer at all (curl reports no HTTP status) may simply
be unreachable from this machine, so such a link is listed as unreachable,
not as broken. With --ci-workflow, those links are then looked up in the
newest successful run of that GitHub Actions workflow on main whose commit
is in the history of HEAD: the workflow runs this tool on GitHub's runners,
which reach every host, so a link counts as checked when the Markdown files
of that commit contain it too.

    tools/check_links.py [--ci-workflow FILE] [--unreachable-out FILE] FILE.md...

Exit status: 0 when every link resolves, 1 when a link is broken, 2 when the
only problem is links that nobody could check.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "build" / "linkcache"

FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
CODE_SPAN = re.compile(r"(`+)(?:(?!\1).)+?\1")
# [text](target) or ![alt](target), with an optional title after the target.
INLINE = re.compile(r"!?\[(?:[^\[\]]|\[[^\[\]]*\])*\]\(\s*<?([^\s()<>]+(?:\([^\s()]*\))?)>?(?:\s+\"[^\"]*\")?\s*\)")
REFDEF = re.compile(r"^ {0,3}\[[^\]]+\]:\s*<?(\S+?)>?(?:\s+.*)?$")
HTML_ATTR = re.compile(r"""\b(href|src|srcset)\s*=\s*["']([^"']+)["']""")
BARE_URL = re.compile(r"https?://[^\s<>()\[\]`\"']+")
HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
HTML_ID = re.compile(r"""<a\s[^>]*\b(?:id|name)\s*=\s*["']([^"']+)["']""")
GITHUB_REPO = re.compile(r"^https://github\.com/([^/#?]+)/([^/#?]+?)(?:\.git)?/?(?:#.*)?$")
GITHUB_PATH = re.compile(r"^https://github\.com/([^/#?]+)/([^/#?]+)/(?:tree|blob)/([^/#?]+)/?([^#?]*)")
GITHUB_COMMIT = re.compile(r"^https://github\.com/([^/#?]+)/([^/#?]+)/commit/([0-9a-f]{40})/?(?:#.*)?$")
FULL_HASH = re.compile(r"^[0-9a-f]{40}$")
# A workflow's page on GitHub Actions or its status badge, with an optional query.
WORKFLOW = re.compile(r"^https://github\.com/([^/#?]+)/([^/#?]+)/actions/workflows/([^/#?]+)"
                      r"(?:/badge\.svg)?/?(?:\?[^#]*)?$")
# A generic client name, so that no request says who runs the check.
USER_AGENT = "Mozilla/5.0 (compatible; link-check)"


def prose_blocks(text: str) -> list[tuple[int, str]]:
    """The paragraphs outside fenced code, each joined into one line with its
    first line number, and with code spans removed. Joining lets a link whose
    text wraps onto the next line be read as one link."""
    blocks: list[tuple[int, str]] = []
    current: list[str] = []
    start = 0
    fence = None
    for n, line in enumerate(text.splitlines(), start=1):
        m = FENCE.match(line)
        if fence is not None:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
            continue
        if m:
            fence = m.group(1)
            if current:
                blocks.append((start, " ".join(current)))
                current = []
            continue
        if not line.strip():
            if current:
                blocks.append((start, " ".join(current)))
                current = []
            continue
        if not current:
            start = n
        current.append(line.strip())
    if current:
        blocks.append((start, " ".join(current)))
    return [(n, CODE_SPAN.sub(" ", b)) for n, b in blocks]


def links_in(text: str) -> list[tuple[int, str]]:
    """Every link target in a Markdown text, with the line it starts on."""
    found: list[tuple[int, str]] = []
    for n, block in prose_blocks(text):
        rest = block
        for m in INLINE.finditer(block):
            found.append((n, m.group(1)))
        rest = INLINE.sub(" ", rest)
        if m := REFDEF.match(rest):
            found.append((n, m.group(1)))
            rest = ""
        for m in HTML_ATTR.finditer(rest):
            if m.group(1) == "srcset":
                # A list of "URL descriptor" entries separated by commas.
                found.extend((n, part.split()[0]) for part in m.group(2).split(",") if part.split())
            else:
                found.append((n, m.group(2)))
        rest = HTML_ATTR.sub(" ", rest)
        for m in BARE_URL.finditer(rest):
            found.append((n, m.group(0).rstrip(".,:;!?")))
    return found


def slug(heading: str) -> str:
    """The anchor GitHub gives a heading: the rendered text in lower case,
    punctuation removed except hyphens and underscores, spaces made hyphens."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", heading)
    text = re.sub(r"<[^>]+>", "", text).replace("`", "").replace("*", "")
    text = re.sub(r"[^\w\- ]", "", text.strip().lower())
    return text.replace(" ", "-")


def anchors(text: str) -> set[str]:
    """Every anchor a Markdown file offers: its headings, numbered as GitHub
    numbers repeated ones, and the ids of HTML anchors."""
    seen: Counter[str] = Counter()
    out: set[str] = set()
    fence = None
    for line in text.splitlines():
        m = FENCE.match(line)
        if fence is not None:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
            continue
        if m:
            fence = m.group(1)
            continue
        if h := HEADING.match(line):
            base = slug(h.group(2))
            out.add(base if seen[base] == 0 else f"{base}-{seen[base]}")
            seen[base] += 1
        out.update(HTML_ID.findall(line))
    return out


def tracked_paths() -> set[str]:
    """Files git tracks, plus new files it does not ignore, so that a link
    to a file about to be committed counts."""
    out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--cached", "--others",
                          "--exclude-standard"], capture_output=True, text=True, check=True).stdout
    return set(out.splitlines())


def check_internal(source: Path, target: str, files: set[str], dirs: set[str]) -> str | None:
    """None when a repository link resolves, otherwise why it does not."""
    path, _, fragment = target.partition("#")
    path = unquote(path.split("?")[0])
    if path:
        rel = PurePosixPath(source.parent.relative_to(ROOT).as_posix()) / path
        parts: list[str] = []
        for part in rel.parts:
            if part == "..":
                if not parts:
                    return "points outside the repository"
                parts.pop()
            elif part != ".":
                parts.append(part)
        name = "/".join(parts)
        if name not in files and name.rstrip("/") not in dirs:
            return "no such file in the repository"
        target_file = ROOT / name
    else:
        target_file = source
    if (fragment and target_file.suffix == ".md" and target_file.is_file()
            and fragment not in anchors(target_file.read_text(encoding="utf-8"))):
        return f"no heading or anchor #{fragment} in {target_file.relative_to(ROOT)}"
    return None


def git_ok(*args: str) -> bool:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=False).returncode == 0


def fetch_commit(owner: str, repo: str, commit: str) -> Path | None:
    """A cache repository holding one commit and its trees, fetched by its
    full hash without blobs, or None when GitHub has no such commit."""
    clone = CACHE / f"{owner}_{repo}_{commit}"
    if not (clone / ".git").is_dir():
        CACHE.mkdir(parents=True, exist_ok=True)
        fetched = git_ok("init", "--quiet", str(clone)) and git_ok(
            "-C", str(clone), "fetch", "--quiet", "--depth", "1", "--filter=blob:none",
            f"https://github.com/{owner}/{repo}", commit)
        if not fetched:
            shutil.rmtree(clone, ignore_errors=True)
            return None
    return clone


def this_repository() -> tuple[str, str] | None:
    """Owner and name of this repository on GitHub, from GitHub Actions or
    from the URL of the remote origin."""
    name = os.environ.get("GITHUB_REPOSITORY", "")
    if not name:
        url = subprocess.run(["git", "-C", str(ROOT), "remote", "get-url", "origin"],
                             capture_output=True, text=True, check=False).stdout.strip()
        name = "/".join(url.removesuffix(".git").rstrip("/").replace(":", "/").split("/")[-2:])
    owner, _, repo = name.partition("/")
    return (owner, repo) if owner and repo else None


def check_workflow(name: str, files: set[str]) -> tuple[bool, str]:
    """Checks a link to a workflow of this repository, or to its badge."""
    if f".github/workflows/{unquote(name)}" in files:
        return True, "a workflow of this repository"
    return False, "no such workflow in this repository"


def check_github(url: str) -> tuple[bool, str]:
    """Checks a github.com repository, tree, blob or commit link through git."""
    if m := GITHUB_COMMIT.match(url):
        found = fetch_commit(*m.groups()) is not None
        return found, "git" if found else "git cannot fetch this commit"
    if m := GITHUB_PATH.match(url):
        owner, repo, ref, path = m.groups()
        if FULL_HASH.match(ref):
            clone = fetch_commit(owner, repo, ref)
            if clone is None:
                return False, "git cannot fetch this commit"
            tree = ref
        else:
            clone = CACHE / f"{owner}_{repo}_{ref}"
            remote = f"https://github.com/{owner}/{repo}"
            if not (clone / ".git").is_dir():
                CACHE.mkdir(parents=True, exist_ok=True)
                # A blobless clone without a checkout is small and lists trees.
                if not git_ok("clone", "--quiet", "--depth", "1", "--filter=blob:none", "--no-checkout",
                              "--branch", ref, remote, str(clone)):
                    return False, "git cannot clone this ref"
            tree = "HEAD"
        if not path:
            return True, "git"
        listing = subprocess.run(["git", "-C", str(clone), "ls-tree", tree, "--", unquote(path).rstrip("/")],
                                 capture_output=True, text=True, check=False)
        if listing.returncode != 0:
            return False, f"git ls-tree failed: {(listing.stderr.strip().splitlines() or ['no message'])[0]}"
        return bool(listing.stdout.strip()), "git" if listing.stdout.strip() else "git: no such path at this ref"
    if m := GITHUB_REPO.match(url):
        out = subprocess.run(["git", "ls-remote", "--quiet", f"https://github.com/{m[1]}/{m[2]}", "HEAD"],
                             capture_output=True, text=True, check=False)
        return bool(out.returncode == 0 and out.stdout.strip()), "git"
    return check_http(url)


def check_http(url: str) -> tuple[bool | None, str]:
    """True for 2xx or 3xx, False for another status, None for no answer."""
    out = subprocess.run(["curl", "-s", "-o", "/dev/null", "-L", "--max-time", "30", "--retry", "2",
                          "-A", USER_AGENT, "-w", "%{http_code}", url], capture_output=True, text=True,
                         check=False)
    code = out.stdout.strip() or "000"
    if code == "000":
        return None, "no answer from this machine"
    return code[0] in "23", f"http {code}"


def external_links_at(commit: str) -> set[str]:
    """The http(s) links in every Markdown file tracked at a commit."""
    names = subprocess.run(["git", "-C", str(ROOT), "ls-tree", "-r", "--name-only", commit],
                           capture_output=True, text=True, check=True).stdout.splitlines()
    urls: set[str] = set()
    for name in names:
        if name.endswith(".md"):
            text = subprocess.run(["git", "-C", str(ROOT), "show", f"{commit}:{name}"],
                                  capture_output=True, text=True, check=True).stdout
            urls.update(t for _, t in links_in(text) if t.startswith(("http://", "https://")))
    return urls


def ci_checked(workflow: str, urls: set[str]) -> tuple[bool, str]:
    """Whether the newest successful run of the link workflow on main, at a
    commit in the history of HEAD, saw every one of the given links."""
    out = subprocess.run(["gh", "run", "list", "--workflow", workflow, "--branch", "main", "--limit", "40",
                          "--json", "databaseId,headSha,status,conclusion,createdAt,url"],
                         capture_output=True, text=True, cwd=ROOT, check=False)
    if out.returncode != 0:
        return False, "gh cannot list the runs of the link workflow here"
    for run in json.loads(out.stdout):
        if run["status"] != "completed" or run["conclusion"] != "success":
            continue
        if not git_ok("-C", str(ROOT), "merge-base", "--is-ancestor", run["headSha"], "HEAD"):
            continue
        missing = urls - external_links_at(run["headSha"])
        when = run["createdAt"].replace("T", " ").replace("Z", " UTC")
        if missing:
            return False, (f"the newest successful run, {run['databaseId']} at {run['headSha'][:7]} "
                           f"({when}), did not see {len(missing)} of these links yet: "
                           + " ".join(sorted(missing)))
        return True, (f"{workflow} run {run['databaseId']} at {run['headSha'][:7]} ({when}) checked them "
                      f"on GitHub's runners")
    return False, f"no successful run of {workflow} on main is in the history of HEAD"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--ci-workflow", help="look up links this machine cannot reach in this workflow's runs")
    parser.add_argument("--unreachable-out", type=Path, help="write the links nobody could check to this file")
    args = parser.parse_args()

    files = tracked_paths()
    here = this_repository()
    dirs = {str(PurePosixPath(f).parent) for f in files}
    dirs |= {str(p) for f in files for p in PurePosixPath(f).parents if str(p) != "."}
    where: dict[str, list[str]] = defaultdict(list)
    for md in args.files:
        md = md.resolve()
        for line, target in links_in(md.read_text(encoding="utf-8")):
            where[target].append(f"{md.relative_to(ROOT)}:{line}")

    broken = unreachable = 0
    unchecked: set[str] = set()
    internal = external = 0
    for target in sorted(where):
        sources = where[target]
        if target.startswith(("http://", "https://")):
            external += 1
            if (m := WORKFLOW.match(target)) and (m[1], m[2]) == here:
                ok, how = check_workflow(m[3], files)
            elif target.startswith("https://github.com/"):
                ok, how = check_github(target)
            else:
                ok, how = check_http(target)
        elif re.match(r"^[a-z][a-z0-9+.-]*:", target):
            ok, how = False, "a scheme this tool does not check"
        else:
            internal += 1
            problems = {why for s in sources
                        if (why := check_internal(ROOT / s.rsplit(":", 1)[0], target, files, dirs))}
            ok, how = (not problems), (", ".join(sorted(problems)) or "in the repository")
        if ok:
            print(f"ok    ({how}) {target}")
        elif ok is None:
            unreachable += 1
            unchecked.add(target)
            print(f"UNREACHABLE ({how}) {target}")
        else:
            broken += 1
            print(f"FAIL  ({how}) {target}  [{', '.join(sources)}]")

    print(f"{len(where)} distinct links in {len(args.files)} files: {internal} inside the repository, "
          f"{external} outside, {broken} broken, {unreachable} unreachable from this machine")
    if args.unreachable_out is not None:
        args.unreachable_out.write_text("".join(f"{u}\n" for u in sorted(unchecked)))
    if broken:
        return 1
    if unchecked and args.ci_workflow:
        ok, why = ci_checked(args.ci_workflow, unchecked)
        print(f"the {len(unchecked)} links this machine cannot reach: {why}")
        return 0 if ok else 2
    return 2 if unchecked else 0


if __name__ == "__main__":
    sys.exit(main())
