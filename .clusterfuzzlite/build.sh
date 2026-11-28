#!/bin/bash -eu
# ClusterFuzzLite's and OSS-Fuzz's entry point. The build itself, in the
# OSS-Fuzz contract, is oss-fuzz/build.sh.
exec "$SRC/lwip-fuzzing/oss-fuzz/build.sh"
