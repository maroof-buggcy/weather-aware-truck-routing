# Plain Django setup: pytest-django doesn't support Django 6.1 yet.
import os

import django
from django.test.utils import setup_test_environment

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()
setup_test_environment()
