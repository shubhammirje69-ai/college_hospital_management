"""Development server entry point for College Hospital Management System (CHMS)."""

import os
import sys

from app import create_app

env_name = os.environ.get("FLASK_ENV", "development")
app = create_app(env_name if env_name in ("development", "testing", "production") else "default")


if __name__ == "__main__":
    if "--seed" in sys.argv:
        with app.app_context():
            from app.seed import seed_demo_data

            accounts = seed_demo_data()
            print("Demo data seeded.")
            for k, v in accounts.items():
                print(f"  {k}: {v}")
    else:
        app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=True)
