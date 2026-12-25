# taar — Current State

> **Snapshot, refreshed every release.** Only what is true *now* — release
> history belongs in [`CHANGELOG.md`](../../CHANGELOG.md), forward work in
> [`roadmap.md`](roadmap.md), durable process in
> [`CLAUDE.md`](../../CLAUDE.md). If a fact here is also stated in one of
> those, this file is the one that goes stale; prefer deleting it.

## Version

**0.10.0** — 2026-12-24. Last P(-1) review (0.6.2):
[`docs/audit/2026-11-08-audit.md`](../audit/2026-11-08-audit.md).

`dist/taar.cyr` is 1781 lines (`wc -l`; `cyrius distlib` reports 1764, excluding
its 17-line generated header and `# Requires` block — the two numbers are the
same bundle).

## Toolchain

- **Cyrius pin**: `6.7.24` (`cyrius.cyml [package].cyrius`) — the single source
  of truth. Both CI workflows read it to install the toolchain; no version is
  hardcoded in YAML. A consumer needs cyrius 6.7.22 or later: that release added
  `sys_clock_gettime` to the `syscalls` leaf, and `sys_sock_connect_dl`,
  `sys_epoll_set` and the timed `sys_epoll_wait` to its agnos arm.
- **`lib/`** is a `cyrius deps` build artifact (gitignored), not source. At this
  pin it resolves to 21 files, every one byte-identical to the 6.7.24 bundled
  stdlib snapshot (20 from `[deps] stdlib`, plus `bench` from `[test] stdlib`).
- **Dependency surface.** `[deps] stdlib` is `syscalls`, `fmt`, `assert`,
  `alloc` — taar's *build* list. What a consumer needs is what `distlib`'s
  compile-verify derives: **`syscalls` and `fmt`**, written to both
  `dist/taar.deps` and the bundle's `# Requires` block. `assert` and `alloc`
  serve the test suite and smoke programs and do not reach the sidecar; `bench`
  is in `[test] stdlib`, which only test / bench / fuzz compiles see.
- Known benign `distlib` warning: `sys_openat` and `sys_clock_gettime`
  (x86_64-windows) still undefined after the sidecar verify. taar's non-AGNOS
  `socket` arm is Linux-only (both live in `lib/syscalls_linux_common.cyr`), and
  Windows is not a taar target. The verify compiles six targets and reports the gap; it does not
  fail the run.

## Modules

`[lib].modules` order (single-pass — a module may only reference earlier ones):
`ipv4` → `socket` → `dns`.

| Module | Surface | Since |
|--------|---------|-------|
| `ipv4` | `taar_ipv4_parse`, `taar_ipv4_format_to_buf`, `TAAR_IPV4_PARSE_FAIL` | 0.1.0; leading zeros refused 0.8.2; `taar_` names 0.9.1 |
| `socket` | `taar_udp_open/send/recv/set_timeout_ms/close`, `taar_tcp_open/connect/send/recv/set_timeout_ms/close`, `TAAR_ERR_TIMEOUT`, `TAAR_ERR_INTR` | 0.2.0 (Linux); AGNOS backend 0.3.0; arch-dispatched syscalls 0.3.3; recv-timeout parity 0.5.0; TCP timeout bounds connect + send, AGNOS reply-source filter 0.6.2; AGNOS executed, send deadline + no-connection errors 0.7.0; per-socket AGNOS state, fd validation 0.7.1; Linux send without SIGPIPE 0.9.0; `taar_tcp_close`, public error constants, Linux connect timeout = `TAAR_ERR_TIMEOUT` 0.9.1; AGNOS connect deadline, AGNOS reset ≠ close 0.10.0 |
| `dns` | `taar_resolve_ipv4` — resolver discovery, RFC 1035 A-record query/parse over UDP-53, TCP-53 retry on TC | 0.2.0; AGNOS kernel-leased resolver 0.3.1; reply-acceptance hardening 0.3.3; TCP fallback 0.4.0; fail-closed resolver choice 0.6.2; nameserver failover, `options timeout:` / `attempts:`, EINTR retry 0.8.0; answer owner-name + CNAME-chain validation, OPCODE check 0.8.1; 127.0.0.1 fallback on Linux, case-insensitive question echo 0.8.2; one deadline per query and per TCP retry 0.10.0 |

