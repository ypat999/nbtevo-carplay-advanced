"""USB request handling in src/rghook.c (host build).

"USB1 <ms> copy|update|reboot" is accepted for ten seconds with the same wrapping-millisecond parsing as the restart request.
The watcher reads the common request file, and only a successful unlink winner may spawn usb.sh.  dlopen/dlsym are renamed while
compiling the included source so the test can supply spawnl without changing production logic or linking QNX libc.
"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HARNESS = r'''
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define read rg_read_hook
#define write rg_write_hook
#define dlopen usb_test_dlopen
#define dlsym usb_test_dlsym
#include "rghook.c"
#undef read
#undef write
#undef dlopen
#undef dlsym

static char request[80], opened[160], unlinked[160];
static int request_len = -1, unlink_result;
static int reads, closes, unlinks;
static u32 now_ms = 5200;

static int test_clock(int id, struct rg_ts *t) {
  (void)id;
  t->sec = now_ms / 1000;
  t->nsec = (long)(now_ms % 1000) * 1000000;
  return 0;
}
static int test_open(const char *path, int flags, ...) {
  (void)flags;
  snprintf(opened, sizeof opened, "%s", path);
  return request_len < 0 ? -1 : 73;
}
static long test_read(int fd, void *buf, size_t cap) {
  (void)fd;
  if (request_len < 0) return -1;
  long n = request_len;
  if ((unsigned long)n > cap) n = (long)cap;
  memcpy(buf, request, (unsigned long)n);
  reads++;
  return n;
}
static int test_close(int fd) {
  (void)fd;
  closes++;
  return 0;
}
static int test_unlink(const char *path) {
  unlinks++;
  snprintf(unlinked, sizeof unlinked, "%s", path);
  if (unlink_result == 0) request_len = -1;  /* the real file disappears for the next poll */
  return unlink_result;
}

static int spawns, spawn_mode, spawn_end_null;
static char spawn_bin[32], spawn_argv0[32], spawn_script[160], spawn_act[16], spawn_tag[16], spawn_reqid[16];
static int fake_spawn(int mode, const char *path, const char *arg0, ...) {
  spawns++;
  spawn_mode = mode;
  snprintf(spawn_bin, sizeof spawn_bin, "%s", path);
  snprintf(spawn_argv0, sizeof spawn_argv0, "%s", arg0);
  va_list ap;
  va_start(ap, arg0);
  const char *script = va_arg(ap, const char *);
  const char *act = va_arg(ap, const char *);
  const char *tag = va_arg(ap, const char *);
  const char *reqid = va_arg(ap, const char *);
  const char *end = va_arg(ap, const char *);
  snprintf(spawn_script, sizeof spawn_script, "%s", script);
  snprintf(spawn_act, sizeof spawn_act, "%s", act);
  snprintf(spawn_tag, sizeof spawn_tag, "%s", tag);
  snprintf(spawn_reqid, sizeof spawn_reqid, "%s", reqid);
  spawn_end_null = end == 0;
  va_end(ap);
  return 42;
}
void *usb_test_dlopen(const char *name, int mode) {
  (void)name; (void)mode;
  return (void *)1;
}
void *usb_test_dlsym(void *h, const char *name) {
  (void)h;
  if (!strcmp(name, "spawnl")) {
    union { int (*fn)(int, const char *, const char *, ...); void *obj; } u;
    u.fn = fake_spawn;
    return u.obj;
  }
  return 0;
}
static void setup(void) {
  r_open = test_open;
  r_read = test_read;
  r_close = test_close;
  r_unlink = test_unlink;
  r_clock = test_clock;
  r_write = 0;
  inited = 1;
  logfd = -1;
  now_ms = 5200;
  unlink_result = 0;
  request_len = -1;
}
int main(int argc, char **argv) {
  if (argc > 1 && !strcmp(argv[1], "due")) {
    struct { const char *text; u32 now; unsigned cap; } cases[] = {
      {"USB1 5000 copy\n", 5200, 8},
      {"USB1 5000 update", 5200, 8},
      {"USB1 5000 reboot\n", 5200, 8},
      {"USB1 5000 copy", 14999, 8},       /* 9999 ms old */
      {"USB1 5000 copy", 15000, 8},       /* exactly 10 s old */
      {"USB1 5000 copy", 4999, 8},        /* in the future */
      {"USB1 5000 copy", 5000, 8},        /* age zero */
      {"CPR1 5000\n", 5200, 8},
      {"USB2 5000 copy\n", 5200, 8},
      {"USB1 copy", 5200, 8},
      {"USB1 5000 ", 5200, 8},
      {"USB1 5000 rm\n", 5200, 8},
      {"USB1 5000 copyx", 5200, 8},
      {"USB1 5000 copy \n", 5200, 8},
      {"USB1 50x0 copy", 5200, 8},
      {"USB1  5000 copy", 5200, 8},
      {"USB1 12345678901 copy", 5200, 8},
      {"USB1 5000 COPY", 5200, 8},
      {"USB1 4294967000 update", 200, 8}, /* u32-ms wrap */
      {0, 5200, 8},
      {"USB1 5000 copy", 5200, 7},        /* update/reboot need cap >= 8 too */
    };
    char act[16];
    for (unsigned i = 0; i < sizeof cases / sizeof cases[0]; i++) {
      memset(act, 'x', sizeof act);
      int due = rg_usb_due(cases[i].text, cases[i].now, act, cases[i].cap, 0);
      printf("%d:%s%s", due, due ? act : "-", i + 1 == sizeof cases / sizeof cases[0] ? "\n" : ",");
    }
    return 0;
  }
  setup();
  if (argc > 2 && strcmp(argv[2], "missing")) {
    snprintf(request, sizeof request, "%s", argv[2]);
    request_len = (int)strlen(request);
  }
  if (argc > 3 && !strcmp(argv[3], "fail")) unlink_result = -1;
  if (argc > 5) now_ms = (u32)strtoul(argv[5], 0, 10);
  usb_watch_step();
  if (argc > 4 && !strcmp(argv[4], "twice")) usb_watch_step();
  printf("result open=%s read=%d close=%d unlink_path=%s unlink=%d spawn=%d\n",
         opened, reads, closes, unlinked, unlinks, spawns);
  if (spawns)
    printf("spawn mode=%d bin=%s argv0=%s script=%s act=%s tag=%s reqid=%s end_null=%d\n",
           spawn_mode, spawn_bin, spawn_argv0, spawn_script, spawn_act, spawn_tag, spawn_reqid, spawn_end_null);
  return 0;
}
'''


class RgHookUsb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc = shutil.which('clang') or shutil.which('gcc')
        if not cc:
            raise unittest.SkipTest('no C compiler')
        cls.tmp = tempfile.TemporaryDirectory(prefix='rghook-usb-')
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

    @staticmethod
    def fields(line):
        return dict(tok.split('=', 1) for tok in line.split()[1:])

    def test_due_fresh_stale_malformed_actions_and_capacity(self):
        out = self.run_h('due')
        self.assertEqual(out, [
            '1:copy,1:update,1:reboot,1:copy,0:-,0:-,1:copy,0:-,0:-,0:-,0:-,0:-,0:-,0:-,0:-,0:-,0:-,0:-,1:update,0:-,0:-'
        ])

    def test_unlink_failure_does_not_spawn(self):
        lines = self.run_h('step', 'USB1 5000 update\n', 'fail')
        f = self.fields(lines[0])
        self.assertEqual(f['open'], '/dev/shmem/carplaymenu-usbreq')
        self.assertEqual(f['read'], '1')
        self.assertEqual(f['close'], '1')
        self.assertEqual(f['unlink_path'], '/dev/shmem/carplaymenu-usbreq')
        self.assertEqual(f['unlink'], '1')
        self.assertEqual(f['spawn'], '0')
        self.assertEqual(len(lines), 1)

    def test_successful_unlink_spawns_expected_argv_once(self):
        for act in ('copy', 'update', 'reboot'):
            with self.subTest(act=act):
                lines = self.run_h('step', 'USB1 5000 %s 42\n' % act, 'ok', 'twice')
                result = self.fields(lines[0])
                self.assertEqual(result['unlink'], '1')
                self.assertEqual(result['spawn'], '1')
                self.assertEqual(result['read'], '1')  # the second poll finds the fake file removed
                spawn = self.fields(lines[1])
                self.assertEqual(spawn, {
                    'mode': '3', 'bin': '/bin/ksh', 'argv0': 'ksh',
                    'script': '/var/opt/hmi/data/rw/Plugins/CarPlayMenu/usb.sh',
                    'act': act, 'tag': 'mm-ipod', 'reqid': '42', 'end_null': '1',
                })

    def test_missing_stale_future_and_malformed_requests_are_not_taken(self):
        cases = [
            ('missing', '5200'),
            ('USB1 1000 copy\n', '12000'),   # 11 s old
            ('USB1 1000 copy\n', '11000'),   # exactly 10 s old
            ('USB1 5000 copy\n', '4999'),    # in the future
            ('USB1 5000 rm\n', '5200'),
            ('USB1 copy\n', '5200'),
            ('USB1 5000 copyx', '5200'),
        ]
        for request, now in cases:
            with self.subTest(request=request, now=now):
                f = self.fields(self.run_h('step', request, 'ok', 'once', now)[0])
                self.assertEqual(f['unlink'], '0', f)
                self.assertEqual(f['spawn'], '0', f)
                if request != 'missing':
                    self.assertEqual(f['read'], '1', f)
                else:
                    self.assertEqual(f['read'], '0', f)

    def test_watch_calls_usb_step_after_each_300ms_sleep(self):
        s = (ROOT / 'src' / 'rghook.c').read_text()
        start = s.index('static void *restart_watch(void *a) {')
        body = s[start:s.index('\n}\n', start)]
        self.assertIn('sl(300000);', body)
        self.assertIn('usb_watch_step();', body)
        self.assertLess(body.index('sl(300000);'), body.index('usb_watch_step();'))


if __name__ == '__main__':
    unittest.main()
