import os
import tempfile

# Keep test data out of the working database. Must run before app.main is imported.
os.environ["DATABASE_PATH"] = os.path.join(tempfile.mkdtemp(prefix="loan-review-test-"), "test.db")
os.environ["DEMO_MODE"] = "1"
os.environ.pop("ADMIN_EMAIL", None)
os.environ["SEED_DEMO_DATA"] = "0"
