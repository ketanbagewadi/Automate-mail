import unittest

from modules import duplicate_checker, email_builder, email_validator
from modules.delivery_tracker import Tracker
from modules.retry_manager import SendError, send_with_retry


class Fake:
    def __init__(self, *kinds):
        self.kinds = list(kinds)

    def send(self, message):
        if self.kinds:
            raise SendError(self.kinds.pop(0), "test")
        return "id1"


class AppTest(unittest.TestCase):
    def run_send(self, *kinds):
        t = Tracker(":memory:")
        result = send_with_retry(Fake(*kinds), None, t, "a@b.com", 3, 0, sleep=lambda s: None)
        return result, t

    def test_validation(self):
        valid, invalid = email_validator.validate(["A@b.com", "a@b.com", "bad"])
        self.assertEqual((valid, invalid), (["a@b.com"], ["bad"]))

    def test_outcomes(self):
        self.assertEqual(self.run_send()[0], "accepted")
        self.assertEqual(self.run_send("temporary", "temporary")[0], "accepted")
        self.assertEqual(self.run_send(*["temporary"] * 3)[0], "stop")
        self.assertEqual(self.run_send("permanent")[0], "failed")
        self.assertEqual(self.run_send("unknown")[0], "unknown")

    def test_no_resend(self):
        _, t = self.run_send()
        self.assertEqual(duplicate_checker.split(["a@b.com"], t)[0], [])

    def test_attachment(self):
        m = email_builder.build("a@b.com", "s", "body", "r.pdf", b"%PDF")
        self.assertEqual(next(m.iter_attachments()).get_filename(), "r.pdf")


if __name__ == "__main__":
    unittest.main()
