# taar

> तार — *wire / string / connection.*

**taar** is the network-probe substrate library for AGNOS's first-party
network tools. It holds the primitives those tools share — address codecs,
socket I/O, packet construction, DNS — so each tool (`yo`, `dig`, `whirl`)
stays a thin front-end over a common, well-tested core rather than carrying
its own copy.

Sanskrit/Hindi system-library naming lane (per AGNOS naming conventions);
the tools that consume it sit in the English-wordplay lane.

## Status

**v0.10.0.** taar opened at the extraction trigger — `yo` (ping/ICMP) and
`dig` (DNS) shipped with a byte-identical `ipv4.cyr`, and that duplication is
the signal to extract — then grows per-protocol as each consumer folds in.
All three consumers are on `[deps.taar]` today; `whirl` (HTTP/S) drove the
`socket` and `dns` folds.

| Module | Surface | Status |
|--------|---------|--------|
| `ipv4` | `taar_ipv4_parse` (strict dotted-quad → packed u32), `taar_ipv4_format_to_buf` | **shipped** |
| `socket` | raw-syscall UDP **and TCP** primitives (`taar_udp_*` / `taar_tcp_*`), Linux + AGNOS backends | **shipped** |
| `dns` | `taar_resolve_ipv4` — resolver discovery + RFC 1035 A-record query/parse over UDP-53, retried over TCP-53 when a reply is truncated | **shipped** |
| `icmp` | echo packet build + checksum | planned |
| `tls` / `http` | HTTPS above taar's TCP layer | planned |

Planned modules are built only when a second consumer's duplication forces
them — see [the roadmap](docs/development/roadmap.md) for each trigger.

`src/socket.cyr` is the only module with per-target arms: one
`#ifdef CYRIUS_TARGET_AGNOS` split covering Linux and AGNOS. `ipv4` is a pure
codec with no syscalls, and `dns` is platform-neutral RFC-1035 framing that
reaches the kernel only through `socket`. The `taar_*` surface is identical on
both targets, so consumers never branch — the bundle ships both arms and the
branch resolves at the **consumer's** compile target.

Address packing mirrors `agnos/kernel/core/net.cyr` `ip4()`
(`(a<<24)|(b<<16)|(c<<8)|d`), so a parsed address is byte-comparable with
kernel struct fields and ready as the packed-addr argument to the AGNOS
`sock_connect` / `udp_send` syscalls.

### Targets

| Target | Built | Tests executed |
|--------|-------|----------------|
| Linux x86_64 | CI | yes — unit + integration |
| Linux aarch64 | CI | yes — unit + smoke, under `qemu-user` |
| AGNOS x86_64 | CI | yes — booted under QEMU, socket + resolver checks |

## Consuming taar

Add a dep block to your `cyrius.cyml` (local path during development;
git+tag once published):

```toml
[deps.taar]
git = "https://github.com/MacCracken/taar.git"
path = "../taar"
tag = "0.10.0"
modules = ["dist/taar.cyr"]
```

Then `include "lib/taar.cyr"` after `cyrius deps`.

The dist bundle carries no stdlib code. Stdlib symbols (`fmt_int_buf`,
`store8`, the `sys_*` wrappers, …) come from the consumer's `lib/`. The bundle
needs exactly two stdlib leaves, **`syscalls` and `fmt`**, and names them in two
places: `dist/taar.deps` (the sidecar `cyrius deps` reads) and a `# Requires`
block of `include "lib/syscalls.cyr"` / `include "lib/fmt.cyr"` at the top of
`dist/taar.cyr`. cyrius's distlib compile-verifies both (6.6.18+). taar's own
`[deps] stdlib` also lists `assert` and `alloc` for the test suite, but those
no longer reach consumers.

The consumer's own cyrius pin must be **6.7.22 or later**: that release added the
`syscalls` wrappers 0.10.0 uses. The AGNOS arm runs in full on agnos 1.57.20 or
later. On an older kernel it still works, with the differences
[ADR 0001](docs/adr/0001-one-socket-and-resolver-contract.md) lists.

## Build & test

Requires the cyrius toolchain pinned in `cyrius.cyml` (`6.7.24`); run
`cyrius deps` first to vendor the stdlib into `lib/`.

```sh
cyrius audit                                        # fmt + lint + docs + tests + bench
cyrius test tests/                                  # tests/taar.tcyr — 236 assertions
cyrius test --aarch64 tests/                        # same suite on aarch64 (needs qemu-user)
cyrius bench benches/                               # codec / parser timings
cyrius build programs/smoke.cyr build/taar-smoke    # compiles + round-trips an address
cyrius distlib                                      # regenerate dist/taar.cyr + .deps
```

Live checks need a real resolver. CI runs both programs against the fake one
below:

```sh
cyrius build programs/resolve-smoke.cyr build/taar-resolve            # DNS over UDP
cyrius build programs/tcp-resolve-smoke.cyr build/taar-tcp-resolve    # DNS over TCP
```

The DNS truncation path can't be unit-tested — no live resolver truncates on
demand — so `tests/integration/` stands up a fake resolver that answers
differently over UDP and TCP, inside `unshare -rn` so it can hold port 53
without root. It also simulates a TCP/53 that drops SYNs and a reply forged
from the wrong port. The script builds its own binaries from the checkout, and
runs in CI:

```sh
tests/integration/tc_fallback.sh
```

Nameserver failover gets the same treatment, with several fake nameservers
per case behind a private `resolv.conf`: a dead, silent, SERVFAIL or REFUSED
server hands over to the next, NXDOMAIN does not, `options timeout:` /
`attempts:` are honoured, a resolve survives a stop/continue mid-wait, and a
server that keeps sending without answering holds it no longer than a silent one:

```sh
tests/integration/resolver.sh
```

The AGNOS backend is executed on the AGNOS kernel itself. The harness boots a
pinned, checksum-verified agnos release under QEMU with
`tests/agnos/selftest.cyr` as its first program, against host-side peers and
the same fake resolver, all inside a private namespace. It needs
`qemu-system-x86_64`, OVMF, mtools, parted, sgdisk and `mkfs.ext2`, and runs in
CI:

```sh
tests/agnos/run.sh
```

## Documentation

- [`CHANGELOG.md`](CHANGELOG.md) — release history (the only record of it).
- [`docs/development/state.md`](docs/development/state.md) — current snapshot:
  module surface, consumer adoption, what is and isn't verified.
- [`docs/development/roadmap.md`](docs/development/roadmap.md) — forward work,
  and what each item waits on.
- [`docs/audit/`](docs/audit/) — dated P(-1) review reports; the latest is
  [2026-11-08](docs/audit/2026-11-08-audit.md).
- [`docs/adr/`](docs/adr/) — decision records. [0001](docs/adr/0001-one-socket-and-resolver-contract.md)
  is the contract both backends keep: what every call returns, how timeouts,
  fds and errors behave, and where Linux and AGNOS still differ.
- [`CLAUDE.md`](CLAUDE.md) — durable conventions and the work loop.

## License

GPL-3.0-only.
