"""
Quick API testing script for development.

Usage: python scripts/test_api.py

This script tests all major endpoints to ensure the system is working.
"""

import requests
import json
import time
from datetime import datetime

BASE_URL = "http://localhost:8000/api"

def test_health():
    """Test health check endpoint."""
    print("\n[TEST] Health Check")
    try:
        response = requests.get(f"{BASE_URL}/health")
        print(f"✓ Status: {response.status_code}")
        return response.status_code == 200
    except Exception as e:
        print(f"✗ Error: {e}")
        return False

def test_diagnostics():
    """Test diagnostics endpoint."""
    print("\n[TEST] Diagnostics")
    try:
        response = requests.get(f"{BASE_URL}/diagnostics")
        if response.status_code == 200:
            data = response.json()
            print(f"✓ Total rows loaded: {data['total_rows_loaded']}")
            print(f"✓ Priority distribution: {data['priority_distribution']}")
            return True
        else:
            print(f"✗ Status: {response.status_code}")
            return False
    except Exception as e:
        print(f"✗ Error: {e}")
        return False

def test_analytics():
    """Test analytics endpoint."""
    print("\n[TEST] Analytics Overview")
    try:
        response = requests.get(f"{BASE_URL}/stats/overview")
        if response.status_code == 200:
            data = response.json()
            print(f"✓ Total tickets: {data['total_tickets']}")
            print(f"✓ SLA breach rate: {data['sla_breach_rate']:.1%}")
            print(f"✓ Median resolution: {data.get('median_resolution_hours', 'N/A')} hours")
            print(f"✓ Top categories: {len(data['top_categories'])} found")
            return True
        else:
            print(f"✗ Status: {response.status_code}")
            return False
    except Exception as e:
        print(f"✗ Error: {e}")
        return False

def test_prediction():
    """Test prediction endpoint."""
    print("\n[TEST] Prediction Endpoint")
    try:
        payload = {
            "priority": "high",
            "category": "billing",
            "customer_tier": "enterprise",
            "created_at": datetime.now().isoformat() + "Z"
        }
        
        response = requests.post(
            f"{BASE_URL}/predict",
            json=payload,
            headers={"Content-Type": "application/json"}
        )
        
        if response.status_code == 200:
            data = response.json()
            print(f"✓ Prediction: {data['prediction']}")
            print(f"✓ Probability: {data['probability']:.1%}")
            return True
        elif response.status_code == 404:
            print(f"⚠ Model not trained yet (expected if first run)")
            return True  # Not an error, expected if no model
        else:
            print(f"✗ Status: {response.status_code}")
            print(f"  Response: {response.text}")
            return False
    except Exception as e:
        print(f"✗ Error: {e}")
        return False

def test_model_metrics():
    """Test model metrics endpoint."""
    print("\n[TEST] Model Metrics")
    try:
        response = requests.get(f"{BASE_URL}/model/metrics")
        
        if response.status_code == 200:
            data = response.json()
            print(f"✓ AUC Score: {data['auc_score']:.3f}")
            print(f"✓ F1 Score: {data['f1_score']:.3f}")
            print(f"✓ Samples trained: {data['samples_trained_on']}")
            return True
        elif response.status_code == 404:
            print(f"⚠ Model not trained yet (expected if first run)")
            return True  # Not an error, expected if no model
        else:
            print(f"✗ Status: {response.status_code}")
            return False
    except Exception as e:
        print(f"✗ Error: {e}")
        return False

def main():
    print("=" * 60)
    print("SLA Breach Prediction - API Test Suite")
    print("=" * 60)
    print(f"Testing: {BASE_URL}")
    
    # Test sequence
    tests = [
        ("Health Check", test_health),
        ("Diagnostics", test_diagnostics),
        ("Analytics", test_analytics),
        ("Model Metrics", test_model_metrics),
        ("Prediction", test_prediction),
    ]
    
    results = []
    for test_name, test_func in tests:
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"\n✗ Unexpected error in {test_name}: {e}")
            results.append((test_name, False))
        
        time.sleep(0.5)  # Small delay between tests
    
    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status}: {test_name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n✓ All tests passed! System is working correctly.")
        return 0
    else:
        print(f"\n✗ {total - passed} test(s) failed. Check the errors above.")
        return 1

if __name__ == "__main__":
    import sys
    sys.exit(main())
