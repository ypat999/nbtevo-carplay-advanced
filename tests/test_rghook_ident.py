"""rghook's IdentificationInformation expansion bounds and StartRouteGuidance injection state (host build).

The QNX packet length is 16 bit but the temporary patched message is only 8 KB. A message that does not fit must go out unchanged,
not overwrite mm-ipod's buffers. A failed injection must not advance delta / last_out_seq or suppress its retry.
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HARNESS = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define read rg_read_hook
#define write rg_write_hook
#include "rghook.c"
#undef read
#undef write
extern long write(int, const void *, unsigned long);
static long real_write(int fd, const void *p, size_t n) { return write(fd, p, n); }
static unsigned char sent[128];
static unsigned sent_n;
static long partial_write(int fd, const void *p, size_t n) {
  (void)fd;
  static int first = 1;
  if (first) {
    first = 0;
    memcpy(sent, p, 5);
    sent_n = 5;
    return 5;
  }
  return -1;  /* the rest stays stalled */
}
static long sink_write(int fd, const void *p, size_t n) {
  (void)fd;
  if (sent_n + n > sizeof sent) return -1;
  memcpy(sent + sent_n, p, n);
  sent_n += (unsigned)n;
  return (long)n;
}
static int test_open(const char *p, int f, ...) { return -1; }
int main(int argc, char **argv) {
  r_open = test_open; r_close = 0; r_unlink = 0; r_write = real_write; inited = 1; logfd = -1;
  if (!strcmp(argv[1], "patch")) {
    unsigned n = (unsigned)strtoul(argv[2], 0, 10), cap = (unsigned)strtoul(argv[3], 0, 10);
    static unsigned char msg[70000], out[9000];
    msg[0] = 0x40; msg[1] = 0x40;
    msg[2] = (unsigned char)(n >> 8); msg[3] = (unsigned char)n;
    msg[4] = 0x1d; msg[5] = 0x01;
    for (unsigned i = 6; i + 4 <= n;) {
      unsigned ln = n - i;
      if (ln > 100) ln = 100;
      if (n == 103 && i == 6) ln = 100;  /* 6..106, then three trailing bytes */
      msg[i] = (unsigned char)(ln >> 8); msg[i + 1] = (unsigned char)ln;
      msg[i + 2] = 0x7f; msg[i + 3] = 0xff;
      for (unsigned j = 4; j < ln; j++) msg[i + j] = (unsigned char)(i + j);
      i += ln;
    }
    unsigned got = patch_ident(msg, n, out, cap);
    printf("PATCH %u\n", got);
    if (got) printf("LEN %u\n", (unsigned)(out[2] << 8 | out[3]));
    return 0;
  }
  transport_fd = 7; ctl_sess = 1; last_out_seq = 40; delta = 2; injected = 0;
  r_write = partial_write;
  inject_start();
  printf("FAIL injected=%d seq=%u delta=%u written=%u\n", injected, last_out_seq, delta, sent_n);
  r_write = sink_write;
  inject_start();
  printf("OK injected=%d seq=%u delta=%u bytes=%u\n", injected, last_out_seq, delta, sent_n);
  return 0;
}
'''


class RgHookIdent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc = shutil.which('clang') or shutil.which('gcc')
        if not cc:
            raise unittest.SkipTest('no C compiler')
        cls.tmp = tempfile.TemporaryDirectory(prefix='rghook-ident-')
        d = Path(cls.tmp.name)
        (d / 'h.c').write_text(HARNESS)
        cls.exe = d / 'h'
        subprocess.run([cc, '-w', '-I', str(ROOT / 'src'), '-o', str(cls.exe), str(d / 'h.c')], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_h(self, *args):
        r = subprocess.run([str(self.exe), *args], capture_output=True, text=True, timeout=20)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.splitlines()

    def test_large_identification_is_not_expanded_past_capacity(self):
        # Many 100-byte unknown TLVs; each is copied unchanged and a component is appended. 8100+ bytes cannot fit mb[8192].
        for n, cap, want in ((600, 8192, 672), (8100, 8192, 0), (9000, 8192, 0), (600, 600, 0), (600, 671, 0)):
            out = self.run_h('patch', str(n), str(cap))
            self.assertEqual(out[0], 'PATCH %d' % want, (n, cap, out))
            if want:
                self.assertEqual(out[1], 'LEN %d' % want)

    def test_malformed_trailing_tlv_is_unchanged(self):
        # A 100-byte TLV followed by three trailing bytes: the old loop stopped at i+4>n and silently dropped the tail.
        n = 103
        out = self.run_h('patch', str(n), '8192')
        self.assertEqual(out, ['PATCH 0'])

    def test_failed_injection_does_not_advance_or_block_retry(self):
        out = self.run_h('inject')
        self.assertEqual(out[0], 'FAIL injected=0 seq=40 delta=2 written=5')
        self.assertEqual(out[1], 'OK injected=1 seq=41 delta=3 bytes=34')


if __name__ == '__main__':
    unittest.main()