Planned modules and their triggers live in [`roadmap.md`](roadmap.md). What
every public call promises on both targets, and where they still differ, is
[ADR 0001](../adr/0001-one-socket-and-resolver-contract.md); why its waits end
where they do is [ADR 0003](../adr/0003-a-wait-ends-at-its-deadline.md), and the
names are [ADR 0002](../adr/0002-the-public-surface-for-1-0.md)'s. The pre-0.9.1 names —
`ipv4_parse`, `ipv4_format_to_buf`, `IPV4_PARSE_FAIL`, `taar_sock_close`,
`taar_fill_sockaddr`, `_TAAR_ERR_TIMEOUT`, `_TAAR_ERR_INTR` — still work as
deprecated aliases until 1.0.0, and each warns where it is used.

**`src/socket.cyr` is the only module with per-target arms** — one
`#ifdef CYRIUS_TARGET_AGNOS` split, resolved at the *consumer's* compile
target. `ipv4` is a pure codec with no syscalls; `dns` is platform-neutral
RFC-1035 framing that reaches the kernel only through `socket`'s helpers. The
`taar_*` surface is identical on both targets, so consumers never branch.

## Consumers

| Consumer | Role | Adoption | Pinned at |
|----------|------|----------|-----------|
| `whirl` | curl/wget (HTTP/S) | fully migrated — HTTP transport on `taar_tcp_*` + `taar_resolve_ipv4`, live on both targets | 0.6.2 |
| `dig` | DNS resolver | on `[deps.taar]`, in-tree `ipv4.cyr` dropped; own `dns.cyr` + `resolv.cyr` still to dedup | 0.6.2 |
| `yo` | ping / ICMP | on `[deps.taar]`, in-tree `ipv4.cyr` dropped; still carries `icmp.cyr` | 0.6.2 |

All three are on cyrius `6.7.18` and have to move to 6.7.22 or later with this
tag. Built at 6.7.24 against the 0.10.0 bundle, unchanged but for the deprecation
warnings, each compiles for Linux and AGNOS and passes its own unit suite. `whirl`
gains the most: on AGNOS its sends are unbounded by its 10 s deadline, and its
resolve shares socket state with its HTTP connection, until it bumps (roadmap,
*Consumer migration*).

## Verification

What is actually gated, and what is not.

**Automated (CI: `build`, `aarch64`, `integration`, `agnos`, `security`, `docs`)**

- `cyrius audit` — fmt, lint, docs and tests all green over `src/`,
  `programs/`, `tests/` (including `tests/agnos/`) and `benches/`. Lint and doc
  coverage are hard gates in the `build` job over the same files; `audit` alone
  only reports them.
- **x86_64**: smoke round-trip; unit suite **236 passed / 0 failed** (28
  groups).
- **aarch64** (`qemu-aarch64`, `unit` + smoke *executed*, not just built) — 236
  passed / 0 failed. This leg exists because the 0.3.3 `sendto` defect built
  clean and only failed at runtime.
- **Integration, Linux** (`tests/integration/tc_fallback.sh`): eight cases —
  TC=0 uses UDP, TC=1 retries TCP, TC=1 with no TCP listener falls back, a TCP
  peer lying about its framed length (too long, too short) is refused, a TCP/53
  that drops SYNs is given up on at the 5 s deadline, a UDP reply forged from the
  wrong port is ignored, and `programs/tcp-resolve-smoke.cyr` gets the TCP answer.
  The script builds both programs from the checkout and runs each case under a 30 s timeout, as PID 1 of its own PID
  namespace. The job relaxes Ubuntu's AppArmor user-namespace restriction, then
  probes and warns-and-skips where namespaces are still forbidden.
