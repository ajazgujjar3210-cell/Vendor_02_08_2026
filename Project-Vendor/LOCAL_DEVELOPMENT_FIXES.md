# Local Development Configuration Fixes

## Issues Found and Fixed

### 🔴 **Critical Issue: EMAIL_BASE_URL Configuration**

**Problem:**
- The `.env` file had `EMAIL_BASE_URL=http://www.cxoc-vendor.com` (production URL)
- When creating an organization, invitation emails contained links pointing to the production server
- When users clicked the link, they were trying to access it on `localhost:8000`, causing "Invalid or expired invitation token" errors
- The token exists in your local database, but the link was pointing to production

**Fix Applied:**
- ✅ Updated `EMAIL_BASE_URL` to `http://localhost:8000` in `.env` file
- ✅ New invitation emails will now contain correct localhost links

### 🔴 **Critical Issue: Security Settings for Local Development**

**Problem:**
- `DEBUG=False` was set (should be `True` for local development)
- `SECURE_SSL_REDIRECT=True` was enabled (requires HTTPS, which localhost doesn't have)
- `SESSION_COOKIE_SECURE=True` and `CSRF_COOKIE_SECURE=True` were enabled (require HTTPS)

**Fix Applied:**
- ✅ Set `DEBUG=True` for local development
- ✅ Disabled `SECURE_SSL_REDIRECT=False` for localhost
- ✅ Disabled secure cookie flags for local development

## Current Configuration Status

✅ **EMAIL_BASE_URL**: `http://localhost:8000` (correct for local development)
✅ **DEBUG**: `True` (correct for local development)
✅ **Security Settings**: Disabled for localhost (correct)

## What You Need to Do Next

### 1. **Restart Django Server**
After updating the `.env` file, you need to restart your Django server for changes to take effect:

```powershell
# Stop the current Django server (close the PowerShell window or use Ctrl+C)
# Then restart using:
.\start_services.ps1
```

### 2. **Test Organization Invitation**
1. Create a new organization from super admin
2. Check the invitation email - the link should now point to `http://localhost:8000/signup/?token=...`
3. Click the link - it should work correctly now

### 3. **For Existing Organizations**
If you have existing organizations with invitation tokens:
- The tokens are still valid in your local database
- You can manually construct the URL: `http://localhost:8000/signup/?token=<token>`
- Or resend the invitation from the admin panel (it will now use the correct localhost URL)

## Additional Notes

### Organization Invitation Token Behavior
- Organization invitations **do not expire** based on time
- They only become invalid if:
  - The token doesn't exist in the database
  - The invitation has already been accepted (`invitation_accepted_at` is set)
- The error message "Invalid or expired invitation token" is slightly misleading - it should say "Invalid invitation token" for organization invitations since they don't expire

### Database Status
- Your local database has organizations with valid tokens
- Example: Organization "CixOcean" has a valid token that hasn't been accepted yet

### Email Configuration
- Email sending is configured and working (emails are being sent successfully)
- The issue was only with the **link URL** in the emails, not the email sending itself

## Production vs Local Development

When deploying to production, remember to:
1. Set `EMAIL_BASE_URL` to your production domain
2. Set `DEBUG=False`
3. Enable security settings (`SECURE_SSL_REDIRECT=True`, etc.)
4. Use HTTPS/SSL certificates

## Verification Checklist

- [x] EMAIL_BASE_URL updated to localhost
- [x] DEBUG set to True
- [x] Security settings disabled for localhost
- [ ] Django server restarted
- [ ] Test creating a new organization
- [ ] Test clicking invitation link
- [ ] Verify user registration completes successfully

## Services Status

Make sure all services are running:
- ✅ Django server (port 8000)
- ✅ Redis (port 6379) - for Celery and caching
- ✅ Celery worker - for async tasks (email sending, etc.)
- ✅ Celery beat - for scheduled tasks

Use `.\start_services.ps1` to start all services.

## Troubleshooting

If you still see "Invalid or expired invitation token" after restarting:

1. **Check the token in the URL**: Make sure the token parameter is present and correct
2. **Check database**: Verify the organization exists with that token:
   ```python
   python manage.py shell
   from organizations.models import Organization
   org = Organization.objects.get(invitation_token='<your-token>')
   print(org.name, org.invitation_accepted_at)
   ```
3. **Check server logs**: Look for errors in `logs/django-server-error.log`
4. **Verify EMAIL_BASE_URL**: Run:
   ```python
   python manage.py shell -c "from django.conf import settings; print(settings.EMAIL_BASE_URL)"
   ```

## Summary

The main issue was that your `.env` file had production settings. The invitation emails were being sent with links pointing to the production server (`http://www.cxoc-vendor.com`), but you were trying to access them on localhost. After updating the configuration, new invitations will work correctly.

**All critical configuration issues have been fixed!** 🎉

---

## Additional Fix: Questionnaire/Assessment Email Links

### ✅ **Questionnaire Email URLs - Already Fixed!**

**Good News:** The questionnaire and assessment email system is already correctly configured to use `EMAIL_BASE_URL` for all links. This means:

1. **Vendor Questionnaire Emails** - Use `EMAIL_BASE_URL` to generate questionnaire access links
2. **Deadline Reminder Emails** - Use `EMAIL_BASE_URL` for reminder links
3. **All Email Services** - Properly configured to use the setting

**Verification:**
- ✅ `notifications/services/email_service.py` - Uses `settings.EMAIL_BASE_URL` for questionnaire URLs
- ✅ `organizations/services/organization_service.py` - Uses `settings.EMAIL_BASE_URL` for invitation URLs
- ✅ `users/services/user_service.py` - Uses `settings.EMAIL_BASE_URL` for user invitation and password reset URLs
- ✅ No hardcoded production URLs found in email templates

**Since we already fixed `EMAIL_BASE_URL` to `http://localhost:8000`, all questionnaire emails sent after restarting the server will now contain correct localhost links!**

### What This Means

When you send questionnaire assessment emails to vendors:
- **Before the fix:** Links pointed to `http://www.cxoc-vendor.com/api/questionnaires/vendor/{token}/`
- **After the fix:** Links now point to `http://localhost:8000/api/questionnaires/vendor/{token}/`

### Important Notes

1. **Restart Required:** You must restart your Django server for the `EMAIL_BASE_URL` change to take effect
2. **Old Emails:** Any emails sent before restarting will still have production URLs (they were already sent)
3. **New Emails:** All new emails (questionnaires, reminders, invitations) will use localhost URLs

### Testing Questionnaire Emails

After restarting the server:
1. Create a new questionnaire
2. Send it to a vendor
3. Check the email - the link should be: `http://localhost:8000/api/questionnaires/vendor/{token}/`
4. Vendor can click the link and access the questionnaire on localhost

