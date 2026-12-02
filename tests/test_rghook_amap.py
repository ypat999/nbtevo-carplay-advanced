"""The RGD probe in src/rghook.c (tools/amap): what it captures, what rg_exp makes it send.

Built for this computer with gcc (no QNX needed). A crafted 0x1D01 is written through the hooked write(); the link bytes that
then leave for the phone are read back from the other end of the socket pair, so the declaration variants can be compared
byte for byte. Incoming 0x1D02 / 0xAA05 / 0x5201 go through the hooked read() as on a real link.
"""
import os
import shutil
import socket
import struct
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

HARNESS = r'''
#define read rg_read_hook
#define write rg_write_hook
#include "rghook.c"
#undef read
#undef write
extern int open(const char *, int, ...); extern int close(int); extern long write(int, const void *, unsigned long);
extern long read(int, void *, unsigned long); extern int unlink(const char *); extern int rename(const char *, const char *);
extern int printf(const char *, ...); extern long strtol(const char *, char **, int); extern int fflush(void *);
extern void *stdout;
static int h_open(const char *p, int f, ...) {
  /* QNX flags as rghook.c passes them (1 write, 0x100 create, 0x200 trunc) -> Linux */
  if (!f) return open(p, 0);
  return open(p, 1 | 0x40 | ((f & 0x200) ? 0x200 : 0), 0644);
}
static long h_write(int fd, const void *b, size_t n) { return write(fd, b, n); }
static long h_read(int fd, void *b, size_t n) { return read(fd, b, n); }
static int hexval(int c) { return c <= '9' ? c - '0' : (c | 32) - 'a' + 10; }
int main(int argc, char **argv) {   /* transport fd, read size, control session, [packet hex to write through the hook] */
  r_open = h_open; r_write = (long (*)(int, const void *, size_t))h_write; r_read = (long (*)(int, void *, size_t))h_read;
  r_close = close; r_unlink = unlink; inited = 1; logfd = -1;
  transport_fd = (int)strtol(argv[1], 0, 10);
  unsigned n = (unsigned)strtol(argv[2], 0, 10);
  ctl_sess = (int)strtol(argv[3], 0, 10);
  if (argc > 4 && argv[4][0]) {
    static unsigned char w[8192];
    unsigned m = 0;
    for (const char *q = argv[4]; q[0] && q[1]; q += 2) w[m++] = (unsigned char)(hexval(q[0]) << 4 | hexval(q[1]));
    printf("WROTE %ld\n", rg_write_hook(transport_fd, w, m));
    fflush(stdout);
  }
  static unsigned char b[70000];
  for (;;) {
    long r = rg_read_hook(transport_fd, b, n);
    if (r <= 0) break;
    for (long i = 0; i < r; i++) printf("%02x", b[i]);
    printf("\n");
    fflush(stdout);
  }
  printf("END %u\n", held_len);
  return 0;
}
'''


def cks(b):
    return (0x100 - (sum(b) & 0xff)) & 0xff


def packet(seq, ack, sess, payload=b'', ctl=0x40):
    ln = 9 + (len(payload) + 1 if payload else 0)
    h = bytes([0xff, 0x5a]) + struct.pack('>H', ln) + bytes([ctl, seq & 0xff, ack & 0xff, sess])
    h += bytes([cks(h)])
    return h + (payload + bytes([cks(payload)]) if payload else b'')


def control(mid, params=b''):
    return b'\x40\x40' + struct.pack('>HH', 6 + len(params), mid) + params


def tlv(pid, v):
    return struct.pack('>HH', len(v) + 4, pid) + v


SESS = 1


