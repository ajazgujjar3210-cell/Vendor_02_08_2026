# Semgrep Code Review Setup Guide

## Overview

Semgrep is a fast, open-source static analysis tool that helps find bugs and enforce code standards. This guide will help you set up Semgrep for code review in the Vendor Assessment Platform.

## What is Semgrep?

Semgrep performs static code analysis to detect:
- **Security vulnerabilities**: SQL injection, XSS, insecure deserialization, etc.
- **Code quality issues**: Django best practices, Python anti-patterns
- **Bugs**: Common programming errors and logic issues

Unlike runtime security scanning (ZAP, NMAP), Semgrep analyzes your **source code** without executing it.

## Installation

### Option 1: Install via pip (Recommended)

```bash
# Activate your virtual environment
venv\Scripts\activate

# Install Semgrep
pip install semgrep
```

### Option 2: Install Standalone Binary

1. Download from: https://semgrep.dev/docs/getting-started/
2. Add to your system PATH
3. Verify installation: `semgrep --version`

### Verify Installation

```bash
semgrep --version
```

You should see the Semgrep version number.

## Quick Start

### Run Your First Scan

1. **Security Scan** (Recommended first):
   ```bash
   run_semgrep_security.bat
   ```

2. **Best Practices Scan**:
   ```bash
   run_semgrep_best_practices.bat
   ```

3. **Full Comprehensive Scan**:
   ```bash
   run_semgrep_full.bat
   ```

4. **Auto-Detection Scan**:
   ```bash
   run_semgrep.bat
   ```

### View Results

After running a scan, results are saved in `semgrep-results/`:
- `*.json` - Machine-readable format (for CI/CD)
- `*.txt` - Human-readable format (for review)

## Available Scripts

### 1. `run_semgrep.bat`
- **Purpose**: General scan with auto-detection
- **Rules**: Auto-detects language and uses recommended rules
- **Use Case**: Quick overview of codebase

### 2. `run_semgrep_security.bat`
- **Purpose**: Security-focused scan
- **Rules**: `p/security-audit`, `p/python`, `p/django`
- **Detects**: SQL injection, XSS, insecure deserialization, hardcoded secrets, etc.
- **Use Case**: Before deployment, security audits

### 3. `run_semgrep_best_practices.bat`
- **Purpose**: Code quality and best practices
- **Rules**: `p/django`, `p/python`, `p/bandit`
- **Detects**: Django anti-patterns, Python code smells, unused imports, etc.
- **Use Case**: Code review, refactoring

### 4. `run_semgrep_full.bat`
- **Purpose**: Comprehensive scan (security + best practices)
- **Rules**: All security and best practice rulesets
- **Use Case**: Complete code review, pre-release checks

## Manual Commands

If you prefer to run Semgrep manually:

### Security Scan
```bash
semgrep --config=p/security-audit --config=p/python --config=p/django --json --output=semgrep-results/security-scan.json .
```

### Best Practices Scan
```bash
semgrep --config=p/django --config=p/python --config=p/bandit --json --output=semgrep-results/best-practices-scan.json .
```

### Full Scan
```bash
semgrep --config=p/security-audit --config=p/python --config=p/django --config=p/bandit --json --output=semgrep-results/full-scan.json .
```

### View Results in Terminal
```bash
semgrep --config=p/security-audit --config=p/python --config=p/django .
```

## Configuration

### Excluded Files

Files and directories are excluded via `.semgrepignore`:
- `venv/` - Virtual environment
- `__pycache__/` - Python cache
- `migrations/` - Django auto-generated migrations
- `db.sqlite3` - Database file
- `semgrep-results/` - Previous scan results

To exclude additional files, edit `.semgrepignore`.

### Custom Rules (Advanced)

Create `semgrep-config.yml` for project-specific rules:

```yaml
rules:
  - id: custom-rule-name
    pattern: |
      $PATTERN
    message: "Custom rule description"
    languages: [python]
    severity: WARNING
```

Then run:
```bash
semgrep --config=semgrep-config.yml .
```

