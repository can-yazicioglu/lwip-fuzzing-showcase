# Third-party notices

This repository's own code, scripts, documentation and corpora are under the
MIT licence in [LICENSE](LICENSE). The software below is not part of the
repository. The scripts download it at build time, and it keeps its own
licence. A copy of the Docker image built from
[oss-fuzz/Dockerfile](oss-fuzz/Dockerfile) contains all of it, so whoever
passes such an image on must follow these licences.

## lwIP

The three trees under test are fetched by
[scripts/fetch_third_party.sh](scripts/fetch_third_party.sh) at the commits
pinned in [third_party/versions.env](third_party/versions.env), and are
compiled but never changed.

| Tree | Source | Licence |
|---|---|---|
| lwIP 2.2.1 and upstream master | [github.com/lwip-tcpip/lwip](https://github.com/lwip-tcpip/lwip) | BSD 3-Clause, Copyright (c) 2001, 2002 Swedish Institute of Computer Science, in the file `COPYING` of each tree |
| NXP MCUXpresso lwIP | [github.com/nxp-mcuxpresso/lwip](https://github.com/nxp-mcuxpresso/lwip) | BSD 3-Clause, the same `COPYING` file, and NXP's own files carry `SPDX-License-Identifier: BSD-3-Clause` (see its `SW-Content-Register.txt`) |

No lwIP source file is copied into this repository. The harness follows the
input format and the network addresses of lwIP's own fuzz harness in
`test/fuzz/`, as the [README](README.md#credit) says, and its code is written
for this project.

## Tools

These are installed by [scripts/setup_env.sh](scripts/setup_env.sh) or by the
Dockerfile, and the project only runs them.

| Tool | Licence |
|---|---|
| LLVM 18: clang, libFuzzer, the sanitizers, llvm-cov and llvm-profdata | Apache 2.0 with LLVM exceptions |
| [scapy](https://scapy.net/) 2.8.0, which the tools that write and check the seeds import | GPL 2.0 only |
| matplotlib 3.11.2, which draws the figures | the matplotlib licence, based on the PSF licence |
| ruff 0.16.9, the Python linter | MIT |
| Ubuntu 24.04, the base of the Docker image | the licences of its packages |
| [OSS-Fuzz](https://github.com/google/oss-fuzz)'s builder image, the base of `.clusterfuzzlite/Dockerfile` | Apache 2.0 for OSS-Fuzz's own files, and the licences of its packages |

pip also installs the packages these depend on, such as NumPy and Pillow,
each under its own licence. The Python versions are pinned in
[tools/requirements.txt](tools/requirements.txt), and the toolchain is
recorded in [docs/environment.md](docs/environment.md).
