"""
Management command to test Ollama connection and prompt generation.
Run with: python manage.py test_ollama_connection
"""
from django.core.management.base import BaseCommand
from django.conf import settings
from ai_chatbot.services.template_generator_service import AITemplateGeneratorService
import json
import requests
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Test Ollama connection and prompt generation'

    def add_arguments(self, parser):
        parser.add_argument(
            '--test-prompt-only',
            action='store_true',
            help='Only test prompt generation, do not call Ollama',
        )
        parser.add_argument(
            '--test-connection-only',
            action='store_true',
            help='Only test Ollama connection, do not generate prompt',
        )

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('\n=== Testing Ollama Connection and Prompt Generation ===\n'))
        
        service = AITemplateGeneratorService()
        
        # Test 1: Check AI Provider Configuration
        self.stdout.write(self.style.WARNING('1. Checking AI Provider Configuration...'))
        self.stdout.write(f'   AI Provider: {service.ai_provider}')
        self.stdout.write(f'   AI Enabled: {service.ai_enabled}')
        
        if service.ai_provider == 'ollama_cloud':
            self.stdout.write(f'   Ollama Cloud API URL: {service.ollama_cloud_api_url}')
            self.stdout.write(f'   Ollama Cloud Model: {service.ollama_cloud_model}')
            self.stdout.write(f'   API Key: {"✅ Set" if service.ollama_cloud_api_key else "❌ Not Set"}')
        elif service.ai_provider == 'groq':
            self.stdout.write(f'   Groq API URL: {service.groq_api_url}')
            self.stdout.write(f'   Groq Model: {service.groq_model}')
            self.stdout.write(f'   API Key: {"✅ Set" if service.groq_api_key else "❌ Not Set"}')
        else:
            self.stdout.write(f'   Local Ollama URL: {service.ollama_base_url}')
            self.stdout.write(f'   Local Ollama Model: {service.ollama_model}')
        
        # Test 2: Test Prompt Generation
        if not options['test_connection_only']:
            self.stdout.write(self.style.WARNING('\n2. Testing Prompt Generation...'))
            try:
                # Create a mock context
                test_prompt = service._build_context(
                    template_name="Test Security Assessment",
                    vendor=type('Vendor', (), {'company_name': 'Test Vendor Inc.'})(),
                    framework="iso27001",
                    category="information_security",
                    domain="Network Security",
                    control="AC-1",
                    vendor_history=[],
                    reference_questions=[
                        {
                            'question_text': 'Does your organization have a documented information security policy?',
                            'question_type': 'yes_no',
                            'category': 'information_security',
                            'domain': 'Network Security',
                            'control': 'AC-1',
                            'weightage': 1.0,
                            'is_required': True,
                            'framework': 'iso27001'
                        }
                    ],
                    additional_context="Test context for security assessment"
                )
                
                self.stdout.write(self.style.SUCCESS('   ✅ Prompt generated successfully'))
                self.stdout.write(f'   Prompt length: {len(test_prompt)} characters')
                self.stdout.write(f'\n   First 500 characters of prompt:')
                self.stdout.write(f'   {test_prompt[:500]}...')
                self.stdout.write(f'\n   Last 200 characters of prompt:')
                self.stdout.write(f'   ...{test_prompt[-200:]}')
                
                # Check if prompt contains key elements
                checks = {
                    'Contains "Generate 5 questions"': 'Generate 5 questions' in test_prompt,
                    'Contains template name': 'Test Security Assessment' in test_prompt,
                    'Contains framework': 'iso27001' in test_prompt,
                    'Contains vendor name': 'Test Vendor Inc.' in test_prompt,
                    'Contains JSON structure': '"questions"' in test_prompt,
                }
                
                self.stdout.write(f'\n   Prompt validation:')
                for check, result in checks.items():
                    status = '✅' if result else '❌'
                    self.stdout.write(f'   {status} {check}')
                
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'   ❌ Error generating prompt: {str(e)}'))
                import traceback
                self.stdout.write(traceback.format_exc())
        
        # Test 3: Test Ollama Connection
        if not options['test_prompt_only']:
            self.stdout.write(self.style.WARNING('\n3. Testing Ollama Connection...'))
            
            if service.ai_provider == 'ollama_cloud':
                self.test_ollama_cloud_connection(service)
            elif service.ai_provider == 'groq':
                self.test_groq_connection(service)
            else:
                self.test_local_ollama_connection(service)
        
        self.stdout.write(self.style.SUCCESS('\n=== Test Complete ===\n'))

    def test_local_ollama_connection(self, service):
        """Test connection to local Ollama instance."""
        try:
            # Test 1: Check if Ollama is running
            self.stdout.write('   Testing Ollama availability...')
            response = requests.get(f"{service.ollama_base_url}/api/tags", timeout=5)
            if response.status_code == 200:
                self.stdout.write(self.style.SUCCESS('   ✅ Ollama is running'))
                models = response.json().get('models', [])
                self.stdout.write(f'   Available models: {len(models)}')
                for model in models[:5]:
                    self.stdout.write(f'      - {model.get("name", "Unknown")}')
            else:
                self.stdout.write(self.style.ERROR(f'   ❌ Ollama returned status {response.status_code}'))
                return
        except requests.exceptions.ConnectionError:
            self.stdout.write(self.style.ERROR(f'   ❌ Cannot connect to Ollama at {service.ollama_base_url}'))
            self.stdout.write('   Make sure Ollama is running: ollama serve')
            return
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'   ❌ Error connecting to Ollama: {str(e)}'))
            return
        
        # Test 2: Test a simple generation
        try:
            self.stdout.write('\n   Testing simple generation...')
            test_prompt = "Generate 5 vendor assessment questions as JSON. Return only JSON with name, description, and questions array."
            
            url = f"{service.ollama_base_url}/api/generate"
            payload = {
                "model": service.ollama_model,
                "prompt": test_prompt,
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "num_predict": 500,
                }
            }
            
            self.stdout.write(f'   Sending request to: {url}')
            self.stdout.write(f'   Model: {service.ollama_model}')
            self.stdout.write(f'   Prompt length: {len(test_prompt)} characters')
            
            response = requests.post(url, json=payload, timeout=60)
            response.raise_for_status()
            result = response.json()
            
            if 'response' in result:
                ai_response = result['response']
                self.stdout.write(self.style.SUCCESS(f'   ✅ Received response ({len(ai_response)} characters)'))
                self.stdout.write(f'\n   Response preview (first 300 chars):')
                self.stdout.write(f'   {ai_response[:300]}...')
                
                # Try to parse as JSON
                try:
                    # Clean response
                    cleaned = ai_response.strip()
                    if cleaned.startswith("```json"):
                        cleaned = cleaned[7:]
                    elif cleaned.startswith("```"):
                        cleaned = cleaned[3:]
                    if cleaned.endswith("```"):
                        cleaned = cleaned[:-3]
                    cleaned = cleaned.strip()
                    
                    data = json.loads(cleaned)
                    self.stdout.write(self.style.SUCCESS(f'\n   ✅ Response is valid JSON'))
                    self.stdout.write(f'   Template name: {data.get("name", "N/A")}')
                    self.stdout.write(f'   Questions count: {len(data.get("questions", []))}')
                except json.JSONDecodeError as e:
                    self.stdout.write(self.style.WARNING(f'\n   ⚠️  Response is not valid JSON: {str(e)}'))
                    self.stdout.write('   This might be okay if the response needs cleaning')
                
                # Show timing info
                if 'total_duration' in result:
                    total_duration = result.get('total_duration', 0) / 1e9
                    eval_duration = result.get('eval_duration', 0) / 1e9
                    self.stdout.write(f'\n   Timing:')
                    self.stdout.write(f'      Total: {total_duration:.2f}s')
                    self.stdout.write(f'      Eval: {eval_duration:.2f}s')
            else:
                self.stdout.write(self.style.ERROR('   ❌ Invalid response format'))
                self.stdout.write(f'   Response keys: {list(result.keys())}')
                
        except requests.exceptions.Timeout:
            self.stdout.write(self.style.ERROR('   ❌ Request timed out after 60 seconds'))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'   ❌ Error during generation: {str(e)}'))
            import traceback
            self.stdout.write(traceback.format_exc())

    def test_ollama_cloud_connection(self, service):
        """Test connection to Ollama Cloud API."""
        if not service.ollama_cloud_api_key:
            self.stdout.write(self.style.ERROR('   ❌ Ollama Cloud API key not set'))
            return
        
        try:
            self.stdout.write('   Testing Ollama Cloud API connection...')
            test_prompt = "Generate 5 vendor assessment questions as JSON. Return only JSON with name, description, and questions array."
            
            headers = {
                "Authorization": f"Bearer {service.ollama_cloud_api_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": service.ollama_cloud_model,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are an expert in vendor risk assessment. Return ONLY JSON, no additional text."
                    },
                    {
                        "role": "user",
                        "content": test_prompt
                    }
                ],
                "stream": False
            }
            
            self.stdout.write(f'   Sending request to: {service.ollama_cloud_api_url}')
            self.stdout.write(f'   Model: {service.ollama_cloud_model}')
            
            response = requests.post(
                service.ollama_cloud_api_url,
                headers=headers,
                json=payload,
                timeout=60
            )
            
            response.raise_for_status()
            result = response.json()
            
            if 'message' in result:
                content = result['message'].get('content', '')
                if content:
                    self.stdout.write(self.style.SUCCESS(f'   ✅ Received response ({len(content)} characters)'))
                    self.stdout.write(f'\n   Response preview (first 300 chars):')
                    self.stdout.write(f'   {content[:300]}...')
                    
                    # Try to parse as JSON
                    try:
                        cleaned = content.strip()
                        if cleaned.startswith("```json"):
                            cleaned = cleaned[7:]
                        elif cleaned.startswith("```"):
                            cleaned = cleaned[3:]
                        if cleaned.endswith("```"):
                            cleaned = cleaned[:-3]
                        cleaned = cleaned.strip()
                        
                        data = json.loads(cleaned)
                        self.stdout.write(self.style.SUCCESS(f'\n   ✅ Response is valid JSON'))
                        self.stdout.write(f'   Template name: {data.get("name", "N/A")}')
                        self.stdout.write(f'   Questions count: {len(data.get("questions", []))}')
                    except json.JSONDecodeError as e:
                        self.stdout.write(self.style.WARNING(f'\n   ⚠️  Response is not valid JSON: {str(e)}'))
                else:
                    self.stdout.write(self.style.ERROR('   ❌ Empty response content'))
            else:
                self.stdout.write(self.style.ERROR('   ❌ Invalid response format'))
                self.stdout.write(f'   Response keys: {list(result.keys())}')
                
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 401:
                self.stdout.write(self.style.ERROR('   ❌ Authentication failed - Invalid API key'))
            else:
                self.stdout.write(self.style.ERROR(f'   ❌ HTTP Error: {e.response.status_code}'))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'   ❌ Error: {str(e)}'))
            import traceback
            self.stdout.write(traceback.format_exc())

    def test_groq_connection(self, service):
        """Test connection to Groq API."""
        if not service.groq_api_key:
            self.stdout.write(self.style.ERROR('   ❌ Groq API key not set'))
            return
        
        try:
            self.stdout.write('   Testing Groq API connection...')
            test_prompt = "Generate 5 vendor assessment questions as JSON. Return only JSON with name, description, and questions array."
            
            headers = {
                "Authorization": f"Bearer {service.groq_api_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": service.groq_model,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are an expert in vendor risk assessment. Return ONLY JSON, no additional text."
                    },
                    {
                        "role": "user",
                        "content": test_prompt
                    }
                ],
                "max_tokens": 2000,
                "temperature": 0.7
            }
            
            self.stdout.write(f'   Sending request to: {service.groq_api_url}')
            self.stdout.write(f'   Model: {service.groq_model}')
            
            response = requests.post(
                service.groq_api_url,
                headers=headers,
                json=payload,
                timeout=30
            )
            
            response.raise_for_status()
            result = response.json()
            
            if 'choices' in result and len(result['choices']) > 0:
                content = result['choices'][0].get('message', {}).get('content', '')
                if content:
                    self.stdout.write(self.style.SUCCESS(f'   ✅ Received response ({len(content)} characters)'))
                    self.stdout.write(f'\n   Response preview (first 300 chars):')
                    self.stdout.write(f'   {content[:300]}...')
                    
                    # Show token usage
                    usage = result.get('usage', {})
                    self.stdout.write(f'\n   Token usage:')
                    self.stdout.write(f'      Prompt: {usage.get("prompt_tokens", 0)}')
                    self.stdout.write(f'      Completion: {usage.get("completion_tokens", 0)}')
                    
                    # Try to parse as JSON
                    try:
                        cleaned = content.strip()
                        if cleaned.startswith("```json"):
                            cleaned = cleaned[7:]
                        elif cleaned.startswith("```"):
                            cleaned = cleaned[3:]
                        if cleaned.endswith("```"):
                            cleaned = cleaned[:-3]
                        cleaned = cleaned.strip()
                        
                        data = json.loads(cleaned)
                        self.stdout.write(self.style.SUCCESS(f'\n   ✅ Response is valid JSON'))
                        self.stdout.write(f'   Template name: {data.get("name", "N/A")}')
                        self.stdout.write(f'   Questions count: {len(data.get("questions", []))}')
                    except json.JSONDecodeError as e:
                        self.stdout.write(self.style.WARNING(f'\n   ⚠️  Response is not valid JSON: {str(e)}'))
                else:
                    self.stdout.write(self.style.ERROR('   ❌ Empty response content'))
            else:
                self.stdout.write(self.style.ERROR('   ❌ Invalid response format'))
                
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 401:
                self.stdout.write(self.style.ERROR('   ❌ Authentication failed - Invalid API key'))
            elif e.response.status_code == 429:
                self.stdout.write(self.style.ERROR('   ❌ Rate limit exceeded'))
            else:
                self.stdout.write(self.style.ERROR(f'   ❌ HTTP Error: {e.response.status_code}'))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'   ❌ Error: {str(e)}'))
            import traceback
            self.stdout.write(traceback.format_exc())


