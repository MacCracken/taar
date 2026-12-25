# taar — Roadmap

> **Forward-looking only.** What has already shipped is recorded once, in
> [`CHANGELOG.md`](../../CHANGELOG.md) — it is not duplicated here, because two
> copies of a release history drift. Current state (version, module surface,
> what is verified) lives in [`state.md`](state.md). Every item names what it
> waits on; "ready" means nothing blocks it.

## Growth rule

taar grows **per second-consumer trigger**, not up-front. A module folds in
when a real consumer's duplication forces it — the founding case being `ipv4`,
which `yo` and `dig` shipped byte-identical. Nothing in the backlog is built
until its trigger actually fires; a plausible future need is not a trigger.
Hardening of what already ships is not growth and does not wait on a consumer.

## AGNOS parity

`tests/agnos/run.sh` boots a pinned agnos kernel under QEMU and runs
`tests/agnos/selftest.cyr` against it, in CI. One difference between the arms is
left that taar did not choose; the accepted ones are in
[ADR 0001](../adr/0001-one-socket-and-resolver-contract.md)'s table.

- **A reset that follows the peer's close.** When the peer has closed and the
  caller goes on sending, the peer answers with a reset, and agnos then forgets
  the close: if its end had not been read yet, `taar_tcp_recv` says -ECONNRESET
  where Linux says 0. Erring that way is safe (a complete stream reads as cut
  off, not the reverse). It takes a caller that sends after its peer has closed, as
  an HTTP client can when the server answers before the upload is done.
  *Waits on:* agnos keeping `EPOLLRDHUP` set on a dead connection whose peer had
  closed; `_taar_stream_end` already puts the close first, and the harness has a
  canary that goes red when the kernel does.

## Stub-resolver completeness

`taar_resolve_ipv4` against what glibc and musl stubs do, testable on Linux with
the unit suite and `tests/integration/`. What is left is low-value or
trigger-gated.

- **Detect oversize datagrams.** A UDP reply over 2 KB is cut silently (no
  `MSG_TRUNC`) and parsed as if whole. Memory-safe; compliant servers stay under
  512 bytes because taar sends no EDNS OPT. *Ready, low value.*
- **Search domains.** `search` / `domain` and `options ndots:` are ignored:
  names are resolved exactly as given, never with a suffix appended. glibc and
  musl try short names against the search list. *Waits on:* a consumer that
  resolves short names (none does: whirl takes hosts from URLs, dig is
  explicit).

## 1.0.0 — criteria

- Every planned consumer (`yo`, `dig`, `whirl`, + traceroute if it lands) on
  taar with no in-tree duplication — see *Consumer migration*.
- Every module's AGNOS backend **executed**, not merely compiled — true on
  x86_64 since 0.7.0. On aarch64 it can't even be compiled yet. *Waits on:*
  cyrius having an aarch64 AGNOS target (6.7.24 refuses `--aarch64` with
  `--agnos`), and agnos booting there (its 1.6x port).
- The AGNOS parity items closed, or each written into the contract ADR as a
  documented target difference: true since 0.10.0.
- Frozen public surface + the contract ADR: done, ADRs 0001 to 0003.
- **The deprecated aliases removed** (ADR 0002's table): the deprecated blocks
  at the end of `src/ipv4.cyr` and `src/socket.cyr`, the `_TAAR_ERR_*` and
  `IPV4_PARSE_FAIL` constants, and the `deprecated-names` test group.

## Backlog (v1, trigger-gated)

Grown only when the named trigger fires.

- **`icmp` module** — echo packet construction + checksum, lifted from `yo`'s
  `icmp.cyr`; the AGNOS side is `icmp_echo`#55. *Trigger:* a second ICMP
  consumer (traceroute is the likely one). `yo` alone duplicates nothing.
- **`tls` / `http` submodules** — HTTPS above taar's TCP layer; `whirl` carries
  it today. *Trigger:* a second consumer needing them.
- **IPv6** — AAAA queries, v6 sockets, v6 nameservers (an IPv6-only resolv.conf
  is the one host config taar cannot resolve on). *Trigger:* a consumer that
  needs v6.

## Consumer migration

Consumer-repo work, handled there; listed so taar's 1.0 criteria are visible.

- **cyrius 6.7.22 or later** — taar 0.10.0 calls `syscalls` wrappers that
  release added, so the pin moves with the taar tag or before it.
- **Rename for 0.9.1 / 1.0.0** (ADR 0002). Each old name warns where it is used
  and is gone at 1.0.0:
  `ipv4_parse` → `taar_ipv4_parse`, `ipv4_format_to_buf` →
  `taar_ipv4_format_to_buf`, `IPV4_PARSE_FAIL` → `TAAR_IPV4_PARSE_FAIL` (yo,
  dig); `taar_sock_close` → `taar_tcp_close` (whirl, dig). The constants warn too
  since 0.10.0. dig can also drop its
  mirrored `TCP_EINPROGRESS` (-115) and `PLATFORM_ERR_TIMEOUT` (-11) for taar's
  `TAAR_ERR_TIMEOUT`, which a connect timeout returns on both targets.
- **Bump to 0.10.0** — matters to all three. `yo` and `dig` parse user-typed
  addresses (and dig its resolv.conf) with `ipv4_parse`, which since 0.8.2
  refuses a leading zero: `010.1.1.1` is no longer read as 10.1.1.1. Neither
  tool's tests rely on the old reading. And to `whirl`, the one consumer of
  `socket` and `dns`. On AGNOS its sends become bounded by the 10 s deadline it already
  sets (they were not — its 1000-try loop on a 0 return could wait hours), a
  recv with no connection is an error rather than a clean close (0.7.0), and
  its resolve no longer shares socket state with its HTTP connection (0.7.1).
  On both targets its lookups fail over across resolv.conf's nameservers and
  survive a signal (0.8.0), and only take an address for the host asked or its
  CNAME chain (0.8.1); with no resolver configured on Linux it asks 127.0.0.1
  rather than 8.8.8.8, and a resolver that echoes the name in another case
  works (0.8.2). On Linux a send to a server that has gone no longer kills it
  with SIGPIPE (0.9.0). On AGNOS its connect takes the deadline it sets, and a
  body cut off by a reset is an error rather than the end of the body; on both
  targets a lookup has a bound (0.10.0).
- **`dig`'s UDP transport onto `taar_udp_*`.** dig's DNS-over-TCP already runs
  on `taar_tcp_*` (its `src/tcp.cyr`). Its connect-then-write UDP transport
  still duplicates `taar_udp_send`'s RFC 5452 reasoning, and dig held it back
  pending a review of taar's AGNOS UDP arm — which taar's harness has executed
  since 0.7.0. dig's DNS layer stays its own by design: it needs any qtype and
  the response bytes, which `taar_resolve_ipv4` deliberately does not give.
  Consumer-repo work.
- **`yo`'s `icmp.cyr`** — waits on the `icmp` backlog item.
