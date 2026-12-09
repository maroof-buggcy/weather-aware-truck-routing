import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

# Reused connections skip a TLS handshake per call; one retry covers a dropped connection.
session = requests.Session()
session.mount("https://", HTTPAdapter(max_retries=Retry(total=1, backoff_factor=0.5)))
