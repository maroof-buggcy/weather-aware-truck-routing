# Plain Django setup: pytest-django doesn't support Django 6.1 yet.
import os

import django
import pytest
from django.core.cache import cache
from django.test.utils import setup_test_environment

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()
setup_test_environment()


@pytest.fixture(autouse=True)
def empty_cache():
    cache.clear()