## Understanding Results

### Severity Levels

- **ERROR**: Critical security issues (fix immediately)
- **WARNING**: Security concerns or code quality issues (fix soon)
- **INFO**: Suggestions and best practices (optional improvements)

### Common Issues Found

#### Security Issues
- **SQL Injection**: Raw SQL queries without parameterization
- **XSS**: Unescaped user input in templates
- **Hardcoded Secrets**: API keys, passwords in code
- **Insecure Deserialization**: Using `pickle` or `yaml.load()`

#### Django Best Practices
- **Missing CSRF Protection**: Views without CSRF tokens
- **Insecure Settings**: `DEBUG=True` in production
- **Missing Migrations**: Model changes without migrations
- **Inefficient Queries**: N+1 query problems

## Workflow Integration

### Before Committing Code

1. Run security scan: `run_semgrep_security.bat`
2. Review critical issues (ERROR severity)
3. Fix security vulnerabilities
4. Commit code

### Regular Code Reviews

1. Run full scan: `run_semgrep_full.bat`
2. Review all findings
3. Prioritize fixes:
   - Security issues first
   - Code quality improvements second
4. Update `.semgrepignore` for false positives

### CI/CD Integration (Future)

Semgrep JSON output can be integrated into CI/CD pipelines:

```yaml
# Example GitHub Actions
- name: Run Semgrep
  run: semgrep --config=p/security-audit --json --output=semgrep-results.json .
- name: Upload Results
  uses: actions/upload-artifact@v2
  with:
    name: semgrep-results
    path: semgrep-results.json
```

## Troubleshooting

### Semgrep Not Found

**Error**: `'semgrep' is not recognized as an internal or external command`

**Solution**:
1. Install Semgrep: `pip install semgrep`
2. Ensure virtual environment is activated
3. Verify installation: `semgrep --version`

### Too Many False Positives

**Solution**:
1. Review findings in `semgrep-results/*.txt`
2. Identify false positives
3. Add patterns to `.semgrepignore`
4. Or create custom rules to exclude specific patterns

### Scan Takes Too Long

**Solution**:
1. Ensure `.semgrepignore` excludes large directories (venv, node_modules)
2. Run specific scans instead of full scan:
   - Use `run_semgrep_security.bat` for security only
   - Use `run_semgrep_best_practices.bat` for code quality only

### No Results Found

**Possible Reasons**:
1. All code follows best practices (unlikely but possible)
2. Rulesets don't match your code patterns
3. Files are excluded in `.semgrepignore`

**Solution**: Try running with `--config=auto` to auto-detect issues.

## Best Practices

1. **Run scans regularly**: Before commits, during code reviews
2. **Fix critical issues first**: Security vulnerabilities take priority
3. **Review false positives**: Update `.semgrepignore` as needed
4. **Keep Semgrep updated**: `pip install --upgrade semgrep`
5. **Document custom rules**: If creating project-specific rules

## Resources

- **Semgrep Documentation**: https://semgrep.dev/docs/
- **Semgrep Rules Registry**: https://semgrep.dev/r
- **Django Security Best Practices**: https://docs.djangoproject.com/en/stable/topics/security/

## Comparison with Other Tools

| Tool | Purpose | Type |
|------|---------|------|
| **Semgrep** | Static code analysis | Source code scanning |
| **ZAP** | Dynamic security testing | Runtime web app scanning |
| **NMAP** | Network scanning | Infrastructure scanning |

**Note**: Semgrep complements (does not replace) runtime security scanning tools like ZAP and NMAP.

## Next Steps

1. ✅ Install Semgrep
2. ✅ Run your first scan: `run_semgrep_security.bat`
3. ✅ Review results in `semgrep-results/security-scan.txt`
4. ✅ Fix critical security issues
5. ✅ Integrate into your development workflow
6. ✅ Set up CI/CD integration (optional)

---

**Questions?** Check the [Semgrep documentation](https://semgrep.dev/docs/) or review the scan results for detailed explanations of each finding.

