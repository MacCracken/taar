# Pinned AGNOS boot chain for tests/agnos/run.sh — sourced, not executed.
#
# The kernel and the UEFI loader are taken from their projects' GitHub
# releases at these exact versions, and each download must match the SHA-256
# below. The hashes are pinned here rather than read from the release's own
# SHA256SUMS, so a re-uploaded asset cannot quietly change what taar is tested
# against. A new kernel is a new test environment: bump deliberately, run the
# harness, and say so in the CHANGELOG.
#
# Both assets are reproducible builds: at these versions they are
# byte-identical to `scripts/build.sh` in ../agnos and the build in ../gnoboot.

AGNOS_VERSION=1.58.2
AGNOS_ASSET=agnos-x86_64
AGNOS_SHA256=221512ca6b557c13305c8a2c6f1ae2265c0825b6777e19c582152c87989a5404

GNOBOOT_VERSION=0.10.0
GNOBOOT_ASSET=BOOTX64.EFI
GNOBOOT_SHA256=a980909496068be7e0b54d43d92d6964621ee41a91da6598ea5880eac0f68ca6