- **Resolver, Linux** (`tests/integration/resolver.sh`, same job): 31 checks,
  each case with its own bind-mounted resolv.conf and one or more fake
  nameservers that log every query they receive — failover from an
  unreachable, silent, SERVFAIL, REFUSED, unroutable or truncated-and-empty
  server; NXDOMAIN final (the next server is never asked); `options attempts:`
  rounds and the default 2; every round asking every server; the
  three-nameserver limit; a fresh query ID per query; a stop/continue
  mid-wait (EINTR) surviving on both the UDP and the TCP read; how long a server
  that never answers can hold a query (a stream of wrong-ID replies, one just
  before the timeout, a TCP reply dripped a byte at a time, a TCP connect that
  takes seconds) and a client stopped past its timeout; a kernel that refuses
  `clock_gettime` (a seccomp filter, `no_clock.py`); and the answer rules end to
  end — an A for another name skipped (and final when it is the only one), a CNAME
  chain followed; with no resolv.conf at all (an empty `/etc`)
  127.0.0.1 asked; and a question echoed in upper case accepted.
- **AGNOS, executed** (`tests/agnos/run.sh`, the `agnos` job): boots agnos
  1.58.2 with the gnoboot 0.10.0 loader under QEMU + OVMF — both release
  binaries checked against SHA-256s pinned in `tests/agnos/pins.sh` — with
  `tests/agnos/selftest.cyr` as `/bin/agnsh`, the kernel's first program.
  **116 checks**, about half a minute with KVM (`TAAR_AGNOS_TCG=1` runs it without): UDP (open,
  timeouts, payload-count send, reply-source filter with a non-vacuity check that
  the forgeries arrive, fresh-socket peer reset, a reply queued behind strays),
  TCP (connect, send, read to EOF, connect, recv and send deadlines, refused and
  SYN-dropped connects, a reset and a refused read told from a clean close,
  no-connection errors),
  the kernel's UDP queue depth, per-socket state (fd validation, the 8-slot TCP table, fresh-socket defaults, and a
  consumer's TCP and UDP sockets surviving a resolve intact), and
  `taar_resolve_ipv4` end to end through the kernel's DHCP lease against
  `fake_dns.py bylabel` (TC=0, TC retry, three TCP-failure fallbacks, a forged
  reply). Peers and the fake resolver run in a private user + net + mount + PID
  namespace. Exit 2 is VOID (a prerequisite missing) and fails CI.
- `cyrius distlib --check` — a hard gate: the committed bundle must match a
  fresh regeneration. (Before 0.6.2 CI only warned.)
