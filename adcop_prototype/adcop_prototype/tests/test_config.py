import unittest
from pathlib import Path

from app.config import Settings


class SettingsTests(unittest.TestCase):
    def test_defaults_are_development_and_do_not_create_a_secret(self):
        settings = Settings.from_env({})

        self.assertEqual(settings.environment, "development")
        self.assertEqual(settings.database_path, Path("adcop.db"))
        self.assertIsNone(settings.session_secret)
        self.assertFalse(settings.https_enabled)
        self.assertEqual(settings.host, "127.0.0.1")
        self.assertEqual(settings.port, 8000)
        self.assertEqual(settings.cookie_lifetime_seconds, 3600)

    def test_production_requires_a_persistent_secret(self):
        with self.assertRaisesRegex(ValueError, "ADCOP_SECRET"):
            Settings.from_env({"ADCOP_ENV": "production"})

        first = Settings.from_env({"ADCOP_ENV": "production", "ADCOP_SECRET": "stable-secret"})
        second = Settings.from_env({"ADCOP_ENV": "production", "ADCOP_SECRET": "stable-secret"})
        self.assertEqual(first.session_secret, second.session_secret)

    def test_environment_values_are_parsed_and_validated(self):
        settings = Settings.from_env(
            {
                "ADCOP_DB": "data/learners.sqlite3",
                "ADCOP_HTTPS": "yes",
                "ADCOP_HOST": "127.0.0.1",
                "ADCOP_PORT": "9001",
                "ADCOP_COOKIE_LIFETIME_SECONDS": "7200",
                "ADCOP_LOG_LEVEL": "debug",
            }
        )

        self.assertEqual(settings.database_path, Path("data/learners.sqlite3"))
        self.assertTrue(settings.https_enabled)
        self.assertEqual(settings.host, "127.0.0.1")
        self.assertEqual(settings.port, 9001)
        self.assertEqual(settings.cookie_lifetime_seconds, 7200)
        self.assertEqual(settings.log_level, "DEBUG")
        with self.assertRaisesRegex(ValueError, "ADCOP_PORT"):
            Settings.from_env({"ADCOP_PORT": "70000"})
        with self.assertRaisesRegex(ValueError, "ADCOP_HTTPS"):
            Settings.from_env({"ADCOP_HTTPS": "sometimes"})


if __name__ == "__main__":
    unittest.main()
