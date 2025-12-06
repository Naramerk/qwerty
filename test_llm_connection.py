#!/usr/bin/env python3
"""
Test script to verify LLM connection.
Tests LiteLLM connection with provided configuration.
"""

import os
import sys
import socket
import requests
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage

# Set environment variables from user input
BASE_URL = "http://localhost:34000/v1"
API_KEY = "sk-pNtjvNgR-9llKvVyq3fbPw"
MODEL_NAME = "qwen3-32b"

print("=" * 70)
print("LLM Connection Test")
print("=" * 70)
print(f"Base URL: {BASE_URL}")
print(f"Model: {MODEL_NAME}")
print(f"API Key: {API_KEY[:10]}...{API_KEY[-4:]}")
print("=" * 70)
print()

def check_port(host, port, timeout=2):
    """Check if a port is open."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex((host, port))
        sock.close()
        return result == 0
    except Exception:
        return False

def check_http_endpoint(url, api_key=None, timeout=5):
    """Check if HTTP endpoint is accessible."""
    try:
        headers = {}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        response = requests.get(f"{url}/models", headers=headers, timeout=timeout)
        return response.status_code == 200, response.status_code, response.text[:200]
    except requests.exceptions.ConnectionError:
        return False, None, "Connection refused - server not running"
    except requests.exceptions.Timeout:
        return False, None, "Connection timeout"
    except Exception as e:
        return False, None, str(e)

def test_llm_connection():
    """Test LLM connection with a simple message."""
    # Extract host and port from URL
    url_parts = BASE_URL.replace("http://", "").replace("/v1", "").split(":")
    host = url_parts[0] if url_parts else "localhost"
    port = int(url_parts[1]) if len(url_parts) > 1 else 34000
    
    print("Step 1: Checking network connectivity...")
    print(f"  Testing connection to {host}:{port}...")
    port_open = check_port(host, port)
    if port_open:
        print(f"  ✅ Port {port} is open on {host}")
    else:
        print(f"  ❌ Port {port} is NOT accessible on {host}")
        print(f"     Server is likely not running")
    
    print()
    print("Step 2: Checking HTTP endpoint...")
    http_ok, status_code, response_text = check_http_endpoint(BASE_URL, API_KEY)
    if http_ok:
        print(f"  ✅ HTTP endpoint is accessible (Status: {status_code})")
        print(f"  Response preview: {response_text[:100]}...")
    else:
        print(f"  ❌ HTTP endpoint is NOT accessible")
        if status_code:
            print(f"     Status code: {status_code}")
        print(f"     Error: {response_text}")
    
    print()
    print("Step 3: Testing LLM API call...")
    try:
        llm = ChatOpenAI(
            base_url=BASE_URL,
            api_key=API_KEY,
            model=MODEL_NAME,
            temperature=0.7,
            timeout=30,
        )
        
        print("  Sending test message...")
        messages = [
            HumanMessage(content="Привет! Ответь одним предложением: работаешь ли ты?")
        ]
        
        print("  Waiting for response...")
        response = llm.invoke(messages)
        
        print()
        print("=" * 70)
        print("✅ SUCCESS! LLM is working!")
        print("=" * 70)
        print(f"Response: {response.content}")
        print("=" * 70)
        return True
        
    except Exception as e:
        print()
        print("=" * 70)
        print("❌ ERROR! LLM API call failed")
        print("=" * 70)
        print(f"Error type: {type(e).__name__}")
        print(f"Error message: {str(e)}")
        print("=" * 70)
        
        # Provide troubleshooting tips
        print()
        print("Troubleshooting tips:")
        print("1. Start LiteLLM server:")
        print("   litellm --model qwen3-32b --port 34000")
        print("2. Verify the API key is correct")
        print("3. Check if the model 'qwen3-32b' is available")
        print("4. Check network connectivity")
        print("5. Check LiteLLM server logs for errors")
        return False

if __name__ == "__main__":
    success = test_llm_connection()
    sys.exit(0 if success else 1)
