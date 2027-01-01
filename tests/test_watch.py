"""The watcher's decisions, with the server and Rex faked. python3 tests/test_watch.py"""
import atexit
import importlib.machinery
import importlib.util
import json
import os
import shutil
import tempfile
import time
import unittest

os.environ["XDG_STATE_HOME"] = scratch = tempfile.mkdtemp(dir=os.path.expanduser("~/.cache"), prefix="rex-omnigent-test-")
atexit.register(shutil.rmtree, scratch, ignore_errors=True)
path = os.path.join(os.path.dirname(__file__), "..", "bin", "rex-omnigent")
loader = importlib.machinery.SourceFileLoader("ro", path)
ro = importlib.util.module_from_spec(importlib.util.spec_from_loader("ro", loader))
loader.exec_module(ro)
JOIN = ro.join


def session(i, created=1000, **extra):
    return {"id": i, "created_at": created, "runner_id": "r-" + i, **extra}


class Watch(unittest.TestCase):
    def setUp(self):
        self.listed, self.online, self.opened, self.closed = [], set(), [], []
        ro.sessions = lambda url: list(self.listed)
        ro.runner_online = lambda url, s: s["id"] in self.online
        ro.title = lambda url, s: s["id"]
        ro.open_tab = self.open
        ro.close_tab = self.close
        self.gone, self.shut = False, set()
        ro.tab_open = lambda tab: not self.gone and tab["block"] not in self.shut
        shutil.rmtree(f"{ro.STATE_DIR}/lost", ignore_errors=True)
        ro.get = self.missing
        if os.path.exists(ro.OFF_FILE):
            os.unlink(ro.OFF_FILE)

    def open(self, i, label, instead_of=""):
        self.opened.append(i)
        self.gone = False
        self.shut.discard(i)
        return {"session": "s", "block": i}

    def close(self, tab):
        self.closed.append(tab["block"])
        self.shut.add(tab["block"])

    def missing(self, url, path):
        raise ro.Gone(path)

    def poll(self, state, now=1010):
        return ro.poll("u", state, now)

    def test_backlog_gets_no_tabs_and_a_new_session_gets_one(self):
        self.listed, self.online = [session("old")], {"old", "new"}
        state = self.poll(None)
        self.listed.append(session("new"))
        state = self.poll(self.poll(state))
        self.assertEqual(self.opened, ["new"])
        # A restarted watcher reads the same state and opens nothing again.
        self.poll(ro.load_state())
        self.assertEqual(self.opened, ["new"])

    def test_waits_for_the_runner_but_not_for_ever(self):
        state = self.poll(None)
        self.listed = [session("a"), session("b")]
        state = self.poll(state)
        self.assertEqual(self.opened, [])
        self.online = {"a"}
        state = self.poll(state)
        self.online = {"a", "b"}
        self.poll(state, now=1000 + ro.FRESH + 1)
        self.assertEqual(self.opened, ["a"])

    def test_off_opens_nothing_even_after_on(self):
        state = self.poll(None)
        ro.switch(False)
        self.listed, self.online = [session("a")], {"a"}
        state = self.poll(state)
        ro.switch(True)
        self.poll(state)
        self.assertEqual(self.opened, [])

    def test_closes_tabs_of_ended_sessions(self):
        state = self.poll(None)
        self.listed, self.online = [session("a"), session("b")], {"a", "b"}
        state = self.poll(state)
        self.listed, self.online = [session("b")], set()  # a deleted, b's runner stops
        state = self.poll(state)
        self.assertEqual(self.closed, ["a"])
        for _ in range(ro.OFFLINE_POLLS):
            state = self.poll(state)
        self.assertEqual(self.closed, ["a", "b"])
        self.assertEqual(self.opened, ["a", "b"])

    def polls(self, state, count):
        for _ in range(count):
            state = self.poll(state)
        return state

    def opened_a(self):
        self.listed = []
        state = self.poll(None)
        self.listed, self.online = [session("a")], {"a"}
        return self.poll(state)

    def test_a_session_that_comes_back_gets_its_tab_back_once(self):
        for away in (0, 1, ro.OFFLINE_POLLS * 3 + 1):
            self.opened = []
            state = self.opened_a()
            self.online = set()
            ro.mark_lost("a")
            state = self.polls(state, away)
            self.online = {"a"}
            self.polls(state, ro.SLOW * 2)
            self.assertEqual(self.opened, ["a", "a"], away)

    def test_a_viewer_still_waiting_is_closed_and_comes_back(self):
        state = self.opened_a()
        self.online = set()
        state = self.polls(state, ro.OFFLINE_POLLS)
        self.assertEqual(self.closed, ["a"])
        self.online = {"a"}
        self.polls(state, ro.SLOW)
        self.assertEqual(self.opened, ["a", "a"])

    def test_a_tab_the_user_closed_stays_closed(self):
        state = self.opened_a()
        self.gone = True
        for away in (2, ro.OFFLINE_POLLS + 1):
            self.online = set()
            state = self.polls(state, away)
            self.online = {"a"}
            state = self.polls(state, ro.SLOW)
        self.assertEqual(self.opened, ["a"])

    def test_one_failing_session_does_not_reopen_another_twice(self):
        state = self.opened_a()
        self.listed.append(session("b"))
        self.online = {"a", "b"}
        state = self.poll(state)
        ro.mark_lost("a")

        def online(url, s):
            if s["id"] == "b":
                raise OSError("500")
            return True
        ro.runner_online = online
        for _ in range(3):
            with self.assertRaises(OSError):
                self.poll(ro.load_state())
        self.assertEqual(self.opened, ["a", "b", "a"])

    def view(self, before, after):
        """What a tab notes when its session reads `before`, then `after` once omni exits."""
        reads = [before, after]
        ro.server_url = lambda: "u"

        def get(url, path):
            s = reads.pop(0)
            if isinstance(s, Exception):
                raise s
            return s
        ro.get, ro.join = get, lambda url, s: s["runner_id"]
        ro.runner_online = lambda url, s: s["on"]
        ro.view("a")
        return os.path.exists(ro.lost_file("a"))

    def test_a_tab_tells_a_lost_session_from_the_user_leaving(self):
        up = {**session("a"), "on": True}
        self.assertFalse(self.view(up, up))
        self.assertTrue(self.view(up, {**up, "on": False}))
        ro.clear_lost("a")
        self.assertTrue(self.view(up, {**up, "runner_id": "another"}))
        ro.clear_lost("a")
        self.assertTrue(self.view(up, ro.urllib.error.URLError("refused")))
        ro.clear_lost("a")
        self.assertTrue(self.view(ro.SignedOut("401"), None))
        ro.clear_lost("a")
        self.assertFalse(self.view(up, ro.Gone("a")))

    def test_an_old_tab_still_there_is_closed_before_a_new_one_opens(self):
        state = self.opened_a()
        ro.mark_lost("a")
        self.poll(state)
        self.assertEqual((self.closed, self.opened), (["a"], ["a", "a"]))

    def test_a_tab_follows_its_session_to_a_runner_that_stays(self):
        waits, runners = [], ["r2", "r2", "r3"]

        class Child:
            def __init__(self, *a, **k):
                pass

            def wait(self, timeout):
                waits.append(timeout)
                if len(waits) <= 3:
                    raise ro.subprocess.TimeoutExpired("omni", timeout)
        real = ro.subprocess.Popen, ro.signal.signal
        ro.subprocess.Popen, ro.signal.signal = Child, lambda *a: None
        try:
            ro.get = lambda url, path: {"runner_id": runners.pop(0)}
            self.assertEqual(JOIN("u", session("a")), "r2")
        finally:
            ro.subprocess.Popen, ro.signal.signal = real

    def test_sends_the_stored_login_only_while_it_holds(self):
        with tempfile.TemporaryDirectory(dir=scratch) as d:
            os.environ["OMNIGENT_DATA_DIR"] = d
            self.addCleanup(os.environ.pop, "OMNIGENT_DATA_DIR")
            self.assertIsNone(ro.login("https://x"))
            for left, token in ((60, "t"), (-60, None)):
                with open(f"{d}/auth_tokens.json", "w") as f:
                    json.dump({"https://x": {"token": "t", "expires_at": time.time() + left}}, f)
                self.assertEqual(ro.login("https://x"), token)
                self.assertIsNone(ro.login("https://y"))


if __name__ == "__main__":
    unittest.main()
