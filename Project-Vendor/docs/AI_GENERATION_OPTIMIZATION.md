# AI Template Generation - Optimization & RAG Consideration

## Issue Fixed

**Problem:** Gunicorn worker timeout (120s) was killing requests before Ollama (180s timeout) could finish.

**Solution Applied:**
1. Increased Gunicorn timeout: 120s → 240s (4 minutes)
2. Further optimized prompt:
   - Reduced reference questions: 5 → 3 examples
   - Truncated question text to 80 characters
   - Simplified prompt structure
   - Reduced num_predict: 1500 → 1000 tokens

## Current Configuration

- **Gunicorn Timeout:** 240 seconds
- **Ollama Timeout:** 180 seconds  
- **Questions Generated:** 7
- **Reference Examples:** 3
- **Token Limit:** 1000

## RAG (Retrieval Augmented Generation) - Alternative Approach

### What is RAG?

RAG combines:
- **Retrieval:** Find relevant questions from database
- **Augmentation:** Add context to prompt
- **Generation:** Use AI to create new questions

### Benefits of RAG for This Use Case

1. **Faster Generation:** Smaller prompts = faster responses
2. **Better Quality:** Uses actual organization questions as context
3. **Consistency:** Matches existing question style better
4. **Reduced Timeout Risk:** Shorter prompts = less chance of timeout

### Current Implementation (Simplified RAG)

We're already doing a basic form of RAG:
- ✅ Retrieving reference questions from database
- ✅ Using them as examples in prompt
- ✅ Generating new questions based on examples

### Full RAG Implementation (If Needed)

If timeouts persist, we could implement:

1. **Semantic Search:** Use embeddings to find most similar questions
2. **Question Clustering:** Group similar questions
3. **Template-Based Generation:** Use templates with AI filling gaps
4. **Two-Stage Generation:**
   - Stage 1: Generate question topics (fast)
   - Stage 2: Expand topics to full questions (fast)

### When to Consider Full RAG

- If generation still times out after current optimizations
- If you need to generate 20+ questions
- If you want better question quality/matching
- If you have many reference questions (100+)

## Current Status

After fixes:
- ✅ Gunicorn timeout increased
- ✅ Prompt optimized
- ✅ Token limit reduced
- ✅ Should complete in 60-90 seconds

## Testing

Test generation:
1. Go to `/dashboard/templates/`
2. Click "Generate with AI"
3. Fill form (keep additional context short)
4. Should complete in 1-2 minutes

## Monitoring

Watch for timeouts:
```bash
tail -f logs/gunicorn-error.log | grep -i timeout
tail -f logs/django.log | grep -i "ai_chatbot\|ollama"
```

## If Still Timing Out

1. **Check Ollama:** `curl http://localhost:11434/api/tags`
2. **Check Memory:** `free -h`
3. **Check Load:** `htop`
4. **Consider Async:** Move to Celery task (background processing)
5. **Consider RAG:** Implement semantic search for better context

## Async Solution (Future Enhancement)

For better UX, we could make this async:

1. User clicks "Generate"
2. API returns immediately with task ID
3. Celery task processes in background
4. Frontend polls for completion
5. Shows result when ready

This would:
- Eliminate timeout issues
- Better user experience
- Allow longer generation times
- Support progress updates

