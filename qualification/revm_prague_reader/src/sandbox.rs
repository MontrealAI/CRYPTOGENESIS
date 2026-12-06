//! Linux process limits and an allowlist for the inherited broker streams.

use libc::{c_char, c_int, c_uint, c_void};
use std::ffi::CString;
use std::io;

// These constants and the syscall policy match the audited Compute worker's
// process boundary. The Rust interpreter does not allocate executable memory.
const ALLOW: c_uint = 0x7fff_0000;
const DENY: c_uint = 0x0005_0000 | libc::EPERM as c_uint;
const SYNC_THREADS: c_uint = 4;
const SYSCALLS: &[&str] = &[
    "read",
    "write",
    "close",
    "exit",
    "exit_group",
    "brk",
    "mmap",
    "mprotect",
    "munmap",
    "madvise",
    "mremap",
    "rt_sigaction",
    "rt_sigprocmask",
    "rt_sigreturn",
    "sigaltstack",
    "futex",
    "clock_gettime",
    "sched_yield",
    "getpid",
    "gettid",
    "getrandom",
];

#[link(name = "libseccomp.so.2", kind = "dylib", modifiers = "+verbatim")]
extern "C" {
    fn seccomp_init(action: c_uint) -> *mut c_void;
    fn seccomp_attr_set(context: *mut c_void, attribute: c_uint, value: c_uint) -> c_int;
    fn seccomp_syscall_resolve_name(name: *const c_char) -> c_int;
    fn seccomp_rule_add(
        context: *mut c_void,
        action: c_uint,
        syscall: c_int,
        count: c_uint,
        ...
    ) -> c_int;
    fn seccomp_load(context: *mut c_void) -> c_int;
    fn seccomp_release(context: *mut c_void);
}

pub fn activate() -> io::Result<()> {
    // SAFETY: Each rlimit pointer is live for the call. prctl passes the five
    // Linux arguments with kernel-word width and does not pass any pointers.
    unsafe {
        for (resource, value) in [
            (libc::RLIMIT_CORE, 0),
            (libc::RLIMIT_AS, 512 * 1024 * 1024),
            (libc::RLIMIT_CPU, 12),
            (libc::RLIMIT_FSIZE, 2 * 1024 * 1024),
        ] {
            let bound = libc::rlimit {
                rlim_cur: value,
                rlim_max: value,
            };
            if libc::setrlimit(resource, &bound) != 0 {
                return Err(io::Error::last_os_error());
            }
        }
        if libc::prctl(
            libc::PR_SET_NO_NEW_PRIVS,
            1 as libc::c_ulong,
            0 as libc::c_ulong,
            0 as libc::c_ulong,
            0 as libc::c_ulong,
        ) != 0
        {
            return Err(io::Error::last_os_error());
        }
    }
    // SAFETY: The null check establishes a valid libseccomp context. The
    // context is used on this thread and released once, even on policy errors.
    unsafe {
        let context = seccomp_init(DENY);
        if context.is_null() {
            return Err(io::Error::other(
                "could not initialize the REVM syscall filter",
            ));
        }
        let configured = (|| {
            if seccomp_attr_set(context, SYNC_THREADS, 1) != 0 {
                return Err(io::Error::other(
                    "could not synchronize the REVM syscall policy",
                ));
            }
            for name in SYSCALLS {
                let symbol = CString::new(*name).map_err(io::Error::other)?;
                let syscall = seccomp_syscall_resolve_name(symbol.as_ptr());
                if syscall < 0 || seccomp_rule_add(context, ALLOW, syscall, 0) != 0 {
                    return Err(io::Error::other(
                        "kernel syscall vocabulary differs from the REVM policy",
                    ));
                }
            }
            if seccomp_load(context) != 0 {
                return Err(io::Error::other("kernel refused the REVM syscall policy"));
            }
            Ok(())
        })();
        seccomp_release(context);
        configured
    }
}
