"""The real USB namespace in src/cpm.cpp: request generation, run/ok/fail parsing, mm-ipod takeover and HMI fallback.

The test compiles the exact namespace text (no second implementation) with host file I/O. Polling sleeps and thread creation are
seam-bound so an operation runs immediately instead of waiting for the HMI's 2-3 minute deadlines.
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CPM = ROOT / 'src/cpm.cpp'
CXX = shutil.which('g++') or shutil.which('c++')


@unittest.skipUnless(CXX, 'no host C++ compiler')
class CpmUsbStateMachine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='cpm-usb-'))
        src = CPM.read_text()
        match = re.search(r'namespace usb \{.*?\n\}\s*// namespace usb', src, re.S)
        if not match:
            raise AssertionError('USB namespace not found in cpm.cpp')
        namespace = match.group(0)
        # Only OS boundaries are substituted; result parsing, request generation and control flow remain production code.
        namespace = namespace.replace('"/dev/shmem/carplaymenu-usbreq"', 'req_path()')
        namespace = namespace.replace('"/dev/shmem/carplaymenu-usb.result"', 'result_path()')
        namespace = namespace.replace('unlink(kReq)', 'test_unlink(kReq)')
        namespace = namespace.replace('int pid = flagGet(kScript) ? spawnl(', 'int pid = flagGet(kScript) ? test_spawn(')
        namespace = re.sub(r'pthread_create\(&t, 0, thread, \(void \*\)\(long\)kind\)',
                           'test_create_thread(thread, (void *)(long)kind)', namespace)
        namespace = namespace.replace('pthread_detach(t);', '')
        harness = r'''
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <string>
#include <unistd.h>

#define usleep cpm_test_usleep

static std::string dir = std::getenv("CPM_USB_TEST_DIR") ? std::getenv("CPM_USB_TEST_DIR") : "";
static int spawns;
static int creates;
static unsigned fake_ms = 5000;
static bool script_present = true;
static bool request_taken;
static bool spawn_writes_result;
static bool defer_thread;
typedef void *(*ThreadFn)(void *);
static ThreadFn pending_fn;
static void *pending_arg;

namespace bmw {
class Parcel;
class PluginApp {
 public:
  int successes = 0;
  unsigned model = 0;
  void updateModel(unsigned m, bool on) { if (on) { successes++; model = m; } }
};
}
static bmw::PluginApp app;
static bmw::PluginApp *g_app = &app;

static const char *req_path() { static std::string p = dir + "/req"; return p.c_str(); }
static const char *result_path() { static std::string p = dir + "/result"; return p.c_str(); }
static int cpm_test_usleep(unsigned long) { return 0; }
static bool flagGet(const char *) { return script_present; }
static void logLine(const char *s) { std::fprintf(stderr, "%s\n", s); }
static int test_unlink(const char *path) {
  // mm-ipod owns the request; HMI unlink loses the race and must not start another script.
  return request_taken ? -1 : ::unlink(path);
}
static void write_result(const char *state, const char *act, const char *id) {
  std::FILE *f = std::fopen(result_path(), "w");
  if (f) { std::fprintf(f, "%s %s %s detail\n", state, act, id); std::fclose(f); }
}
static int test_spawn(int, const char *, const char *, const char *, const char *act, const char *, const char *id, char *) {
  spawns++;
  if (spawn_writes_result) write_result("ok", act, id);
  return 4321;
}
static int test_create_thread(ThreadFn fn, void *arg) {
  creates++;
  if (defer_thread) { pending_fn = fn; pending_arg = arg; }
  else fn(arg);
  return 0;
}
namespace hud { static unsigned nowMs() { return fake_ms; } }

namespace {
''' + namespace + r'''
}

static std::string read_file(const char *path) {
  std::FILE *f = std::fopen(path, "r");
  if (!f) return "";
  char buf[512];
  size_t n = std::fread(buf, 1, sizeof buf, f);
  std::fclose(f);
  return std::string(buf, n);
}
static void reset() {
  ::unlink(req_path()); ::unlink(result_path());
  spawns = creates = app.successes = 0; app.model = 0;
  usb::g_busy = 0; usb::g_reqid = 100;
  fake_ms = 9000; script_present = true; request_taken = false; spawn_writes_result = false; defer_thread = false;
  pending_fn = 0; pending_arg = 0;
}
static int check_parse() {
  char line[180];
  write_result("run", "copy", "101");
  if (usb::result(line, sizeof line, "copy", 101) != 1) return 10;
  write_result("ok", "copy", "101");
  if (usb::result(line, sizeof line, "copy", 101) != 2) return 11;
  write_result("fail", "copy", "101");
  if (usb::result(line, sizeof line, "copy", 101) != 3) return 12;
  write_result("ok", "update", "101");
  if (usb::result(line, sizeof line, "copy", 101) != 0) return 13;
  write_result("ok", "copy", "102");
  if (usb::result(line, sizeof line, "copy", 101) != 0) return 14;
  write_result("ok", "copy", "1010");
  if (usb::result(line, sizeof line, "copy", 101) != 0) return 15;
  return 0;
}
int main(int argc, char **argv) {
  if (argc != 3) return 2;
  dir = argv[1];
  const char *scenario = argv[2];
  reset();
  if (!std::strcmp(scenario, "parse")) return check_parse();
  if (!std::strcmp(scenario, "mmipod")) {
    write_result("ok", "copy", "101");
    if (!usb::start(0)) return 20;
    if (creates != 1 || usb::g_busy != 0 || spawns != 0 || app.successes != 1 || app.model != usb::kModelCopy) return 21;
    if (read_file(req_path()) != "USB1 9000 copy 101\n") return 22;
    return 0;
  }
  if (!std::strcmp(scenario, "run-not-final")) {
    request_taken = true;
    write_result("run", "copy", "101");
    usb::start(0);
    if (spawns != 0 || app.successes != 0 || usb::g_busy != 0) return 30;
    return 0;
  }
  if (!std::strcmp(scenario, "taken-without-result")) {
    request_taken = true;
    usb::start(0);
    if (spawns != 0 || app.successes != 0 || usb::g_busy != 0) return 31;
    return 0;
  }
  if (!std::strcmp(scenario, "hmi-fallback")) {
    spawn_writes_result = true;
    usb::start(0);
    if (spawns != 1 || app.successes != 1 || app.model != usb::kModelCopy || usb::g_busy != 0) return 40;
    if (!read_file(req_path()).empty()) return 41;
    return 0;
  }
  if (!std::strcmp(scenario, "busy")) {
    defer_thread = true;
    write_result("ok", "copy", "101");
    usb::start(0);
    usb::start(0);
    if (creates != 1 || !pending_fn) return 50;
    pending_fn(pending_arg);
    if (spawns != 0 || app.successes != 1 || usb::g_busy != 0) return 51;
    return 0;
  }
  if (!std::strcmp(scenario, "reboot-model")) {
    write_result("ok", "reboot", "101");
    usb::start(2);
    if (app.successes != 1 || app.model != usb::kModelReboot) return 60;
    return 0;
  }
  return 2;
}
'''
        source = cls.tmp / 'usb_test.cpp'
        source.write_text(harness)
        proc = subprocess.run([CXX, '-std=c++17', '-Wall', '-Wextra', '-Wno-unused-function', '-pthread',
                               str(source), '-o', str(cls.tmp / 'usb_test')], capture_output=True, text=True)
        if proc.returncode:
            raise AssertionError(proc.stdout + proc.stderr)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_scenario(self, scenario):
        env = dict(os.environ, CPM_USB_TEST_DIR=str(self.tmp))
        proc = subprocess.run([str(self.tmp / 'usb_test'), str(self.tmp), scenario], env=env,
                              capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, f'{scenario}:\n{proc.stdout}\n{proc.stderr}')

    def test_result_protocol(self):
        self.run_scenario('parse')

    def test_mmipod_result_and_request(self):
        self.run_scenario('mmipod')

    def test_run_is_not_success(self):
        self.run_scenario('run-not-final')

    def test_mmipod_taken_without_run_does_not_start_second_script(self):
        self.run_scenario('taken-without-result')

    def test_hmi_fallback_after_successful_unlink(self):
        self.run_scenario('hmi-fallback')

    def test_busy_action_is_ignored(self):
        self.run_scenario('busy')

    def test_reboot_success_model(self):
        self.run_scenario('reboot-model')


if __name__ == '__main__':
    unittest.main()
