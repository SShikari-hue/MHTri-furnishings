"""Live, read-only access to Dolphin's emulated RAM (the Wii's MEM1 and MEM2).

Module shared by the MH Tri tools (furnishings, crowns): the same copy in every project.

  Linux   Dolphin keeps the RAM in a shared memory file (/dev/shm/dolphin-emu.*), already deleted from
          disk but still open: it is read through /proc/<pid>/fd. Works with Flatpak too. No special permission.
  Windows ReadProcessMemory on the Dolphin process (like Dolphin Memory Engine). No special permission.
  macOS   task_for_pid + mach_vm_read: the system only allows it for root (run with sudo).

MEM1 is recognised by the disc id at address 0x80000000 (e.g. RMHP08). In Dolphin's address space MEM2
sits 0x10000000 after MEM1; if it isn't there, the 64 MiB region is searched.
"""
import os, struct, sys, time

MEM1_SIZE, MEM2_SIZE = 0x01800000, 0x04000000
MEM1_REGION = 0x02000000          # Dolphin reserves 32 MiB for MEM1
GAMES = {b'RMHP08': 'eu', b'RMHE08': 'us', b'RMHJ08': 'jp'}
# the game's frame counter (advances once per game cycle): tells a running Dolphin from a paused or frozen one
FRAME = {'eu': 0x8065AA6C, 'us': 0x806585EC}


class Mem:
    """Common interface: read(addr, n) with Wii addresses (0x80000000 MEM1, 0x90000000 MEM2)."""
    game = None
    region = None
    how = ''

    def _raw(self, where, off, n):
        raise NotImplementedError

    def read(self, addr, n):
        if 0x80000000 <= addr and addr + n <= 0x80000000 + MEM1_SIZE:
            return self._raw(1, addr - 0x80000000, n)
        if 0x90000000 <= addr and addr + n <= 0x90000000 + MEM2_SIZE:
            return self._raw(2, addr - 0x90000000, n)
        raise ValueError('address outside RAM: %08x' % addr)

    def u16(self, a):
        return struct.unpack('>H', self.read(a, 2))[0]

    def u32(self, a):
        return struct.unpack('>I', self.read(a, 4))[0]

    def running(self):
        """the Dolphin process still exists (overridden where needed)"""
        return True

    def alive(self):
        try:
            return self.running() and self._raw(1, 0, 6) == self.game
        except Exception:
            return False

    def close(self):
        pass


# ---------------------------------------------------------------- Linux

class LinuxMem(Mem):
    how = 'shm'

    def __init__(self, pid, fdpath, mem2_off):
        self.pid = pid
        # unbuffered: with Python's buffer, reads close to the previous one return stale data
        self.f = open(fdpath, 'rb', buffering=0)
        st = os.fstat(self.f.fileno())
        self.ident = (st.st_dev, st.st_ino)
        self.mem2 = mem2_off

    def _raw(self, where, off, n):
        if where == 2:
            if self.mem2 is None:
                raise ValueError('MEM2')
            off += self.mem2
        self.f.seek(off)
        b = self.f.read(n)
        if len(b) != n:
            raise OSError('short read')
        return b

    def running(self):
        # The memory file stays readable as long as we keep it open, even after Dolphin exits: without
        # this check the app would keep showing the last RAM as "live".
        # Also, when you stop the game but keep Dolphin open, Dolphin closes that file and creates a new
        # one at the next start: check that it still holds exactly ours (same inode).
        try:
            with open('/proc/%d/comm' % self.pid) as f:
                if 'dolphin' not in f.read().lower():
                    return False
            fds = '/proc/%d/fd' % self.pid
            for fd in os.listdir(fds):
                try:
                    st = os.stat(os.path.join(fds, fd))
                except OSError:
                    continue
                if (st.st_dev, st.st_ino) == self.ident:
                    return True
            return False
        except OSError:
            return False

    def close(self):
        try:
            self.f.close()
        except OSError:
            pass


def _linux_candidates():
    for pid in os.listdir('/proc'):
        if not pid.isdigit():
            continue
        try:
            with open('/proc/%s/comm' % pid) as f:
                comm = f.read().strip().lower()
        except OSError:
            continue
        if 'dolphin-emu' in comm or comm in ('dolphin', 'dolphin-tool'):
            yield int(pid)


def _linux_all():
    for pid in _linux_candidates():
        fds = '/proc/%d/fd' % pid
        try:
            names = os.listdir(fds)
        except OSError:
            continue
        shm = None
        for fd in names:
            try:
                target = os.readlink(os.path.join(fds, fd))
            except OSError:
                continue
            if 'dolphin-emu' in os.path.basename(target) and ('shm' in target or 'memfd' in target):
                shm = (os.path.join(fds, fd), target.replace(' (deleted)', ''))
                break
        if not shm:
            continue
        # MEM2 offset in the file: the 64 MiB mapping of that file in /proc/<pid>/maps
        mem2 = None
        try:
            with open('/proc/%d/maps' % pid) as f:
                for line in f:
                    p = line.split(None, 5)
                    if len(p) == 6 and shm[1] in p[5]:
                        a, b = (int(x, 16) for x in p[0].split('-'))
                        if b - a == MEM2_SIZE:
                            mem2 = int(p[2], 16)
                            break
        except OSError:
            pass
        try:
            m = LinuxMem(pid, shm[0], mem2)
            gid = m._raw(1, 0, 6)
        except OSError:
            continue
        if gid in GAMES:
            m.game, m.region = gid, GAMES[gid]
            yield m
        else:
            m.close()


