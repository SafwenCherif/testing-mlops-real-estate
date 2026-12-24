"""Send 20 requests to the API: python client_k8s.py http://127.0.0.1:PORT"""
import sys

import requests

flat = {"city": "La Marsa", "area_m2": 110, "bedrooms": 2, "bathrooms": 1}
for i in range(20):
    r = requests.post(sys.argv[1] + "/predict", json=flat, timeout=10)
    print(i + 1, r.status_code, r.json())