class RgHookAmap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc = shutil.which('gcc') or shutil.which('clang')
        if not cc:
            raise unittest.SkipTest('no C compiler')
        cls.tmp = tempfile.TemporaryDirectory(prefix='rghook-amap-')
        d = Path(cls.tmp.name)
        (d / 'h.c').write_text(HARNESS)
        cls.exe = d / 'h'
        subprocess.run([cc, '-w', '-I', str(ROOT / 'src'), '-o', str(cls.exe), str(d / 'h.c')], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.dir = Path(self.tmp.name) / self._testMethodName
        self.dir.mkdir()
        (self.dir / 'cfg').mkdir()
        self.cap = self.dir / 'cap.log'

    def switch(self, name, value='1'):
        (self.dir / 'cfg' / name).write_text(str(value) + '\n')

    def run_hook(self, wire, write_hex='', feed_pause=0.01):
        a, b = socket.socketpair()
        env = dict(os.environ, RGHOOK_CFG=str(self.dir / 'cfg'), RGHOOK_CAPTURE=str(self.cap),
                   RGHOOK_PPS=str(self.dir / 'pps'), RGHOOK_LOG=str(self.dir / 'log'))
        args = [str(self.exe), str(a.fileno()), '65536', str(SESS)]
        if write_hex:
            args.append(write_hex)
        p = subprocess.Popen(args, stdout=subprocess.PIPE, text=True, pass_fds=[a.fileno()], env=env)
        a.close()
        if wire:
            b.sendall(wire)
            time.sleep(feed_pause)
        else:
            time.sleep(feed_pause)
        b.shutdown(socket.SHUT_WR)
        out, _ = p.communicate(timeout=30)
        b.close()
        return out

    def capture_lines(self):
        if not self.cap.exists():
            return []
        return self.cap.read_text(errors='replace').splitlines()

    def test_capture_and_resend(self):
        self.switch('rg_capture')
        self.switch('rg_exp', '1')
        wire = b''
        wire += packet(1, 0, SESS, control(0x1D02))
        wire += packet(2, 0, SESS, control(0xAA05))
        sup0 = tlv(19, '高德地图'.encode()) + tlv(20, b'\x00')
        wire += packet(3, 0, SESS, control(0x5201, tlv(1, b'\x01') + sup0))
        self.run_hook(wire)
        lines = self.capture_lines()
        self.assertTrue(any(l.startswith('T') and ' INRG 5201 ' in l for l in lines), lines)
        self.assertTrue(any(' NOTE SRC "高德地图" supports=0 ' in l for l in lines), lines)
        self.assertTrue(any(' OUTRG 5200 ' in l for l in lines), lines)
        self.assertTrue(any('RESEND StartRouteGuidanceUpdates' in l for l in lines), lines)
        pps = (self.dir / 'pps').read_text(errors='replace')
        self.assertIn('source::高德地图', pps)
        self.assertIn('source_supports_rgd:n:0', pps)

    def test_declaration_variants(self):
        self.switch('rg_capture')
        params = tlv(6, b'\x52\x00\x52\x03') + tlv(7, b'\x52\x01')
        ident = packet(9, 0, SESS, control(0x1D01, params))
        for exp, name, man, lcap in (('2', 'Head-Up Display', 10, 8), ('4', 'Head-Up Display', 6, 0),
                                     ('64', 'HUD', 6, 6)):
            self.switch('rg_exp', exp)
            self.run_hook(b'', ident.hex(), feed_pause=0.2)
            lines = self.capture_lines()
            patched = [l for l in lines if ' IDPATCH 1d01 ' in l]
            self.assertTrue(patched, (exp, lines))
            hexs = patched[-1].split()[-1]
            raw = bytes.fromhex(hexs)
            # the control message header is 6 bytes (40 40 len id), then the TLVs; the 0x001E component: id 30,
            # then 0 component, 1 name, 2..5 max lengths, 6 maneuvers, 7/8 lanes
            i = 6
            comp = None
            while i + 4 <= len(raw):
                ln, pid = struct.unpack('>HH', raw[i:i + 4])
                if ln < 4 or i + ln > len(raw):
                    break
                if pid == 30:
                    comp = raw[i + 4:i + ln]
                i += ln
            self.assertIsNotNone(comp, (exp, hexs))
            subs = {}
            j = 0
            while j + 4 <= len(comp):
                ln, pid = struct.unpack('>HH', comp[j:j + 4])
                subs[pid] = comp[j + 4:j + ln]
                j += ln
            self.assertIn(name.encode(), subs[1], (exp, subs))
            self.assertEqual(struct.unpack('>H', subs[6])[0], man, exp)
            self.assertEqual(struct.unpack('>H', subs[8])[0], lcap, exp)
            self.cap.unlink()


if __name__ == '__main__':
    unittest.main()
