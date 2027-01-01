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


def session(i, created=1000, **extra):
    return {"id": i, "created_at": created, "runner_id": "r-" + i, **extra}


class Watch(unittest.TestCase):
    def setUp(self):
        self.listed, self.online, self.opened, self.closed = [], set(), [], []
        ro.sessions = lambda url: list(self.listed)
        ro.runner_online = lambda url, s: s["id"] in self.online
        ro.title = lambda url, s: s["id"]
        ro.open_tab = lambda i, label: self.opened.append(i) or {"session": "s", "block": i}
        ro.close_tab = lambda tab: self.closed.append(tab["block"])
        self.gone = False
        ro.tab_open = lambda tab: not self.gone
        ro.get = self.missing
        if os.path.exists(ro.OFF_FILE):
            os.unlink(ro.OFF_FILE)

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

    def test_a_session_that_comes_back_gets_its_tab_back(self):
        for away in (1, ro.OFFLINE_POLLS + 1):
            self.opened = []
            state = self.opened_a()
            self.online, self.gone = set(), True
            state = self.polls(state, away)
            self.online = {"a"}
            state = self.polls(state, ro.SLOW)
            self.assertEqual(self.opened, ["a", "a"], away)
            self.gone = False

    def test_a_runner_replaced_between_polls_counts_as_coming_back(self):
        state = self.opened_a()
        self.listed[0]["runner_id"], self.gone = "another", True
        self.poll(state)
        self.assertEqual(self.opened, ["a", "a"])

    def test_a_tab_the_user_closed_stays_closed(self):
        state = self.opened_a()
        self.gone = True
        state = self.polls(state, ro.SLOW)
        self.online = set()
        state = self.polls(state, 2)
        self.online = {"a"}
        self.polls(state, 2)
        self.assertEqual(self.opened, ["a"])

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
