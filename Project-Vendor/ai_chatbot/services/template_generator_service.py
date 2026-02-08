"""
AI Template Generator Service using cloud LLAMA API or local Ollama.
"""
import json
import logging
import requests
from typing import Dict, List, Optional, Any
from django.conf import settings
from django.db.models import Q
from vendors.models import Vendor
from assessments.models import Assessment
from question_templates.models import QuestionTemplate, Question, SetupQuestion
from organizations.models import Organization

logger = logging.getLogger(__name__)


class AITemplateGeneratorService:
    """Service for generating question templates using AI."""
    
    def __init__(self):
        # AI Provider: 'ollama_cloud' (fast), 'groq' (fastest), or 'ollama' (local - slow)
        self.ai_provider = getattr(settings, 'AI_PROVIDER', 'ollama_cloud')
        self.ai_enabled = getattr(settings, 'AI_TEMPLATE_GENERATOR_ENABLED', True)
        
        # Ollama Cloud configuration (from ollama.com/settings/keys)
        self.ollama_cloud_api_key = getattr(settings, 'OLLAMA_CLOUD_API_KEY', '')
        self.ollama_cloud_api_url = getattr(settings, 'OLLAMA_CLOUD_API_URL', 'https://ollama.com/api/chat')
        self.ollama_cloud_model = getattr(settings, 'OLLAMA_CLOUD_MODEL', 'deepseek-v3.1:671b')
        
        # Local Ollama configuration (fallback - slow on CPU)
        self.ollama_base_url = getattr(settings, 'OLLAMA_BASE_URL', 'http://localhost:11434')
        self.ollama_model = getattr(settings, 'OLLAMA_MODEL', 'llama3.2:3b')
        
        # Groq Cloud API configuration (fastest, free)
        self.groq_api_key = getattr(settings, 'GROQ_API_KEY', '')
        self.groq_api_url = getattr(settings, 'GROQ_API_URL', 'https://api.groq.com/openai/v1/chat/completions')
        self.groq_model = getattr(settings, 'GROQ_MODEL', 'llama-3.1-70b-versatile')
    
    def generate_template(
        self,
        template_name: str,
        vendor_id: int,
        framework: str,
        category: str,
        organization: Organization,
        domain: str = '',
        control: str = '',
        additional_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generate a question template using AI.
        
        Args:
            template_name: Name for the template
            vendor_id: ID of the vendor
            framework: Framework for the template
            category: Category for the template
            organization: Organization instance
            domain: Optional domain filter
            control: Optional control filter
            additional_context: Optional additional context for generation
            
        Returns:
            Dict containing template data with name, description, and questions
        """
        if not self.ai_enabled:
            raise ValueError("AI template generator is disabled")
        
        # Get vendor data
        logger.info(f"🔍 [AI Generation] Starting template generation: '{template_name}'")
        logger.info(f"📋 [AI Generation] Parameters - Framework: {framework}, Category: {category}, Domain: {domain or 'None'}, Control: {control or 'None'}")
        
        try:
            vendor = Vendor.objects.select_related('organization').get(id=vendor_id, organization=organization)
            logger.info(f"✅ [AI Generation] Vendor found: {vendor.company_name} (ID: {vendor_id})")
        except Vendor.DoesNotExist:
            raise ValueError(f"Vendor with ID {vendor_id} not found")
        
        # Get vendor history
        logger.info(f"📊 [AI Generation] Fetching vendor assessment history...")
        vendor_history = self._get_vendor_history(vendor, organization)
        logger.info(f"📊 [AI Generation] Found {len(vendor_history)} previous assessments for vendor")
        
        # Get reference questions
        logger.info(f"🔎 [AI Generation] Fetching reference questions from database...")
        logger.info(f"🔎 [AI Generation] Search criteria - Framework: {framework}, Category: {category}, Domain: {domain or 'Any'}, Control: {control or 'Any'}")
        reference_questions = self._get_reference_questions(
            framework=framework,
            category=category,
            domain=domain,
            control=control,
            organization=organization
        )
        logger.info(f"✅ [AI Generation] Found {len(reference_questions)} reference questions from database")
        
        # Build AI context
        logger.info(f"🔨 [AI Generation] Building AI prompt context...")
        context = self._build_context(
            template_name=template_name,
            vendor=vendor,
            framework=framework,
            category=category,
            domain=domain,
            control=control,
            vendor_history=vendor_history,
            reference_questions=reference_questions,
            additional_context=additional_context
        )
        logger.info(f"📏 [AI Generation] Prompt length: {len(context)} characters")
        logger.info(f"📝 [AI Generation] Prompt preview (first 500 chars): {context[:500]}...")
        logger.info(f"📝 [AI Generation] Prompt preview (last 300 chars): ...{context[-300:]}")
        
        # Call Ollama
        # Call AI API based on provider
        if self.ai_provider == 'ollama_cloud' and self.ollama_cloud_api_key:
            logger.info(f"🤖 [AI Generation] Calling Ollama Cloud API (model: {self.ollama_cloud_model})...")
            logger.info(f"⏱️  [AI Generation] This should take 10-30 seconds (cloud API with 671B model)...")
            ai_response = self._call_ollama_cloud(context)
        elif self.ai_provider == 'groq' and self.groq_api_key:
            logger.info(f"🤖 [AI Generation] Calling Groq Cloud API (model: {self.groq_model})...")
            logger.info(f"⏱️  [AI Generation] This should take 3-10 seconds (Groq is very fast!)...")
            ai_response = self._call_cloud_api(
                api_url=self.groq_api_url,
                api_key=self.groq_api_key,
                model=self.groq_model,
                prompt=context,
                provider_name="Groq"
            )
        else:
            # Fallback to local Ollama
            logger.info(f"🤖 [AI Generation] Calling Local Ollama API (model: {self.ollama_model})...")
            logger.info(f"⏱️  [AI Generation] This may take 30-120 seconds (local CPU)...")
            ai_response = self._call_ollama(context)
        logger.info(f"✅ [AI Generation] Received response from Ollama ({len(ai_response)} characters)")
        
        # Parse and validate response
        logger.info(f"🔍 [AI Generation] Parsing AI response...")
        template_data = self._parse_ai_response(ai_response)
        logger.info(f"✅ [AI Generation] Parsed successfully: {len(template_data.get('questions', []))} questions generated")
        
        # Log framework usage in generated questions
        frameworks_used = set()
        for q in template_data.get('questions', []):
            if q.get('domain'):
                frameworks_used.add(f"Domain: {q.get('domain')}")
            if q.get('control'):
                frameworks_used.add(f"Control: {q.get('control')}")
        
        if frameworks_used:
            logger.info(f"📋 [AI Generation] Generated questions reference: {', '.join(list(frameworks_used)[:5])}")
        
        return template_data
    
    def _get_vendor_history(self, vendor: Vendor, organization: Organization) -> List[Dict]:
        """Get vendor's previous assessment history."""
        # Filter by vendor (which already belongs to the organization)
        # No need to filter by organization since vendor is already scoped to organization
        assessments = Assessment.objects.filter(
            vendor=vendor,
            vendor__organization=organization
        ).select_related('questionnaire', 'vendor').order_by('-created_at')[:5]
        
        history = []
        for assessment in assessments:
            try:
                questionnaire_title = assessment.questionnaire.title if assessment.questionnaire else 'N/A'
            except Exception:
                questionnaire_title = 'N/A'
            
            history.append({
                'questionnaire_title': questionnaire_title,
                'status': assessment.status,
                'risk_score': float(assessment.risk_score),
                'compliance_score': float(assessment.compliance_score),
                'created_at': assessment.created_at.isoformat() if assessment.created_at else None,
            })
        
        return history
    
    def _get_reference_questions(
        self,
        framework: str,
        category: str,
        organization: Organization,
        domain: str = '',
        control: str = ''
    ) -> List[Dict]:
        """
        Get reference questions from database.
        Priority:
        1. Same framework + category + domain + control (if provided)
        2. Same framework + category
        3. Same framework
        4. Same organization
        """
        questions = []
        
        # Build base filters
        base_filters = {
            'organization': organization
        }
        if framework:
            base_filters['framework'] = framework
        if category:
            base_filters['category'] = category
        if domain:
            base_filters['domain'] = domain
        if control:
            base_filters['control'] = control
        
        # Priority 1: All filters match (framework + category + domain + control)
        if framework and category:
            setup_questions_p1 = SetupQuestion.objects.filter(**base_filters).order_by('-created_at')[:15]
        else:
            setup_questions_p1 = SetupQuestion.objects.none()
        
        if framework and category:
            template_filters = {
                'template__framework': framework,
                'category': category,
                'template__organization': organization
            }
            if domain:
                template_filters['domain'] = domain
            if control:
                template_filters['control'] = control
            template_questions_p1 = Question.objects.filter(**template_filters).select_related('template').order_by('-created_at')[:15]
        else:
            template_questions_p1 = Question.objects.none()
        
        # Priority 2: Framework + category (without domain/control if they were specified)
        if framework and category:
            p2_filters = {
                'framework': framework,
                'category': category,
                'organization': organization
            }
            # Exclude questions that match domain/control if they were specified
            if domain or control:
                exclude_q = Q()
                if domain:
                    exclude_q |= Q(domain=domain)
                if control:
                    exclude_q |= Q(control=control)
                setup_questions_p2 = SetupQuestion.objects.filter(**p2_filters).exclude(exclude_q).order_by('-created_at')[:10]
            else:
                setup_questions_p2 = SetupQuestion.objects.filter(**p2_filters).order_by('-created_at')[:10]
        else:
            setup_questions_p2 = SetupQuestion.objects.none()
        
        # Priority 2: Template questions - same framework (excluding priority 1)
        if framework:
            p2_template_filters = {
                'template__framework': framework,
                'template__organization': organization
            }
            exclude_q = Q()
            if category:
                exclude_q |= Q(category=category)
            if domain:
                exclude_q |= Q(domain=domain)
            if control:
                exclude_q |= Q(control=control)
            if exclude_q:
                template_questions_p2 = Question.objects.filter(**p2_template_filters).exclude(exclude_q).select_related('template').order_by('-created_at')[:10]
            else:
                template_questions_p2 = Question.objects.filter(**p2_template_filters).select_related('template').order_by('-created_at')[:10]
        else:
            template_questions_p2 = Question.objects.none()
        
        # Priority 3: Same organization
        setup_questions_p3 = SetupQuestion.objects.filter(
            organization=organization
        ).exclude(
            Q(framework=framework)
        ).order_by('-created_at')[:5]
        
        template_questions_p3 = Question.objects.filter(
            template__organization=organization
        ).exclude(
            template__framework=framework
        ).select_related('template').order_by('-created_at')[:5]
        
        # Log what we found at each priority level
        logger.info(f"📚 [Reference Questions] Priority 1 (Exact match): SetupQuestions={setup_questions_p1.count()}, TemplateQuestions={template_questions_p1.count()}")
        logger.info(f"📚 [Reference Questions] Priority 2 (Framework+Category): SetupQuestions={setup_questions_p2.count()}, TemplateQuestions={template_questions_p2.count()}")
        logger.info(f"📚 [Reference Questions] Priority 3 (Organization): SetupQuestions={setup_questions_p3.count()}, TemplateQuestions={template_questions_p3.count()}")
        
        # Convert to dict format
        all_questions = list(setup_questions_p1) + list(template_questions_p1) + \
                       list(setup_questions_p2) + list(template_questions_p2) + \
                       list(setup_questions_p3) + list(template_questions_p3)
        
        for q in all_questions:
            if len(questions) >= 30:  # Limit to 30 questions
                break
            
            # Determine source and framework
            if hasattr(q, 'framework'):
                source = "SetupQuestion"
                q_framework = q.framework
            else:
                source = "TemplateQuestion"
                q_framework = q.template.framework if hasattr(q, 'template') else 'Unknown'
            
            # Log first few questions with details
            if len(questions) < 5:
                logger.info(f"📝 [Reference Question {len(questions)+1}] Framework: {q_framework}, Domain: {getattr(q, 'domain', 'N/A')}, Control: {getattr(q, 'control', 'N/A')}, Source: {source}")
                logger.info(f"   Question: {q.question_text[:80]}...")
            
            question_dict = {
                'question_text': q.question_text,
                'question_type': q.question_type,
                'category': getattr(q, 'category', ''),
                'domain': getattr(q, 'domain', ''),
                'control': getattr(q, 'control', ''),
                'weightage': float(q.weightage),
                'is_required': q.is_required,
                'framework': q_framework,
                'source': source
            }
            
            # Avoid duplicates
            if question_dict not in questions:
                questions.append(question_dict)
        
        return questions[:30]  # Return max 30 questions
    
    def _build_context(
        self,
        template_name: str,
        vendor: Vendor,
        framework: str,
        category: str,
        vendor_history: List[Dict],
        reference_questions: List[Dict],
        domain: str = '',
        control: str = '',
        additional_context: Optional[str] = None
    ) -> str:
        """Build the AI prompt context."""
        
        # Vendor information (condensed to reduce prompt size)
        vendor_info = f"Vendor: {vendor.company_name} ({vendor.domain_name}), Category: {vendor.project_category or 'N/A'}, Industry: {vendor.industry_category or 'N/A'}, Risk: {vendor.risk_level}"
        
        # Vendor history (condensed - skip if not critical)
        history_text = ""  # Skip vendor history to reduce prompt size
        
        # Reference questions (limit to top 2 to minimize prompt size)
        questions_text = ""
        logger.info(f"📤 [Prompt Building] Using {min(2, len(reference_questions))} reference questions in prompt")
        for i, q in enumerate(reference_questions[:2], 1):  # Only 2 examples for speed
            # Truncate long questions to 60 chars
            q_text = q['question_text'][:60] + "..." if len(q['question_text']) > 60 else q['question_text']
            questions_text += f"{i}. {q_text}\n"
            logger.info(f"📤 [Prompt Example {i}] Framework: {q.get('framework', 'N/A')}, Domain: {q.get('domain', 'N/A')}, Control: {q.get('control', 'N/A')}")
        
        # Additional context
        context_text = ""
        if additional_context:
            context_text = f"\nAdditional Context:\n{additional_context}\n"
        
        # Build full prompt (ultra-optimized for speed)
        domain_text = f"Domain: {domain}\n" if domain else ""
        control_text = f"Control: {control}\n" if control else ""
        
        prompt = f"""Generate 5 vendor assessment questions as JSON.

Template: {template_name}
Framework: {framework or 'Custom'}
Category: {category}
{domain_text}{control_text}Vendor: {vendor.company_name}

Examples:
{questions_text[:300]}  # Limit to 300 chars

Generate 5 questions. Types: yes_no, yes_no_partial, evidence_based, file_upload. Weightages: 0.5, 1.0, 1.5, 2.0.

Return JSON only:
{{
    "name": "{template_name}",
    "description": "Template description",
    "questions": [
        {{
            "question_text": "Question text",
            "question_type": "yes_no|yes_no_partial|multi_select|file_upload|evidence_based",
            "domain": "Domain identifier (optional)",
            "control": "Control identifier (optional)",
            "weightage": 1.0,
            "is_required": true,
            "order": 1
        }}
    ]
}}

IMPORTANT: Return ONLY the JSON object, no additional text or markdown formatting."""
        
        return prompt
    
    def _call_ollama(self, prompt: str) -> str:
        """Call Ollama API to generate template."""
        try:
            url = f"{self.ollama_base_url}/api/generate"
            
            payload = {
                "model": self.ollama_model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "top_p": 0.9,
                    "num_predict": 800,  # Reduced to 800 for faster generation of 5 questions
                }
            }
            
            logger.info(f"📤 [Ollama Local] Sending request to: {url}")
            logger.info(f"📤 [Ollama Local] Model: {self.ollama_model}")
            logger.info(f"📤 [Ollama Local] Prompt length: {len(prompt)} characters")
            
            response = requests.post(
                url,
                json=payload,
                timeout=120  # 120 second timeout (2 minutes) - reduced to prevent gateway timeout
            )
            
            response.raise_for_status()
            result = response.json()
            
            # Extract the response text
            if 'response' in result:
                ai_response = result['response']
                logger.info(f"✅ [Ollama API] Call successful! Response length: {len(ai_response)} characters")
                logger.info(f"📊 [Ollama API] Total duration: {result.get('total_duration', 0) / 1e9:.2f}s, Eval duration: {result.get('eval_duration', 0) / 1e9:.2f}s")
                logger.info(f"📥 [Ollama API] Response preview (first 500 chars): {ai_response[:500]}...")
                logger.info(f"📥 [Ollama API] Response preview (last 300 chars): ...{ai_response[-300:]}")
                return ai_response
            else:
                raise ValueError("Invalid response format from Ollama")
                
        except requests.exceptions.ConnectionError:
            logger.error("Failed to connect to Ollama. Is Ollama running?")
            raise ConnectionError(
                "Cannot connect to Ollama service. Please ensure Ollama is running on "
                f"{self.ollama_base_url}"
            )
        except requests.exceptions.Timeout:
            logger.error("Ollama request timed out after 180 seconds")
            raise TimeoutError(
                "AI generation timed out. The prompt may be too long or the model is taking too long. "
                "Please try again with a shorter additional context, or contact support if the issue persists."
            )
        except requests.exceptions.RequestException as e:
            logger.error(f"Ollama request failed: {str(e)}")
            error_msg = str(e)
            # Check if it's a memory error
            if "memory" in error_msg.lower() or "500" in error_msg:
                raise ValueError(
                    "AI generation failed due to insufficient memory. "
                    "The model requires more RAM than is currently available. "
                    "Please try using a smaller model (llama3.2:3b) or free up system memory."
                )
            raise ValueError(f"AI generation failed: {error_msg}")
    
    def _call_ollama_cloud(self, prompt: str) -> str:
        """Call Ollama Cloud API for fast generation with powerful models."""
        try:
            headers = {
                "Authorization": f"Bearer {self.ollama_cloud_api_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": self.ollama_cloud_model,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are an expert in vendor risk assessment and security compliance. Generate precise, actionable questions in valid JSON format only. Return ONLY the JSON object, no additional text or markdown."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                "stream": False
            }
            
            logger.info(f"📤 [Ollama Cloud] Sending request (model: {self.ollama_cloud_model})...")
            logger.info(f"📤 [Ollama Cloud] Request URL: {self.ollama_cloud_api_url}")
            logger.info(f"📤 [Ollama Cloud] Prompt length: {len(prompt)} characters")
            
            response = requests.post(
                self.ollama_cloud_api_url,
                headers=headers,
                json=payload,
                timeout=120  # 120 second timeout for large models
            )
            
            response.raise_for_status()
            result = response.json()
            
            # Extract response from Ollama format
            if 'message' in result:
                content = result['message'].get('content', '')
                if content:
                    logger.info(f"✅ [Ollama Cloud] Call successful! Response length: {len(content)} characters")
                    logger.info(f"📥 [Ollama Cloud] Response preview (first 500 chars): {content[:500]}...")
                    logger.info(f"📥 [Ollama Cloud] Response preview (last 300 chars): ...{content[-300:]}")
                    return content
            
            raise ValueError("Invalid response format from Ollama Cloud API")
                
        except requests.exceptions.ConnectionError:
            logger.error("Failed to connect to Ollama Cloud API")
            raise ConnectionError(
                "Cannot connect to Ollama Cloud API. Please check your internet connection."
            )
        except requests.exceptions.Timeout:
            logger.error("Ollama Cloud API request timed out")
            raise TimeoutError(
                "Ollama Cloud API request timed out. Please try again."
            )
        except requests.exceptions.HTTPError as e:
            logger.error(f"Ollama Cloud API HTTP error: {str(e)}")
            if e.response.status_code == 401:
                raise ValueError("Invalid Ollama Cloud API key. Please check your credentials at ollama.com/settings/keys")
            elif e.response.status_code == 404:
                raise ValueError(f"Model '{self.ollama_cloud_model}' not found on Ollama Cloud.")
            raise ValueError(f"Ollama Cloud API error: {str(e)}")
        except requests.exceptions.RequestException as e:
            logger.error(f"Ollama Cloud API request failed: {str(e)}")
            raise ValueError(f"AI generation failed: {str(e)}")
    
    def _call_cloud_api(self, api_url: str, api_key: str, model: str, prompt: str, provider_name: str = "Cloud") -> str:
        """Call OpenAI-compatible Cloud API (Groq, Together AI, etc.) for faster generation."""
        try:
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": model,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are an expert in vendor risk assessment and security compliance. Generate precise, actionable questions in valid JSON format only. Return ONLY the JSON object, no additional text."
                    },
                    {
                        "role": "user", 
                        "content": prompt
                    }
                ],
                "max_tokens": 2500,
                "temperature": 0.7,
                "top_p": 0.9
            }
            
            logger.info(f"📤 [{provider_name}] Sending request to API...")
            
            response = requests.post(
                api_url,
                headers=headers,
                json=payload,
                timeout=60  # 60 second timeout (cloud is fast)
            )
            
            response.raise_for_status()
            result = response.json()
            
            # Extract response from OpenAI-compatible format
            if 'choices' in result and len(result['choices']) > 0:
                content = result['choices'][0].get('message', {}).get('content', '')
                if content:
                    logger.info(f"✅ [{provider_name}] Call successful! Response length: {len(content)} characters")
                    usage = result.get('usage', {})
                    logger.info(f"📊 [{provider_name}] Tokens - Prompt: {usage.get('prompt_tokens', 0)}, Completion: {usage.get('completion_tokens', 0)}")
                    return content
            
            raise ValueError(f"Invalid response format from {provider_name} API")
                
        except requests.exceptions.ConnectionError:
            logger.error(f"Failed to connect to {provider_name} API")
            raise ConnectionError(
                f"Cannot connect to {provider_name} API. Please check your internet connection."
            )
        except requests.exceptions.Timeout:
            logger.error(f"{provider_name} API request timed out")
            raise TimeoutError(
                f"{provider_name} API request timed out. Please try again."
            )
        except requests.exceptions.HTTPError as e:
            logger.error(f"{provider_name} API HTTP error: {str(e)}")
            if e.response.status_code == 401:
                raise ValueError(f"Invalid {provider_name} API key. Please check your API credentials.")
            elif e.response.status_code == 429:
                raise ValueError(f"{provider_name} API rate limit exceeded. Please try again later.")
            elif e.response.status_code == 503:
                raise ValueError(f"{provider_name} API service temporarily unavailable. Please try again.")
            raise ValueError(f"{provider_name} API error: {str(e)}")
        except requests.exceptions.RequestException as e:
            logger.error(f"{provider_name} API request failed: {str(e)}")
            raise ValueError(f"AI generation failed: {str(e)}")
    
    def _parse_ai_response(self, response_text: str) -> Dict[str, Any]:
        """Parse and validate AI response."""
        logger.info(f"🔍 [Parse] Starting to parse response (length: {len(response_text)} chars)")
        
        # Clean the response - remove markdown code blocks if present
        cleaned_response = response_text.strip()
        logger.info(f"🔍 [Parse] After strip: {len(cleaned_response)} chars")
        
        # Remove markdown code blocks
        if cleaned_response.startswith("```json"):
            cleaned_response = cleaned_response[7:]
            logger.info("🔍 [Parse] Removed ```json prefix")
        elif cleaned_response.startswith("```"):
            cleaned_response = cleaned_response[3:]
            logger.info("🔍 [Parse] Removed ``` prefix")
        
        if cleaned_response.endswith("```"):
            cleaned_response = cleaned_response[:-3]
            logger.info("🔍 [Parse] Removed ``` suffix")
        
        cleaned_response = cleaned_response.strip()
        logger.info(f"🔍 [Parse] Final cleaned length: {len(cleaned_response)} chars")
        logger.info(f"🔍 [Parse] First 200 chars of cleaned: {cleaned_response[:200]}...")
        logger.info(f"🔍 [Parse] Last 200 chars of cleaned: ...{cleaned_response[-200:]}")
        
        try:
            data = json.loads(cleaned_response)
            logger.info(f"✅ [Parse] Successfully parsed JSON")
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse AI response as JSON: {str(e)}")
            logger.error(f"Response text: {response_text[:500]}")
            raise ValueError(f"Invalid JSON response from AI: {str(e)}")
        
        # Validate structure
        if not isinstance(data, dict):
            raise ValueError("AI response must be a JSON object")
        
        # Ensure name is set (use provided template_name if AI didn't return it)
        if 'name' not in data or not data['name']:
            raise ValueError("AI response must include 'name' field")
        
        if 'questions' not in data:
            raise ValueError("AI response must include 'questions' field")
        
        if not isinstance(data['questions'], list):
            raise ValueError("'questions' must be a list")
        
        if len(data['questions']) < 3:
            raise ValueError("Template must have at least 3 questions")
        
        if len(data['questions']) > 50:
            raise ValueError("Template cannot have more than 50 questions")
        
        # Validate each question
        valid_question_types = ['yes_no', 'yes_no_partial', 'multi_select', 'file_upload', 'evidence_based']
        for i, question in enumerate(data['questions']):
            if not isinstance(question, dict):
                raise ValueError(f"Question {i+1} must be an object")
            
            if 'question_text' not in question or not question['question_text']:
                raise ValueError(f"Question {i+1} must have 'question_text'")
            
            if 'question_type' not in question or question['question_type'] not in valid_question_types:
                raise ValueError(f"Question {i+1} must have valid 'question_type'")
            
            if 'weightage' in question:
                try:
                    weightage = float(question['weightage'])
                    if weightage not in [0.5, 1.0, 1.5, 2.0]:
                        # Round to nearest valid value
                        question['weightage'] = round(weightage * 2) / 2
                        if question['weightage'] < 0.5:
                            question['weightage'] = 0.5
                        elif question['weightage'] > 2.0:
                            question['weightage'] = 2.0
                except (ValueError, TypeError):
                    question['weightage'] = 1.0
            else:
                question['weightage'] = 1.0
            
            if 'is_required' not in question:
                question['is_required'] = True
            
            if 'order' not in question:
                question['order'] = i + 1
        
        # Set default description if missing
        if 'description' not in data:
            data['description'] = f"AI-generated template for {data['name']}"
        
        # Log successful generation with details
        logger.info(
            f"✅ [AI Generation] Template generated successfully: '{data.get('name', 'Unknown')}' "
            f"with {len(data.get('questions', []))} questions"
        )
        
        # Log each generated question
        for i, q in enumerate(data.get('questions', []), 1):
            logger.info(f"   Q{i}: {q.get('question_text', '')[:60]}... (Type: {q.get('question_type', 'N/A')}, Domain: {q.get('domain', 'N/A')}, Control: {q.get('control', 'N/A')})")
        
        return data
    
    def save_template(
        self,
        template_data: Dict[str, Any],
        organization: Organization,
        framework: str = '',
        category: str = 'custom',
        created_by=None
    ) -> QuestionTemplate:
        """
        Save generated template to database.
        
        Args:
            template_data: Template data from AI
            organization: Organization instance
            framework: Framework for the template (optional, can be in template_data)
            category: Category for the template (optional, can be in template_data)
            created_by: User who created the template
            
        Returns:
            Created QuestionTemplate instance
        """
        from django.db import transaction
        
        # Get framework and category from template_data or parameters
        framework = template_data.get('framework', framework)
        category = template_data.get('category', category)
        
        with transaction.atomic():
            # Create template
            template = QuestionTemplate.objects.create(
                name=template_data['name'],
                description=template_data.get('description', ''),
                framework=framework,
                category=category,
                scope='organization',
                organization=organization,
                is_active=True
            )
            
            # Create questions
            for q_data in template_data['questions']:
                Question.objects.create(
                    template=template,
                    question_text=q_data['question_text'],
                    question_type=q_data['question_type'],
                    domain=q_data.get('domain', ''),
                    control=q_data.get('control', ''),
                    weightage=q_data.get('weightage', 1.0),
                    is_required=q_data.get('is_required', True),
                    order=q_data.get('order', 0)
                )
            
            return template

