import os
import tempfile

# Keep test data out of the working database. Must run before app.main is imported.
os.environ["DATABASE_PATH"] = os.path.join(tempfile.mkdtemp(prefix="loan-review-test-"), "test.db")
os.environ["DEMO_MODE"] = "1"
os.environ.pop("ADMIN_EMAIL", None)
os.environ["SEED_DEMO_DATA"] = "0"
os.environ["BACKUPS_ENABLED"] = "0"
os.environ["BACKUP_DIR"] = os.path.join(os.path.dirname(os.environ["DATABASE_PATH"]), "backups")
os.environ["RATE_LIMIT_PER_S"] = "1000"
os.environ["RATE_LIMIT_BURST"] = "1000"
