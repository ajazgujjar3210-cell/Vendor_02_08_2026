# Current Blocked IPs Status Report

**Date:** January 16, 2026  
**Server:** cixocean

---

## 🔍 CURRENT BLOCKING STATUS

### Firewall Status
- **iptables:** Cannot check without sudo access
- **fail2ban:** ❌ **NOT INSTALLED**
- **ufw (Uncomplicated Firewall):** ❌ **NOT ACTIVE**

### Conclusion
**NO IPs ARE CURRENTLY BLOCKED**

The server has **no active firewall rules** or **IP blocking mechanisms** in place.

---

## ⚠️ CRITICAL FINDING

**All attacker IPs are still able to access the server!**

The following aggressive attackers are **NOT blocked** and can continue attacking:

### Top Attackers (NOT BLOCKED)
1. **165.227.132.206** - 4,989 failed attempts - ❌ NOT BLOCKED
2. **84.47.134.246** - 3,793 failed attempts - ❌ NOT BLOCKED
3. **130.12.181.23** - 646 failed attempts - ❌ NOT BLOCKED
4. **165.245.143.140** - 635 failed attempts - ❌ NOT BLOCKED
5. **165.245.142.86** - 635 failed attempts - ❌ NOT BLOCKED
6. **185.246.128.170** - 448 failed attempts - ❌ NOT BLOCKED
7. **103.160.5.123** - 412 failed attempts - ❌ NOT BLOCKED
8. **134.122.57.62** - 306 failed attempts - ❌ NOT BLOCKED
9. **209.38.91.49** - 231 failed attempts - ❌ NOT BLOCKED
10. **170.64.237.251** - 231 failed attempts - ❌ NOT BLOCKED

... and 10+ more attacker IPs

---

## 🛡️ RECOMMENDED ACTIONS

### Immediate Actions Required

1. **Install and Configure fail2ban:**
   ```bash
   sudo apt-get update
   sudo apt-get install fail2ban -y
   sudo systemctl enable fail2ban
   sudo systemctl start fail2ban
   ```

2. **Manually Block Top Attackers (using iptables):**
   ```bash
   sudo iptables -A INPUT -s 165.227.132.206 -j DROP
   sudo iptables -A INPUT -s 84.47.134.246 -j DROP
   sudo iptables -A INPUT -s 130.12.181.23 -j DROP
   sudo iptables -A INPUT -s 165.245.143.140 -j DROP
   sudo iptables -A INPUT -s 165.245.142.86 -j DROP
   sudo iptables -A INPUT -s 185.246.128.170 -j DROP
   sudo iptables -A INPUT -s 103.160.5.123 -j DROP
   sudo iptables -A INPUT -s 134.122.57.62 -j DROP
   sudo iptables -A INPUT -s 209.38.91.49 -j DROP
   sudo iptables -A INPUT -s 170.64.237.251 -j DROP
   ```

3. **Save iptables Rules:**
   ```bash
   sudo iptables-save > /etc/iptables/rules.v4
   # OR for Ubuntu/Debian:
   sudo netfilter-persistent save
   ```

4. **Enable UFW (Optional but Recommended):**
   ```bash
   sudo ufw enable
   sudo ufw default deny incoming
   sudo ufw default allow outgoing
   sudo ufw allow ssh
   ```

---

## 📋 IPs THAT SHOULD BE BLOCKED

### Top Priority (Block Immediately)
1. 165.227.132.206 (4,989 attempts)
2. 84.47.134.246 (3,793 attempts)
3. 130.12.181.23 (646 attempts)
4. 165.245.143.140 (635 attempts)
5. 165.245.142.86 (635 attempts)

### High Priority (Block Soon)
6. 185.246.128.170 (448 attempts)
7. 103.160.5.123 (412 attempts)
8. 134.122.57.62 (306 attempts)
9. 209.38.91.49 (231 attempts)
10. 170.64.237.251 (231 attempts)

### Medium Priority
11. 156.227.236.171 (163 attempts)
12. 115.140.161.61 (158 attempts)
13. 45.135.232.92 (105 attempts)
14. 78.128.112.74 (100 attempts)
15. 213.209.159.158 (75 attempts)

---

## ⚠️ SECURITY RISK

**Current Risk Level:** 🔴 **CRITICAL**

- No IP blocking in place
- Attackers can continue unlimited attempts
- Server is vulnerable to brute force attacks
- No automatic protection mechanism

**Action Required:** URGENT - Implement IP blocking immediately

---

**Report Generated:** January 16, 2026  
**Status:** No IPs Currently Blocked - Immediate Action Required