- **Security job** — fails on any syscall-number literal in `src/`,
  `programs/` or `tests/agnos/` (CLAUDE.md's rule).
- `cyrius bench benches/` runs, so the benches keep compiling; the timings are
  not gated (CI runners are too noisy).
- **Supply chain** — `actions/checkout` and `softprops/action-gh-release` are
  SHA-pinned, the cyrius installer is fetched at the pinned tag (it verifies the
  release's checksum and signature; a failed download fails the step), and the
  token is read-only except in the release job.

**Manual / local only**

- `programs/resolve-smoke.cyr` (UDP) and `programs/tcp-resolve-smoke.cyr` (TCP)
  against a live resolver; CI runs both against the fake one.
- **Older kernels.** CI boots 1.58.2, so what the AGNOS arm does without the newer
  calls is run by hand (`TAAR_AGNOS_KERNEL`): the send probe's `sock_send#48`
  fallback before 1.57.13, and "a stream's end is a close" before 1.57.18. At
  0.10.0 agnos 1.57.16 passes 107 of the 116 checks and 1.57.12 passes 106. The red
  ones are what those kernels lack: the UDP queue, a connect deadline below their
  ~8 s, telling a reset or a connection closed without `taar_tcp_close` from a close
  by the peer, a refused buffer with one fd slot free, and on 1.57.12 the 500 ms
  send deadline.
- **aarch64 AGNOS** can't be built: cyrius 6.7.24 has no such target and refuses
  `--aarch64` with `--agnos`. agnos does not boot on aarch64 yet either. The AGNOS
  arm is built and run on x86_64 only.

**Guard coverage is mutation-verified.** Removing any single bounds or
acceptance check in `dns.cyr`, or any of the 0.6.2 guards in `socket.cyr`
(18 checked in the 0.6.2 review), turns the suite red. The AGNOS arm is
mutation-checked through the harness: 14 mutations at 0.7.0 (source filter and
each half of the peer match, payload-count send, both negative-timeout checks,
timeout 0, the fresh-socket peer reset, recv's timeout code, the send deadline,
its 0 → timeout map, the empty-send and no-connection guards), all red but one;
17 more at 0.7.1 for the per-socket tables (fd range and open checks, each
field open initialises, close freeing a slot, the connect-on-connected refusal,
the table bound, the empty-recv guard), 16 red, with the 0.7.0 set re-run
against the rewritten arm. The green one widens the TCP table's scan bound from
8 to 16: the slots past the table read the connection table's -1 entries as "in
use", so nothing changes. Removing the bound outright is red. The 0.8.0
resolver guards — the options clamps and number parse, the three-server bound,
the whole-word keyword, which answers are final and which hand over, the fresh
query ID, the attempts loop, the EINTR retries — were checked against the unit
suite and `resolver.sh`: 18 mutations, all red. 0.8.1's answer rules: 14
mutations (the owner check, CNAME following, the CNAME rdata bound, OPCODE,
class, case folding and its range, label-length compare, the name comparison's
hop budget, backward rule, reserved-prefix and pointer-bounds checks), 12 red;
the other two are in the list below. 0.8.2's: the leading-zero refusal, the
Linux fallback, the echo's case folding, its letter range and its stop before
QTYPE / QCLASS — 5 mutations, all red. 0.10.0's deadlines, clock, connect
answer, end-of-stream question and UDP queue reads: 35 mutations, all red. Two of
the AGNOS ones pass the harness as CI runs it: the end-of-stream question's kernel
check, which is red on an older kernel (1.57.16, by hand), and its rule that a close
outranks a reset, which is red in the unit suite, because agnos 1.58.2 never reports
both.
The Linux forged-reply case was checked the same way (unconnected `sendto`
accepts the forgery). The exceptions are all commented in-source:
- the `ptr >= msg_len` check in `_taar_dns_skip_name` (redundant given the
  backward-pointer rule — unlike the hop budget, which is load-bearing);
- the `len < _TAAR_DNS_HEADER_LEN` check in `_taar_dns_reply_ok` (the
  question-echo check rejects the same inputs; it is kept because it is what
  makes the header reads above it in-bounds);
- the two `set_timeout` result checks in `dns.cyr` (no test can make
  `setsockopt` fail on a fresh socket);
- the AGNOS `taar_udp_recv`'s four reads per poll as an upper bound (no peer in the
  harness sends faster than the loop reads);
- the DNS retry's `_TAAR_DNS_TCP_MAX_SPINS` cap (since 0.7.0 neither backend
  returns 0 for a non-empty send with a deadline set, so nothing reaches it);
- the AGNOS `taar_tcp_send` no-connection guard (redundant: the kernel refuses
  conn -1 itself — the one green mutation above);
- `_taar_dns_first_a`'s "unreadable CNAME target" refusal (redundant in effect:
  such a target never matches an owner, because `_taar_dns_name_eq` refuses a
  malformed name);
- `_taar_dns_name_eq`'s label-content bounds (not observable in the result — an
  overrunning label always fails at its next label — but they keep its reads
  inside the message).

## Carry-forward

- **One AGNOS difference is open**, in [`roadmap.md`](roadmap.md): a reset that
  follows the peer's close hides the close. The accepted ones (the kernel's ~8 s
  bound on a connect, its four-datagram UDP queue) are in ADR 0001's table.
- **AGNOS fds are taar's, not the kernel's, for TCP**: 64..71, eight at most
  (the kernel's conn table). UDP fds are the kernel listener id, 0..7.
- **A resolve waits at most 2 × timeout × `attempts` × servers**: 20 s with one
  server and the defaults, 60 s with three. A dead server costs milliseconds and a
  silent one one timeout per round; the 2 is the TCP retry after a truncated
  reply.
- **With no resolver configured**, Linux asks 127.0.0.1 (glibc / musl) and
  AGNOS, which runs no local resolver, 8.8.8.8 after its kernel lease. A file
  naming only resolvers taar cannot use still fails closed (0.6.2).