def _pick_mem2(m, mem1, candidates):
    """Dolphin's MEM2 sits 0x10000000 after MEM1 (physical view); otherwise the first readable 64 MiB region.

    Dolphin also maps MEM1 on its own, elsewhere: 0x10000000 after that copy there can be unrelated memory that
    reads fine (all zeros), so that address only comes first when it really is one of the 64 MiB regions.
    """
    near = mem1 + 0x10000000
    for b in sorted(candidates, key=lambda c: c != near) + ([] if near in candidates else [near]):
        m.base[2] = b
        try:
            m._raw(2, MEM2_SIZE - 4, 4)
            m._raw(2, 0, 4)
            m.mem2_candidates = candidates
            return
        except OSError:
            continue
    m.base[2] = None
    m.mem2_candidates = []


# ---------------------------------------------------------------- Windows

def _win_all():
    import ctypes
    from ctypes import wintypes as W
    k32 = ctypes.WinDLL('kernel32', use_last_error=True)

    class PE32(ctypes.Structure):
        _fields_ = [('dwSize', W.DWORD), ('cntUsage', W.DWORD), ('th32ProcessID', W.DWORD),
                    ('th32DefaultHeapID', ctypes.c_size_t), ('th32ModuleID', W.DWORD), ('cntThreads', W.DWORD),
                    ('th32ParentProcessID', W.DWORD), ('pcPriClassBase', ctypes.c_long), ('dwFlags', W.DWORD),
                    ('szExeFile', ctypes.c_wchar * 260)]

    class MBI(ctypes.Structure):
        _fields_ = [('BaseAddress', ctypes.c_void_p), ('AllocationBase', ctypes.c_void_p),
                    ('AllocationProtect', W.DWORD), ('PartitionId', W.WORD), ('RegionSize', ctypes.c_size_t),
                    ('State', W.DWORD), ('Protect', W.DWORD), ('Type', W.DWORD)]

    k32.CreateToolhelp32Snapshot.restype = W.HANDLE
    k32.OpenProcess.restype = W.HANDLE
    k32.VirtualQueryEx.argtypes = [W.HANDLE, ctypes.c_void_p, ctypes.POINTER(MBI), ctypes.c_size_t]
    k32.VirtualQueryEx.restype = ctypes.c_size_t
    k32.ReadProcessMemory.argtypes = [W.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                      ctypes.POINTER(ctypes.c_size_t)]
    k32.Process32FirstW.argtypes = k32.Process32NextW.argtypes = [W.HANDLE, ctypes.POINTER(PE32)]
    k32.CloseHandle.argtypes = [W.HANDLE]

    pids = []
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)
    pe = PE32()
    pe.dwSize = ctypes.sizeof(PE32)
    ok = k32.Process32FirstW(snap, ctypes.byref(pe))
    while ok:
        if 'dolphin' in pe.szExeFile.lower():
            pids.append(pe.th32ProcessID)
        ok = k32.Process32NextW(snap, ctypes.byref(pe))
    k32.CloseHandle(snap)

    class WinMem(Mem):
        how = 'process'

        def __init__(self, h, mem1, mem2):
            self.h, self.base = h, {1: mem1, 2: mem2}

        def _raw(self, where, off, n):
            base = self.base[where]
            if base is None:
                raise ValueError('MEM2')
            buf = ctypes.create_string_buffer(n)
            got = ctypes.c_size_t()
            if not k32.ReadProcessMemory(self.h, ctypes.c_void_p(base + off), buf, n, ctypes.byref(got)) \
                    or got.value != n:
                raise OSError('ReadProcessMemory')
            return buf.raw

        def running(self):
            code = W.DWORD()
            return bool(k32.GetExitCodeProcess(self.h, ctypes.byref(code))) and code.value == 259  # STILL_ACTIVE

        def close(self):
            k32.CloseHandle(self.h)

    MEM_COMMIT, MEM_MAPPED = 0x1000, 0x40000
    for pid in pids:
        h = k32.OpenProcess(0x0400 | 0x0010, False, pid)      # QUERY_INFORMATION | VM_READ
        if not h:
            continue
        regions, addr, mbi = [], 0, MBI()
        while k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi)):
            base, size = mbi.BaseAddress or 0, mbi.RegionSize
            if mbi.State == MEM_COMMIT and mbi.Type == MEM_MAPPED and size in (MEM1_REGION, MEM2_SIZE):
                regions.append((base, size))
            addr = base + size
            if addr >= 1 << 48:
                break
        m = WinMem(h, None, None)
        mem2 = [b for b, s in regions if s == MEM2_SIZE]
        # first the MEM1 views that have their MEM2 at the expected distance
        for base in sorted((b for b, s in regions if s == MEM1_REGION), key=lambda b: b + 0x10000000 not in mem2):
            m.base[1] = base
            try:
                gid = m._raw(1, 0, 6)
            except OSError:
                continue
            if gid in GAMES:
                m.game, m.region = gid, GAMES[gid]
                _pick_mem2(m, base, mem2)
                break
        else:
            k32.CloseHandle(h)
            continue
        yield m                        # the handle now belongs to m


