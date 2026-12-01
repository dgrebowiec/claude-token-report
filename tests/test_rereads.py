"""Re-reads: a Read of a part already in context, unless something may have changed the file."""
import datetime
import unittest
from types import SimpleNamespace

from token_report.naming import Namer
from token_report.stats import _find_rereads

T0 = datetime.datetime(2026, 11, 1, 12, 0)


def call(minute, name, **tool_input):
    return SimpleNamespace(time=T0 + datetime.timedelta(minutes=minute),
                           tools={minute: (name, tool_input)})


def rereads(*calls):
    return _find_rereads({"f": list(calls)}, {}, Namer(private=False))


class RereadsTest(unittest.TestCase):
    def test_same_file_twice_is_a_repeat(self):
        rr = rereads(call(0, "Read", file_path="/p/a.kt"), call(1, "Read", file_path="/p/a.kt"))
        self.assertEqual((rr.reads, rr.repeats), (2, 1))
        self.assertEqual(rr.files["a.kt"], 1)
        self.assertEqual(rr.repeat_ids, {1})  # the tool id of the second Read

    def test_edit_in_between_is_not(self):
        rr = rereads(call(0, "Read", file_path="/p/a.kt"), call(1, "Edit", file_path="/p/a.kt"),
                     call(2, "Read", file_path="/p/a.kt"))
        self.assertEqual(rr.repeats, 0)

    def test_bash_naming_the_file_in_between_is_not(self):
        rr = rereads(call(0, "Read", file_path="/tmp/shot.txt"),
                     call(1, "Bash", command="adb exec-out screencap > /tmp/shot.txt"),
                     call(2, "Read", file_path="/tmp/shot.txt"))
        self.assertEqual(rr.repeats, 0)

    def test_bash_about_another_file_keeps_the_repeat(self):
        rr = rereads(call(0, "Read", file_path="/p/a.kt"), call(1, "Bash", command="ls /p/b.kt"),
                     call(2, "Read", file_path="/p/a.kt"))
        self.assertEqual(rr.repeats, 1)

    def test_images_never_count_as_repeats(self):
        rr = rereads(call(0, "Read", file_path="/tmp/_tmp.png"), call(1, "Read", file_path="/tmp/_tmp.png"))
        self.assertEqual((rr.reads, rr.repeats), (2, 0))


if __name__ == "__main__":
    unittest.main()
