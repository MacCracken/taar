#!/usr/bin/env python3
"""Run a program under a seccomp filter that refuses clock_gettime(2) with EPERM.

    no_clock.py <program> [args...]

Used by tests/integration/resolver.sh: a sandbox that leaves clock_gettime out
of its filter must slow taar's resolver down at worst, never hang it. x86_64
only. The filter survives the exec and lets every other call through, so it
needs no privilege beyond PR_SET_NO_NEW_PRIVS.
"""
import ctypes
import os
import struct
import sys

PR_SET_SECCOMP, PR_SET_NO_NEW_PRIVS = 22, 38
SECCOMP_MODE_FILTER = 2
SYS_CLOCK_GETTIME = 228                      # x86_64
RET_ALLOW, RET_ERRNO, EPERM = 0x7FFF0000, 0x00050000, 1

# struct sock_filter {u16 code; u8 jt; u8 jf; u32 k}: load the syscall number,
# then EPERM if it is clock_gettime, else allow.
prog = b"".join(struct.pack("=HBBI", *insn) for insn in [
    (0x20, 0, 0, 0),                         # BPF_LD | BPF_W | BPF_ABS, seccomp_data.nr
    (0x15, 0, 1, SYS_CLOCK_GETTIME),         # BPF_JMP | BPF_JEQ | BPF_K
    (0x06, 0, 0, RET_ERRNO | EPERM),         # BPF_RET | BPF_K
    (0x06, 0, 0, RET_ALLOW),
])


class SockFprog(ctypes.Structure):
    _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.c_void_p)]


buf = ctypes.create_string_buffer(prog, len(prog))
fprog = SockFprog(len(prog) // 8, ctypes.cast(buf, ctypes.c_void_p))
libc = ctypes.CDLL(None, use_errno=True)
ul = ctypes.c_ulong
if libc.prctl(PR_SET_NO_NEW_PRIVS, ul(1), ul(0), ul(0), ul(0)) != 0:
    sys.exit("no_clock: prctl(PR_SET_NO_NEW_PRIVS) failed: " + os.strerror(ctypes.get_errno()))
if libc.prctl(PR_SET_SECCOMP, ul(SECCOMP_MODE_FILTER), ctypes.byref(fprog)) != 0:
    sys.exit("no_clock: prctl(PR_SET_SECCOMP) failed: " + os.strerror(ctypes.get_errno()))
os.execv(sys.argv[1], sys.argv[1:])
