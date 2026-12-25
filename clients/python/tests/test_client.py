import os
import unittest

from zimun_booking import ZimunClient, ZimunError

BASE = os.environ["ZIMUN_TEST_URL"]


def client(secret="secret+/=test"):
    return ZimunClient("cid_test", secret, base_url=BASE)


class ClientTest(unittest.TestCase):
    def test_booking_cycle(self):
        z = client()  # the first token is expired on the fake server: proves the 401 refresh
        self.assertEqual(z.organization()["id"], "o_test")
        self.assertEqual([s["id"] for s in z.services()], ["s1", "s2"])
        self.assertEqual([l["id"] for l in z.locations()], ["loc_1"])
        slot = z.availability("s1", "2027-01-07")["slots"][0]
        held = z.hold("s1", slot["start_time"])
        self.assertEqual(held["kind"], "reservation")
        booked = z.confirm(held["hold_id"], "dana@example.com", contact_name="Dana")
        self.assertEqual(z.reschedule(booked["booking_id"], slot["start_time"])["status"], "rescheduled")
        self.assertEqual(z.cancel(booked["booking_id"])["status"], "cancelled")
        self.assertIsNone(z.release_hold(held["hold_id"]))

    def test_errors(self):
        with self.assertRaises(ZimunError) as ctx:
            client().cancel("BK1", idempotency_key="conflict")
        self.assertEqual((ctx.exception.status, ctx.exception.code), (409, "booking_conflict"))
        with self.assertRaises(ZimunError) as ctx:
            client(secret="wrong").organization()
        self.assertEqual((ctx.exception.status, ctx.exception.code, ctx.exception.detail),
                         (401, "invalid_client", "Bad client credentials"))

    def test_busy_write_is_retried(self):
        self.assertEqual(client().cancel("BK1", idempotency_key="busy-py")["status"], "cancelled")


if __name__ == "__main__":
    unittest.main()