# ---------------------------------------------------------------- macOS

def _mac_all():
    import ctypes, subprocess
    libc = ctypes.CDLL('/usr/lib/libSystem.dylib')
    try:
        out = subprocess.run(['ps', '-axo', 'pid=,comm='], capture_output=True, text=True, timeout=3).stdout
    except Exception:
        return
    pids = [int(l.split(None, 1)[0]) for l in out.splitlines()
            if len(l.split(None, 1)) == 2 and 'dolphin' in l.split(None, 1)[1].lower()]
    if not pids:
        return
    try:
        me = ctypes.c_uint.in_dll(libc, 'mach_task_self_').value     # mach_task_self() is a macro
    except ValueError:
        me = libc.mach_task_self()
    kr_t, task_t = ctypes.c_int, ctypes.c_uint
    libc.mach_vm_read_overwrite.argtypes = [task_t, ctypes.c_uint64, ctypes.c_uint64, ctypes.c_void_p,
                                            ctypes.POINTER(ctypes.c_uint64)]
    libc.mach_vm_region.argtypes = [task_t, ctypes.POINTER(ctypes.c_uint64), ctypes.POINTER(ctypes.c_uint64),
                                    ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32),
                                    ctypes.POINTER(ctypes.c_uint32)]

    class MacMem(Mem):
        how = 'mach'

        def __init__(self, task, pid):
            self.task, self.pid, self.base = task, pid, {1: None, 2: None}

        def running(self):
            try:
                os.kill(self.pid, 0)
                return True
            except PermissionError:
                return True
            except OSError:
                return False

        def _raw(self, where, off, n):
            base = self.base[where]
            if base is None:
                raise ValueError('MEM2')
            buf = ctypes.create_string_buffer(n)
            got = ctypes.c_uint64()
            if libc.mach_vm_read_overwrite(self.task, base + off, n, buf, ctypes.byref(got)) != 0:
                raise OSError('mach_vm_read')
            return buf.raw

    denied, found = False, 0
    for pid in pids:
        task = task_t()
        if libc.task_for_pid(me, pid, ctypes.byref(task)) != 0:
            denied = True
            continue
        regions, addr = [], ctypes.c_uint64(0)
        size = ctypes.c_uint64(0)
        info = (ctypes.c_int * 16)()
        while True:
            cnt, obj = ctypes.c_uint32(9), ctypes.c_uint32(0)
            if libc.mach_vm_region(task.value, ctypes.byref(addr), ctypes.byref(size), 9, info, ctypes.byref(cnt),
                                   ctypes.byref(obj)) != 0:
                break
            if size.value >= MEM1_SIZE:
                regions.append((addr.value, size.value))
            addr.value += size.value
        m = MacMem(task.value, pid)
        for base, sz in regions:
            m.base[1] = base
            try:
                gid = m._raw(1, 0, 6)
            except OSError:
                continue
            if gid in GAMES:
                m.game, m.region = gid, GAMES[gid]
                _pick_mem2(m, base, [base + 0x10000000] + [b for b, s in regions if s >= MEM2_SIZE and b != base])
                found += 1
                yield m
                break
    if denied and not found:
        raise PermissionError('task_for_pid')


def _frame(m):
    try:
        return m.u32(FRAME[m.region])
    except Exception:
        return None


def attach():
    """Dolphin running MH Tri -> Mem; otherwise None. PermissionError if the system denies access (macOS).

    With several Dolphins running the game, the one whose frame counter advances wins (a paused or frozen
    one is only used if none is moving).
    """
    if os.name == 'nt':
        found = list(_win_all())
    elif sys.platform == 'darwin':
        found = list(_mac_all())
    else:
        found = list(_linux_all())
    if len(found) <= 1:
        return found[0] if found else None
    before = [_frame(m) for m in found]
    time.sleep(0.2)                    # 6 game cycles
    pick = next((m for m, f in zip(found, before) if f is not None and _frame(m) != f), found[0])
    for m in found:
        if m is not pick:
            m.close()
    return pick


if __name__ == '__main__':
    m = attach()
    if not m:
        sys.exit('Dolphin con Monster Hunter Tri non trovato')
    print(m.game, m.region, m.how)
