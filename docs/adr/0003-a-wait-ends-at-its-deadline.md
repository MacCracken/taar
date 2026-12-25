# 0003 — A wait ends at its deadline, and a reset is not a close

**Status**: Accepted
**Date**: 2026-12-24
**Amends**: [0001](0001-one-socket-and-resolver-contract.md) — its rules on returns
and timeouts, and its rows for connect, set-timeout, receive and resolve, read as
decided here. [0002](0002-the-public-surface-for-1-0.md) — an AGNOS connect
deadline is `TAAR_ERR_TIMEOUT` too.

## Context

ADR 0001 left three places where a caller waited longer than the timeout in force,
or was told something untrue:

1. **An AGNOS connect took the kernel's ~8 s** whatever timeout the socket had, and
   its expiry was -1, the same as a refusal.
2. **A resolve started its timeout afresh** for each datagram and each read: up to 8
   datagrams per query, then up to 18 reads in its TCP retry. With `timeout:1`, a
   server that sent a wrong-ID reply every 0.4 s held one query for 3.2 s, and one
   that dripped its TCP reply a byte at a time held it for 7.2 s.
3. **Every end of an AGNOS stream read as `0`**, "the peer closed": a clean close, a
   reset, and a read the kernel refused, for a bad buffer say. A consumer reading to
   the end could take part of a body for all of it.

Each waited on something that has since shipped. The first and the third needed
wrappers in cyrius's AGNOS stdlib. The second needed a monotonic clock in the
`syscalls` leaf, because yo does not carry `chrono`, which had the only one. cyrius
6.7.22 has them all. The third also needed agnos to free a closed epoll instance,
which it does since 1.57.20.

## Decision

**A wait ends at the deadline its timeout sets. `0` from a receive means that the
peer closed.**

- **Connect.** The socket's timeout bounds it on both targets, and its expiry is
  `TAAR_ERR_TIMEOUT`. The agnos kernel gives up by itself after ~8 s. That is -1,
  because the caller's time had not run out.
- **Resolve.** Each query has one `timeout` in all, whatever the server sends. Its TCP
  retry has one more, for the connect, the send and the reads together. So a
  resolve waits at most 2 × `timeout` × `attempts` × servers: 20 s with one server
  and the defaults, 60 s with three.
- **The end of a stream.** `taar_tcp_recv` on AGNOS asks the kernel why a read failed:
  a clean close is `0`, a dead connection -ECONNRESET, a refused call -1 (the buffer
  is not the program's, or the connection was closed without `taar_tcp_close`).
- **When it cannot ask, the answer is `0`**, as it was. It cannot without free fd
  slots, nor, for a reset, on a kernel before agnos 1.57.18. An error there would turn
  every clean close into a failure.

What is left of the differences is in ADR 0001's table.

## Consequences

- **Positive**
  - The longest a resolve can take follows from `timeout`, `attempts` and the number
    of servers. Before, it also depended on what the servers sent.
  - A body that a reset cut off is an error on AGNOS, as it was on Linux.
- **Negative**
  - A DNS server that answers over TCP, but needs more than one `timeout` for the
    connect and the reply together, now loses to the truncated UDP answer.
  - The end of an AGNOS stream takes two free fd slots for the length of the call.
  - A consumer of the bundle needs cyrius 6.7.22 or later.
- **Neutral**
  - Where the kernel refuses `clock_gettime` (a strict seccomp filter), a resolve is
    bounded by its counts of datagrams and reads, as in 0.9.1.

## Alternatives considered

- **One deadline for the whole resolve.** Rejected: resolv.conf's `timeout` is how long
  to wait for one server before asking the next, and with a total a silent first
  server would use up the time of the ones after it.
- **One timeout for a query and its TCP retry together.** Rejected: a truncated reply
  that arrives late would leave the retry no time, and the resolve would settle for
  the truncated answer.
- **An error when the end of a stream cannot be explained.** Rejected: it would never
  take a part for the whole, but a program with a full fd table, or on an older
  kernel, could not read any stream to its end.
- **`0` for a refused read, since it is the caller's mistake.** Rejected: it would
  hide the mistake behind a stream that looks complete.
