"""
Script to import questions from Excel file to SetupQuestion model.
Run this from project root: python import_questions.py
"""
import os
import sys
import django

# Setup Django
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from question_templates.services.setup_question_service import SetupQuestionService

def main():
    # Excel file path
    excel_file = 'Questionnaires- To External Vendors.xlsx'
    
    if not os.path.exists(excel_file):
        print(f'Error: File not found: {excel_file}')
        print(f'Current directory: {os.getcwd()}')
        return
    
    print(f'Importing questions from: {excel_file}')
    print('This may take a few moments...\n')
    
    try:
        with open(excel_file, 'rb') as f:
            # Import without organization (will be None, meaning global)
            created_count, updated_count, errors = SetupQuestionService.import_from_excel(f, None)
            
            print('\n' + '='*50)
            print('Import Summary:')
            print('='*50)
            print(f'Created: {created_count} questions')
            print(f'Updated: {updated_count} questions')
            print(f'Errors: {len(errors)}')
            
            if errors:
                print('\nErrors encountered:')
                for error in errors[:10]:  # Show first 10 errors
                    print(f'  - {error}')
                if len(errors) > 10:
                    print(f'  ... and {len(errors) - 10} more errors')
            else:
                print('\nAll questions imported successfully!')
            
            print('\n' + '='*50)
            print(f'Total questions processed: {created_count + updated_count}')
            print('='*50)
            
    except Exception as e:
        print(f'\nError importing file: {str(e)}')
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    main()

