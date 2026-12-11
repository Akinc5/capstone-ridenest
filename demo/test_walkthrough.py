import unittest
from engine import Call

class WalkthroughTests(unittest.TestCase):
    def verified(self, intent="fare", ride="R401"):
        c = Call()
        c.action("verify", {"rider_id":"RN4001", "dob":"2000-04-12", "last4":"4101"})
        self.assertTrue(c.state["verified"])
        c.action("intent", {"intent":intent})
        c.action("ride", {"ride_id":ride})
        return c

    def test_exact_credit_tiers(self):
        for ride, amount in [("R401",500),("R402",100),("R403",50),("R415",51),("R413",0),("R405",0)]:
            with self.subTest(ride=ride):
                c = self.verified(ride=ride)
                self.assertEqual(c.phase, "confirm")
                self.assertNotIn("calculate_adjustment",[x["tool"] for x in c.trace])
                c.action("confirm", {"yes":True})
                self.assertEqual(c.quote["credit_quote_rupees"],amount)
                self.assertEqual(c.handoff["destination"],"fleet")
                self.assertTrue(c.state["disclaimer_played"])

    def test_expiry_and_missing_distance(self):
        c = self.verified(ride="R404")
        c.action("confirm", {"yes":True})
        self.assertEqual(c.quote["status"],"EXPIRED")
        self.assertEqual(c.handoff["destination"],"human")
        c = self.verified(ride="R409")
        c.action("confirm", {"yes":True})
        self.assertIsNone(c.quote)
        self.assertNotIn("calculate_adjustment",[x["tool"] for x in c.trace])
        self.assertEqual(c.handoff["destination"],"human")

    def test_owner_and_fleet(self):
        for ride in ["R414","R408"]:
            c = self.verified(ride=ride)
            self.assertEqual(c.phase,"done")
            self.assertEqual(c.handoff["destination"],"human")
            self.assertIsNone(c.quote)

    def test_lost_item_no_trip_log(self):
        c = self.verified("lost item","R409")
        c.action("confirm",{"yes":True})
        c.action("recovered",{"yes":False})
        self.assertEqual(c.quote["lost_item_pickup_fee_rupees"],0)
        self.assertNotIn("check_trip_log",[x["tool"] for x in c.trace])

    def test_blocked_and_retries(self):
        c = Call()
        c.action("verify",{"rider_id":"RN4003","dob":"1995-02-15","last4":"4103"})
        self.assertFalse(c.state["verified"])
        self.assertEqual(c.handoff["destination"],"human")
        c = Call()
        for i in range(3):
            c.action("verify",{"rider_id":"RN0000","dob":"2000-01-01","last4":"0000"})
        self.assertEqual(c.phase,"done")
        self.assertFalse(c.state["verified"])

    def test_safety_override(self):
        c = Call()
        c.action("crisis",{})
        self.assertEqual(c.phase,"done")
        self.assertEqual(c.handoff["reason"],"crisis")
        self.assertEqual([x["tool"] for x in c.trace],["build_handoff"])
        self.assertFalse(c.state["verified"])
        self.assertIn("cannot contact",c.chat[2]["text"])
        with self.assertRaises(ValueError):
            c.action("verify",{})

    def test_privacy_and_sensitive_input(self):
        c = Call()
        c.action("privacy",{})
        c.action("sensitive",{})
        self.assertEqual(c.phase,"verify")
        self.assertFalse(c.trace)
        c.action("verify",{"rider_id":"0000 0000 0000 0000","dob":"","last4":""})
        self.assertFalse(c.trace)

    def test_intent_retries_and_confirmation(self):
        c = Call()
        c.action("verify",{"rider_id":"RN4001","dob":"2000-04-12","last4":"4101"})
        for _ in range(3):
            c.action("intent",{"intent":"unclear"})
        self.assertEqual(c.handoff["destination"],"human")
        c = self.verified()
        c.action("confirm",{"yes":False})
        self.assertEqual(c.phase,"ride")
        self.assertIsNone(c.quote)

if __name__=="__main__":
    unittest.main()
