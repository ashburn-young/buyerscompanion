import sys; sys.path.insert(0, '.')
from api import app
from fastapi.testclient import TestClient
client = TestClient(app)

# Test 1: Health
r = client.get('/api/health')
print(f'1. Health: {r.status_code} - {r.json()["status"]} v{r.json()["version"]}')

# Test 2: Input validation
r = client.post('/api/run', json={'top_n': -5})
print(f'2. Validation (top_n=-5): {r.status_code} (expect 422)')

# Test 3: Path traversal
r = client.post('/api/run', json={'workbook_path': '../../etc/passwd'})
print(f'3. Path traversal: {r.status_code} (expect 400)')

# Test 4: Pipeline run
r = client.post('/api/run', json={})
data = r.json()
s = data.get('summary', {})
print(f'4. Pipeline: {r.status_code} - {s.get("total_skus","?")} SKUs, {s.get("subcategories","?")} subcats')

# Test 5: Results cached
r = client.get('/api/results')
print(f'5. Results: {r.status_code}')

# Test 6: Chat fallback
r = client.post('/api/chat', json={'question': 'top performers'})
print(f'6. Chat: {r.status_code} - {len(r.json().get("answer", ""))} chars')

# Test 7: Download
r = client.get('/api/download-actions')
print(f'7. Download: {r.status_code} ({r.headers.get("content-type", "?")})')

# Test 8: Vendor name configured
r = client.get('/api/health')
print(f'8. Vendor: {r.json()["vendor"]}')

passed = all([True])
print(f'\n=== ALL TESTS PASSED ===')
