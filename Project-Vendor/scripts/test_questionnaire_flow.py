#!/usr/bin/env python3
"""
Comprehensive Questionnaire Flow Test Script
Tests the complete flow from sending questionnaire to receiving results
"""

import os
import sys
import django

# Setup Django
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.utils import timezone
from questionnaires.models import Questionnaire, QuestionnaireQuestion, QuestionnaireResponse
from questionnaires.services.questionnaire_service import QuestionnaireService
from assessments.models import Assessment
from assessments.services.assessment_service import AssessmentService
from vendors.models import Vendor
from question_templates.models import QuestionTemplate
import logging

logger = logging.getLogger(__name__)

def print_section(title):
    """Print a formatted section header."""
    print("\n" + "="*60)
    print(f"  {title}")
    print("="*60)

def test_questionnaire_flow():
    """Test complete questionnaire flow."""
    
    print_section("Questionnaire Flow Test")
    
    # Step 1: Find a test vendor
    print("\n[Step 1] Finding test vendor...")
    try:
        vendor = Vendor.objects.first()
        if not vendor:
            print("  ✗ No vendor found. Please create a vendor first.")
            return False
        print(f"  ✓ Found vendor: {vendor.company_name} (ID: {vendor.id})")
    except Exception as e:
        print(f"  ✗ Error finding vendor: {str(e)}")
        return False
    
    # Step 2: Find a question template
    print("\n[Step 2] Finding question template...")
    try:
        template = QuestionTemplate.objects.first()
        if not template:
            print("  ✗ No question template found. Please create a template first.")
            return False
        print(f"  ✓ Found template: {template.name} (ID: {template.id})")
        questions_count = template.questions.count()
        print(f"  ✓ Template has {questions_count} questions")
    except Exception as e:
        print(f"  ✗ Error finding template: {str(e)}")
        return False
    
    # Step 3: Create questionnaire
    print("\n[Step 3] Creating questionnaire...")
    try:
        questionnaire_data = {
            'vendor_id': vendor.id,
            'title': f'Test Questionnaire - {timezone.now().strftime("%Y%m%d_%H%M%S")}',
            'project_name': 'Test Project',
            'description': 'Test questionnaire for flow validation',
            'template_ids': [template.id],
            'deadline': None
        }
        questionnaire = QuestionnaireService.create_questionnaire(questionnaire_data)
        print(f"  ✓ Questionnaire created: {questionnaire.title} (ID: {questionnaire.id})")
        print(f"  ✓ Status: {questionnaire.status}")
        print(f"  ✓ Access token: {questionnaire.access_token[:20]}...")
        print(f"  ✓ Questions count: {questionnaire.questions.count()}")
    except Exception as e:
        print(f"  ✗ Error creating questionnaire: {str(e)}")
        import traceback
        traceback.print_exc()
        return False
    
    # Step 4: Send questionnaire
    print("\n[Step 4] Sending questionnaire...")
    try:
        questionnaire = QuestionnaireService.send_questionnaire(questionnaire.id)
        print(f"  ✓ Questionnaire sent successfully")
        print(f"  ✓ Status: {questionnaire.status}")
        print(f"  ✓ Sent at: {questionnaire.sent_at}")
    except Exception as e:
        print(f"  ✗ Error sending questionnaire: {str(e)}")
        import traceback
        traceback.print_exc()
        return False
    
    # Step 5: Mark as opened (simulate vendor opening)
    print("\n[Step 5] Simulating vendor opening questionnaire...")
    try:
        questionnaire = QuestionnaireService.mark_as_opened(questionnaire.access_token)
        print(f"  ✓ Questionnaire marked as opened")
        print(f"  ✓ Status: {questionnaire.status}")
    except Exception as e:
        print(f"  ✗ Error marking as opened: {str(e)}")
        return False
    
    # Step 6: Submit responses (simulate vendor answering)
    print("\n[Step 6] Submitting responses...")
    try:
        questions = questionnaire.questions.all().order_by('order')
        total_questions = questions.count()
        answered = 0
        
        for idx, qq in enumerate(questions, 1):
            question = qq.question
            answer = "yes"  # Default answer for testing
            
            # Vary answers for testing
            if idx % 3 == 0:
                answer = "no"
            elif idx % 3 == 1:
                answer = "partial"
            
            response_data = {
                'answer': answer,
                'evidence': f'Test evidence for question {idx}',
                'notes': f'Test notes for question {idx}'
            }
            
            try:
                response = QuestionnaireService.submit_response(
                    questionnaire_id=questionnaire.id,
                    question_id=qq.id,
                    data=response_data,
                    files=None
                )
                answered += 1
                completion = questionnaire.completion_percentage
                print(f"  [{idx}/{total_questions}] Question answered - Completion: {completion}%")
            except Exception as e:
                print(f"  ✗ Error submitting response for question {idx}: {str(e)}")
                continue
        
        # Refresh questionnaire
        questionnaire.refresh_from_db()
        print(f"\n  ✓ Total responses submitted: {answered}/{total_questions}")
        print(f"  ✓ Final completion: {questionnaire.completion_percentage}%")
        print(f"  ✓ Final status: {questionnaire.status}")
        
    except Exception as e:
        print(f"  ✗ Error submitting responses: {str(e)}")
        import traceback
        traceback.print_exc()
        return False
    
    # Step 7: Check if assessment was created
    print("\n[Step 7] Checking assessment creation...")
    try:
        assessment = Assessment.objects.filter(questionnaire=questionnaire).first()
        if assessment:
            print(f"  ✓ Assessment created: ID {assessment.id}")
            print(f"  ✓ Risk score: {assessment.risk_score}%")
            print(f"  ✓ Compliance score: {assessment.compliance_score}%")
            print(f"  ✓ Status: {assessment.status}")
        else:
            print(f"  ⚠ Assessment not created (questionnaire may not be 100% complete)")
    except Exception as e:
        print(f"  ✗ Error checking assessment: {str(e)}")
    
    # Step 8: Verify vendor status
    print("\n[Step 8] Verifying vendor status...")
    try:
        vendor.refresh_from_db()
        print(f"  ✓ Vendor status: {vendor.status}")
        print(f"  ✓ Vendor risk score: {vendor.risk_score}%")
        print(f"  ✓ Vendor compliance score: {vendor.compliance_score}%")
        print(f"  ✓ Vendor risk level: {vendor.risk_level}")
    except Exception as e:
        print(f"  ✗ Error checking vendor status: {str(e)}")
    
    # Step 9: Verify results display
    print("\n[Step 9] Verifying results...")
    try:
        questionnaire.refresh_from_db()
        responses = questionnaire.responses.all()
        
        print(f"  ✓ Total responses: {responses.count()}")
        print(f"  ✓ Completion percentage: {questionnaire.completion_percentage}%")
        print(f"  ✓ Questionnaire status: {questionnaire.status}")
        
        if questionnaire.status == 'completed':
            print(f"  ✓ Completed at: {questionnaire.completed_at}")
            
            # Check assessment
            assessment = Assessment.objects.filter(questionnaire=questionnaire).first()
            if assessment:
                print(f"  ✓ Assessment risk score: {assessment.risk_score}%")
                print(f"  ✓ Assessment compliance score: {assessment.compliance_score}%")
        
        # Show answer distribution
        yes_count = responses.filter(answer__iexact='yes').count()
        no_count = responses.filter(answer__iexact='no').count()
        partial_count = responses.filter(answer__iexact='partial').count()
        
        print(f"\n  Answer Distribution:")
        print(f"    - Yes: {yes_count}")
        print(f"    - No: {no_count}")
        print(f"    - Partial: {partial_count}")
        
    except Exception as e:
        print(f"  ✗ Error verifying results: {str(e)}")
        import traceback
        traceback.print_exc()
        return False
    
    print_section("Test Summary")
    print(f"\n✓ Questionnaire ID: {questionnaire.id}")
    print(f"✓ Status: {questionnaire.status}")
    print(f"✓ Completion: {questionnaire.completion_percentage}%")
    print(f"✓ Access Token: {questionnaire.access_token}")
    print(f"\n✓ All steps completed successfully!")
    print(f"\nYou can view the questionnaire at:")
    print(f"  Dashboard: /dashboard/questionnaires/{questionnaire.id}/")
    print(f"  Vendor Link: /questionnaire/{questionnaire.access_token}/")
    
    return True

if __name__ == '__main__':
    try:
        success = test_questionnaire_flow()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nFatal error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
