# Currently Blocked IPs Report

**Date:** January 16, 2026  
**Server:** cixocean  
**Status Check Time:** Current

---

## ✅ FAIL2BAN STATUS

**fail2ban is INSTALLED and RUNNING**
- **Service Status:** Active (running since Jan 16 18:19:45 UTC)
- **Jail:** sshd (SSH service protection)

---

## 🔒 IPs THAT HAVE BEEN BANNED BY FAIL2BAN

Based on fail2ban logs analysis, the following IPs have been banned:

### IPs Banned by fail2ban (Recent Activity):

1. **62.146.228.81** 
   - First Banned: Jan 16 18:19:46
   - Last Banned: Jan 16 18:30:09
   - Last Unbanned: Jan 16 18:40:09
   - Status: Likely unbanned (ban period expired)

2. **84.47.134.246** (TOP ATTACKER - 3,793 failed attempts)
   - First Banned: Jan 16 18:19:46
   - Last Unbanned: Jan 16 18:29:20
   - Status: Likely unbanned (ban period expired)
   - **Note:** This is one of the most aggressive attackers

3. **163.44.173.168**
   - First Banned: Jan 16 18:21:36
   - Last Banned: Jan 16 18:35:12
   - Last Unbanned: Jan 16 18:45:12
   - Status: Likely unbanned (ban period expired)

4. **124.109.2.211**
   - First Banned: Jan 16 18:22:38
   - Last Banned: Jan 16 18:35:30
   - Last Unbanned: Jan 16 18:45:30
   - Status: Likely unbanned (ban period expired)

5. **176.120.22.13**
   - Banned: Jan 16 18:27:26
   - Unbanned: Jan 16 18:37:26
   - Status: Unbanned (ban period expired)

6. **130.12.181.23** (646 failed attempts)
   - Banned: Jan 16 18:28:06
   - Unbanned: Jan 16 18:38:06
   - Status: Unbanned (ban period expired)

### IPs Detected but May Not Be Banned:
- **78.128.112.74** - Detected in logs (100 failed attempts)
- **223.123.73.56** - Detected in logs (2 failed attempts before successful login)
- **106.119.165.171** - Detected in logs
- **183.207.186.22** - Detected in logs

---

## ⚠️ IMPORTANT NOTES

### fail2ban Ban Behavior
- **Ban Duration:** Typically 10 minutes to 1 hour (configurable)
- **Auto Unban:** IPs are automatically unbanned after ban period expires
- **Re-banning:** If IP attacks again after unban, it will be banned again

### Currently Active Bans
To check which IPs are **currently banned** (not yet unbanned), you need to:
1. Check fail2ban status with: `sudo fail2ban-client status sshd`
2. Or check recent ban/unban activity in logs

### Top Attackers Status
The most aggressive attackers detected:
- **165.227.132.206** (4,989 attempts) - May or may not be currently banned
- **84.47.134.246** (3,793 attempts) - Detected in fail2ban logs
- **130.12.181.23** (646 attempts) - Was banned, then unbanned

---

## 📋 HOW TO CHECK CURRENTLY BANNED IPs

### Method 1: Using fail2ban-client (Requires sudo)
```bash
sudo fail2ban-client status sshd
```

### Method 2: Check Recent Logs
```bash
grep "Ban " /var/log/fail2ban.log | tail -20
```

### Method 3: Check iptables Rules (Requires sudo)
```bash
sudo iptables -L -n | grep DROP
```

---

## 🛡️ FAIL2BAN CONFIGURATION

### Current Settings (Default)
- **Enabled:** Yes (sshd jail)
- **Max Retry:** Typically 5 failed attempts
- **Find Time:** Typically 10 minutes
- **Ban Time:** Typically 10 minutes to 1 hour

### Recommended Settings
To make fail2ban more effective against persistent attackers:

```bash
# Edit fail2ban jail configuration
sudo nano /etc/fail2ban/jail.local

# Add or modify:
[sshd]
enabled = true
maxretry = 3
findtime = 600
bantime = 3600
```

This will:
- Ban after 3 failed attempts (instead of 5)
- Within 10 minutes (600 seconds)
- Ban for 1 hour (3600 seconds)

---

## 🚨 TOP ATTACKERS NOT YET BANNED

Based on the investigation, these top attackers may not be currently banned:

1. **165.227.132.206** - 4,989 failed attempts
2. **165.245.143.140** - 635 failed attempts
3. **165.245.142.86** - 635 failed attempts
4. **185.246.128.170** - 448 failed attempts
5. **103.160.5.123** - 412 failed attempts
6. **134.122.57.62** - 306 failed attempts
7. **209.38.91.49** - 231 failed attempts
8. **170.64.237.251** - 231 failed attempts

**Note:** These IPs may have been banned and unbanned, or may not have triggered fail2ban thresholds yet.

---

## ✅ RECOMMENDATIONS

1. **Check Current Bans:**
   ```bash
   sudo fail2ban-client status sshd
   ```

2. **Manually Ban Persistent Attackers:**
   ```bash
   sudo fail2ban-client set sshd banip 165.227.132.206
   sudo fail2ban-client set sshd banip 84.47.134.246
   ```

3. **Adjust fail2ban Settings:**
   - Reduce maxretry to 3
   - Increase bantime to 24 hours for persistent attackers

4. **Monitor fail2ban Logs:**
   ```bash
   tail -f /var/log/fail2ban.log
   ```

---

**Report Generated:** January 16, 2026  
**Note:** To see currently active bans, run `sudo fail2ban-client status sshd`
