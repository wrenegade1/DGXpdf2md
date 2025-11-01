#!/usr/bin/env python3
"""
Example Python client for PDF to Markdown Converter API
"""

import requests
import json
import sys
import argparse

API_URL = "http://localhost:8001"


def convert_pdf_file(pdf_path: str, output_path: str = None):
    """Convert a PDF file to Markdown"""
    print(f"Converting {pdf_path}...")
    
    with open(pdf_path, 'rb') as f:
        files = {'file': (pdf_path, f, 'application/pdf')}
        
        try:
            response = requests.post(
                f"{API_URL}/convert",
                files=files,
                timeout=600  # 10 minute timeout for large PDFs
            )
            response.raise_for_status()
            
            result = response.json()
            
            if result['status'] == 'success':
                print(f"✓ Successfully converted {result['pages']} pages")
                
                if output_path:
                    with open(output_path, 'w', encoding='utf-8') as out:
                        out.write(result['markdown'])
                    print(f"✓ Saved to {output_path}")
                else:
                    print("\n--- Markdown Output ---")
                    print(result['markdown'])
                    print("--- End of Output ---")
                
                return result
            else:
                print(f"✗ Conversion failed: {result.get('message', 'Unknown error')}")
                return None
                
        except requests.exceptions.RequestException as e:
            print(f"✗ Request failed: {e}")
            if hasattr(e.response, 'text'):
                print(f"Response: {e.response.text}")
            return None


def convert_pdf_base64(pdf_base64: str, output_path: str = None):
    """Convert a PDF from base64 to Markdown"""
    print("Converting PDF from base64...")
    
    payload = {
        "pdf_base64": pdf_base64,
        "output_format": "markdown"
    }
    
    try:
        response = requests.post(
            f"{API_URL}/convert/from-base64",
            json=payload,
            timeout=600
        )
        response.raise_for_status()
        
        result = response.json()
        
        if result['status'] == 'success':
            print(f"✓ Successfully converted {result['pages']} pages")
            
            if output_path:
                with open(output_path, 'w', encoding='utf-8') as out:
                    out.write(result['markdown'])
                print(f"✓ Saved to {output_path}")
            else:
                print("\n--- Markdown Output ---")
                print(result['markdown'])
                print("--- End of Output ---")
            
            return result
        else:
            print(f"✗ Conversion failed: {result.get('message', 'Unknown error')}")
            return None
            
    except requests.exceptions.RequestException as e:
        print(f"✗ Request failed: {e}")
        if hasattr(e, 'response') and e.response is not None:
            print(f"Response: {e.response.text}")
        return None


def check_health():
    """Check API health status"""
    try:
        response = requests.get(f"{API_URL}/health", timeout=5)
        response.raise_for_status()
        result = response.json()
        
        print("API Health Status:")
        print(json.dumps(result, indent=2))
        
        return result['status'] == 'healthy'
    except Exception as e:
        print(f"✗ Health check failed: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(
        description="PDF to Markdown Converter Client"
    )
    parser.add_argument(
        'command',
        choices=['convert', 'health'],
        help='Command to execute'
    )
    parser.add_argument(
        '--input', '-i',
        help='Input PDF file path'
    )
    parser.add_argument(
        '--output', '-o',
        help='Output Markdown file path'
    )
    parser.add_argument(
        '--url',
        default=API_URL,
        help=f'API URL (default: {API_URL})'
    )
    
    args = parser.parse_args()
    
    global API_URL
    API_URL = args.url
    
    if args.command == 'health':
        check_health()
    elif args.command == 'convert':
        if not args.input:
            print("Error: --input is required for convert command")
            sys.exit(1)
        
        convert_pdf_file(args.input, args.output)


if __name__ == '__main__':
    main()

