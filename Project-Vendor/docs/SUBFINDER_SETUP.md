# Subfinder Installation Guide

## Overview

Subfinder is used by the Asset Discovery scan feature to discover subdomains and assets for vendors. This guide provides installation instructions for different operating systems.

## Installation Methods

### Windows

#### Option 1: Using Go (Recommended)

1. Install Go from https://golang.org/dl/
2. Open PowerShell or Command Prompt
3. Run the following command:
   ```powershell
   go install -v github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest
   ```
4. Add Go bin directory to PATH:
   - Go bin is typically located at: `%USERPROFILE%\go\bin`
   - Add this to your system PATH environment variable
5. Verify installation:
   ```powershell
   subfinder -version
   ```

#### Option 2: Download Pre-built Binary

1. Visit https://github.com/projectdiscovery/subfinder/releases
2. Download the Windows binary (e.g., `subfinder_2.x.x_windows_amd64.zip`)
3. Extract the zip file
4. Place `subfinder.exe` in a directory in your PATH (e.g., `C:\Windows\System32`) or specify the full path in the scanner configuration

### Linux

#### Option 1: Using Go

```bash
go install -v github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest
```

Add to PATH:
```bash
export PATH=$PATH:$(go env GOPATH)/bin
```

#### Option 2: Using Package Manager

For Debian/Ubuntu:
```bash
sudo apt-get update
sudo apt-get install subfinder
```

For Arch Linux:
```bash
yacman -S subfinder
```

### macOS

#### Using Homebrew

```bash
brew install subfinder
```

#### Using Go

```bash
go install -v github.com/projectdiscovery/subfinder/v2/cmd/subfinder@latest
```

## Verification

After installation, verify that subfinder is accessible:

```bash
subfinder -version
```

You should see output similar to:
```
v2.x.x
```

## Configuration

The Asset Discovery scanner automatically detects subfinder in the following locations:

1. System PATH (recommended)
2. Common installation paths:
   - `/usr/local/bin/subfinder` (Linux/macOS)
   - `/usr/bin/subfinder` (Linux)
   - `C:\Program Files\subfinder\subfinder.exe` (Windows)
   - `C:\Windows\System32\subfinder.exe` (Windows)

## API Keys (Optional)

For better results, you can configure API keys for various services. Create a config file at `~/.config/subfinder/config.yaml`:

```yaml
resolvers:
  - 1.1.1.1
  - 8.8.8.8

sources:
  - alienvault
  - anubis
  - bevigil
  - binaryedge
  - censys
  - certspotter
  - chaos
  - chinaz
  - crtsh
  - dnsdb
  - dnsrepo
  - fofa
  - fullhunt
  - github
  - googleter
  - hackertarget
  - hunter
  - intelx
  - passivetotal
  - quake
  - rapiddns
  - rocketreach
  - securitytrails
  - shodan
  - sitedossier
  - sonarsearch
  - sublist3r
  - threatbook
  - urlscan
  - virustotal
  - whoisxmlapi
  - yahoo
  - zoomeye

# API Keys (optional - add your keys here)
# alienvault:
#   - api_key: YOUR_API_KEY
# shodan:
#   - api_key: YOUR_API_KEY
# ...
```

## Troubleshooting

### Subfinder Not Found

If the scanner reports that subfinder is not found:

1. Verify subfinder is installed:
   ```bash
   subfinder -version
   ```

2. Check if subfinder is in PATH:
   ```bash
   # Linux/macOS
   which subfinder
   
   # Windows
   where subfinder
   ```

3. If not in PATH, either:
   - Add subfinder to your system PATH
   - Place subfinder in one of the common installation paths listed above

### Permission Errors

On Linux/macOS, ensure subfinder has execute permissions:
```bash
chmod +x /path/to/subfinder
```

### Scan Fails

If asset discovery scans fail:

1. Check the scan progress log for specific error messages
2. Verify subfinder can run manually:
   ```bash
   subfinder -d example.com -silent
   ```
3. Check Celery worker logs for detailed error information
4. Ensure subfinder has network access to query DNS and APIs

## Integration with Asset Discovery Scanner

The `AssetDiscoveryScanner` class automatically:
- Detects subfinder installation
- Validates subfinder is accessible
- Executes subfinder with appropriate parameters
- Parses JSON output to extract discovered assets
- Handles errors gracefully

If subfinder is not available, the scan will still complete but will report that subfinder is not installed.

## References

- Subfinder GitHub: https://github.com/projectdiscovery/subfinder
- ProjectDiscovery: https://projectdiscovery.io
- Documentation: https://github.com/projectdiscovery/subfinder/wiki

