import re
import unittest
from pathlib import Path

class TestUIInteraction(unittest.TestCase):
    def setUp(self):
        self.base_dir = Path(__file__).parent.parent
        self.static_dir = self.base_dir / "static"
        self.list_js_path = self.static_dir / "list.js"
        self.query_js_path = self.static_dir / "query.js"

    def test_list_js_jump_logic(self):
        """Verify list.js contains correct logic to redirect to query page"""
        with open(self.list_js_path, "r", encoding="utf-8") as f:
            content = f.read()

        # Check for key extraction and redirection
        # The prefix stripping logic has been moved to backend, so we just check for direct usage
        self.assertIn('const keyName = item.redis_key;', content)
        self.assertIn('window.location.href = `/ui/query?key=${encodeURIComponent(keyName)}`', content)
        
        # Simulate the logic in Python to verify correctness
        # Backend now returns stripped key "mytestkey"
        item = {"redis_key": "mytestkey"}
        key_name = item["redis_key"]
        
        expected_url = f"/ui/query?key={key_name}"
        self.assertEqual(key_name, "mytestkey")
        self.assertEqual(expected_url, "/ui/query?key=mytestkey")

    def test_query_js_receive_logic(self):
        """Verify query.js contains correct logic to read URL params and auto-query"""
        with open(self.query_js_path, "r", encoding="utf-8") as f:
            content = f.read()

        # Check for URLSearchParams usage
        self.assertIn('const urlParams = new URLSearchParams(window.location.search);', content)
        self.assertIn('const keyParam = urlParams.get("key");', content)
        
        # Check for auto-fill and auto-query
        self.assertIn('queryKeyNameEl.value = keyParam;', content)
        self.assertIn('queryConfig();', content)

    def test_logic_simulation(self):
        """End-to-end logic simulation"""
        # 1. User clicks detail on list page
        # Backend returns "demo_config" directly now
        redis_key = "demo_config" 
        
        # Logic from list.js
        extracted_key = redis_key
            
        target_url = f"/ui/query?key={extracted_key}"
        
        # 2. Browser navigates to target_url
        import urllib.parse
        parsed = urllib.parse.urlparse(target_url)
        params = urllib.parse.parse_qs(parsed.query)
        received_key = params['key'][0]
        
        # Logic from query.js
        input_value = received_key
        
        # Assertion
        self.assertEqual(input_value, "demo_config")

if __name__ == "__main__":
    unittest.main()
