import io, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import app, init_db

class PortalTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        app.config.update(DATABASE=os.path.join(self.tmp.name, "t.db"), UPLOAD_FOLDER=self.tmp.name, TESTING=True)
        init_db()
        self.c = app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def post(self, url, **data):
        self.c.get("/login")
        with self.c.session_transaction() as s:
            data["csrf"] = s["csrf"]
        return self.c.post(url, data=data, follow_redirects=True)

    def login(self, email, pw="Student@123"):
        return self.post("/login", email=email, password=pw)

    def test_full_flow(self):
        self.post("/register", name="New", email="new@campus.edu", password="Password1")
        self.assertIn(b"Welcome, New", self.login("new@campus.edu", "Password1").data)
        self.assertEqual(self.c.get("/admin").status_code, 403)
        for kind in ("lost", "found"):
            r = self.post(f"/report/{kind}", title=f"Test {kind}", category="Other", location="Lab",
                          event_date="2026-01-01", description="desc", contact="x@y.z",
                          image=(io.BytesIO(b"\x89PNG\r\n\x1a\n0000"), "a.png"))
            self.assertIn(b"Report published", r.data)
        self.assertIn(b"Test lost", self.c.get("/items?q=Test&kind=lost").data)
        self.assertNotIn(b"Test found", self.c.get("/items?q=Test&kind=lost").data)
        self.assertIn(b"Claim sent", self.post("/item/3/claim", message="It has a red keychain").data)
        self.assertIn(b"logged out", self.post("/logout").data)
        self.assertIn(b"Please log in", self.c.get("/my", follow_redirects=True).data)
        self.login("admin@campus.edu", "Admin@123")
        for url in ("/", "/admin", "/my", "/item/6"):
            self.assertEqual(self.c.get(url).status_code, 200)
        self.assertIn(b"Claim approved", self.post("/admin/claim/2/approved").data)
        self.assertIn(b"Item deleted", self.post("/item/6/delete").data)

if __name__ == "__main__":
    unittest.main()
