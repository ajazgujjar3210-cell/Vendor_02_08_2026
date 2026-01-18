# Additional IPs Analysis Report
## Other IPs with SSH Attempts and Access

**Date:** January 16, 2026  
**Investigation Period:** Last 24 hours + Historical (7 days)  
**Server:** cixocean

---

## 🔍 EXECUTIVE SUMMARY

Besides the 4 previously identified IPs, we found:
- **2 additional IPs** with successful SSH access (1 currently active)
- **20+ IPs** with aggressive brute force attacks (failed attempts)
- **5 historical IPs** that successfully accessed in the past week

---

## ✅ ADDITIONAL SUCCESSFUL SSH ACCESS

### 1. **223.123.96.195** ⚠️ CURRENTLY ACTIVE

#### Network Information
- **ISP/Organization:** CMPak Limited (Zong Mobile Network)
- **Network Range:** 223.123.96.0/20
- **Country:** Pakistan (PK)
- **City:** Karachi, Sindh
- **Coordinates:** 24.8741°N, 67.1906°E
- **Timezone:** Asia/Karachi (UTC+5:00)
- **Postal Code:** 75000

#### Connection Activity
- **Successful Connections:** 1 (in last 24 hours)
- **Failed Attempts:** 0
- **Connection Time:** Jan 16 19:14:39 UTC
- **Port Used:** 20455
- **Status:** ✅ **CURRENTLY LOGGED IN** (active session)
- **Session Duration:** ~1 hour 13 minutes (as of report time)

#### Analysis
- **Risk Level:** ⚠️ **MEDIUM**
- **Behavior:** Clean connection (no failed attempts)
- **Pattern:** Mobile network IP (CMPak/Zong)
- **Authentication:** Password-based
- **Status:** **ACTIVE SESSION** - Currently connected

---

### 2. **149.40.210.60** ✅ HISTORICAL ACCESS

#### Network Information
- **ISP/Organization:** Cogent Communications, LLC
- **Network Range:** 149.40.210.0/24
- **Country:** Pakistan (PK)
- **City:** Islamabad
- **Coordinates:** 33.72148°N, 73.04329°E
- **Timezone:** Asia/Karachi (UTC+5:00)
- **Postal Code:** 47234

#### Connection Activity
- **Successful Connections:** 1 (in last 7 days, not in last 24 hours)
- **Connection Time:** Jan 15 18:13:57 UTC
- **Port Used:** 58049
- **Status:** Currently NOT logged in

#### Analysis
- **Risk Level:** ✅ **LOW-MEDIUM**
- **Behavior:** Single historical connection
- **Pattern:** Same ISP as 149.40.208.28 (Cogent Communications)
- **Authentication:** Password-based
- **Status:** Not active in last 24 hours

---

## 🚨 AGGRESSIVE BRUTE FORCE ATTACKS (Failed Attempts Only)

### Top Attacking IPs (Last 24 Hours)

These IPs have **NO successful access** but are making **hundreds/thousands of failed attempts**:

#### 1. **165.227.132.206** 🔴 EXTREMELY AGGRESSIVE
- **Failed Attempts:** 4,989 attempts
- **Status:** ❌ NO SUCCESSFUL ACCESS
- **Pattern:** Testing invalid usernames (.syslogs, zzx, etc.)
- **Last Activity:** Jan 16 16:18:56 UTC
- **Risk:** Very high - continuous automated attack

#### 2. **84.47.134.246** 🔴 EXTREMELY AGGRESSIVE
- **Failed Attempts:** 3,804 attempts
- **Status:** ❌ NO SUCCESSFUL ACCESS
- **Pattern:** Targeting root user specifically
- **Last Activity:** Jan 16 18:19:19 UTC
- **Risk:** Very high - root user brute force attack
- **Note:** This IP was also mentioned in the attack_analysis_report.md

#### 3. **130.12.181.23** 🔴 HIGHLY AGGRESSIVE
- **Failed Attempts:** 646 attempts
- **Status:** ❌ NO SUCCESSFUL ACCESS
- **Pattern:** Multiple username enumeration
- **Risk:** High

#### 4. **165.245.143.140** 🔴 HIGHLY AGGRESSIVE
- **Failed Attempts:** 635 attempts
- **Status:** ❌ NO SUCCESSFUL ACCESS
- **Risk:** High

#### 5. **165.245.142.86** 🔴 HIGHLY AGGRESSIVE
- **Failed Attempts:** 635 attempts
- **Status:** ❌ NO SUCCESSFUL ACCESS
- **Risk:** High

#### 6. **185.246.128.170** 🟠 AGGRESSIVE
- **Failed Attempts:** 448 attempts
- **Status:** ❌ NO SUCCESSFUL ACCESS
- **Risk:** Medium-High

#### 7. **103.160.5.123** 🟠 AGGRESSIVE
- **Failed Attempts:** 412 attempts
- **Status:** ❌ NO SUCCESSFUL ACCESS
- **Risk:** Medium-High

#### 8. **134.122.57.62** 🟠 AGGRESSIVE
- **Failed Attempts:** 306 attempts
- **Status:** ❌ NO SUCCESSFUL ACCESS
- **Risk:** Medium-High

#### 9. **209.38.91.49** 🟠 AGGRESSIVE
- **Failed Attempts:** 231 attempts
- **Status:** ❌ NO SUCCESSFUL ACCESS
- **Risk:** Medium

#### 10. **170.64.237.251** 🟠 AGGRESSIVE
- **Failed Attempts:** 231 attempts
- **Status:** ❌ NO SUCCESSFUL ACCESS
- **Risk:** Medium

#### Additional Aggressive IPs (11-20)
- **156.227.236.171:** 163 failed attempts
- **115.140.161.61:** 158 failed attempts
- **45.135.232.92:** 105 failed attempts
- **78.128.112.74:** 100 failed attempts
- **213.209.159.158:** 75 failed attempts
- **193.32.162.157:** 75 failed attempts
- **82.196.25.62:** 65 failed attempts
- **213.209.159.159:** 60 failed attempts
- **176.120.22.13:** 49 failed attempts
- **176.120.22.47:** 44 failed attempts

---

## 📊 HISTORICAL SUCCESSFUL CONNECTIONS (Past 7 Days)

These IPs successfully accessed the server in the past week but NOT in the last 24 hours:

### 1. **223.123.98.185**
- **Last Connection:** Jan 15 05:33 UTC
- **Session Duration:** 2 hours 15 minutes
- **ISP:** CMPak/Zong Mobile (Pakistan)
- **Status:** Not active in last 24 hours

### 2. **154.198.90.149**
- **Last Connection:** Jan 14 20:28 UTC
- **Session Duration:** 2 hours 14 minutes
- **ISP:** Unknown (Pakistan)
- **Status:** Not active in last 24 hours

### 3. **154.198.91.227**
- **Last Connection:** Jan 13 13:50 UTC
- **Session Duration:** 2 hours 12 minutes
- **ISP:** Unknown (Pakistan)
- **Status:** Not active in last 24 hours

### 4. **223.123.88.8**
- **Last Connection:** Jan 12 06:25 UTC
- **Session Duration:** 2 hours 28 minutes
- **ISP:** CMPak/Zong Mobile (Pakistan)
- **Status:** Not active in last 24 hours

### 5. **223.123.87.179**
- **Last Connection:** Jan 11 19:42 UTC
- **Session Duration:** 5 minutes
- **ISP:** CMPak/Zong Mobile (Pakistan)
- **Status:** Not active in last 24 hours

---

## 📈 STATISTICS SUMMARY

### Successful Access (Last 24 Hours)
- **Total IPs with Success:** 6 IPs
  - 154.192.99.2 (14 connections)
  - 149.40.208.28 (2 connections)
  - 223.123.73.56 (1 connection - ACTIVE)
  - 223.123.93.47 (1 connection)
  - 223.123.96.195 (1 connection - ACTIVE) ⚠️ NEW
  - 149.40.210.60 (1 connection - historical, not in last 24h)

### Failed Attempts (Last 24 Hours)
- **Total Failed Attempts:** 13,000+ attempts
- **Unique Attacking IPs:** 20+ IPs
- **Top Attacker:** 165.227.132.206 (4,989 attempts)
- **Second Attacker:** 84.47.134.246 (3,804 attempts)

### Historical Access (Last 7 Days)
- **Total Historical IPs:** 5 additional IPs
- **All from Pakistan:** Yes
- **All using password auth:** Yes

---

## ⚠️ CRITICAL FINDINGS

### Active Sessions (Currently Logged In)
1. **223.123.73.56** - Logged in since 18:51:53 UTC
2. **223.123.96.195** - Logged in since 19:14:39 UTC ⚠️ NEW

### Security Concerns
1. **2 Active Sessions:** Two different IPs currently logged in
2. **Massive Brute Force:** 13,000+ failed attempts in 24 hours
3. **No IP Blocking:** Attacker IPs not being blocked
4. **Password Authentication:** All connections use passwords
5. **Geographic Pattern:** All successful IPs from Pakistan

---

## 🛡️ IMMEDIATE ACTIONS REQUIRED

### 🔴 CRITICAL (Do Immediately)

1. **Check Active Sessions:**
   ```bash
   w
   who
   ps aux | grep ssh
   ```
   - Verify what users from 223.123.73.56 and 223.123.96.195 are doing
   - Check if they are authorized users

2. **Block Top Attackers:**
   ```bash
   sudo iptables -A INPUT -s 165.227.132.206 -j DROP
   sudo iptables -A INPUT -s 84.47.134.246 -j DROP
   sudo iptables -A INPUT -s 130.12.181.23 -j DROP
   sudo iptables -A INPUT -s 165.245.143.140 -j DROP
   sudo iptables -A INPUT -s 165.245.142.86 -j DROP
   ```

3. **Install fail2ban:**
   ```bash
   sudo apt-get install fail2ban
   sudo systemctl enable fail2ban
   sudo systemctl start fail2ban
   ```

### 🟡 HIGH PRIORITY

4. **Review All Active Sessions:**
   - Check command history for active users
   - Monitor what they are accessing
   - Verify authorization

5. **Implement SSH Key Authentication:**
   - Disable password authentication
   - Require SSH keys only

6. **Set up Monitoring:**
   - Alert on new successful SSH connections
   - Monitor failed attempt patterns
   - Track active sessions

---

## 📋 COMPLETE IP LIST

### Successful Access (Last 24 Hours)
1. 154.192.99.2 (14 connections)
2. 149.40.208.28 (2 connections)
3. 223.123.73.56 (1 connection - ACTIVE)
4. 223.123.93.47 (1 connection)
5. 223.123.96.195 (1 connection - ACTIVE) ⚠️ NEW

### Historical Access (Last 7 Days, Not in Last 24h)
6. 149.40.210.60
7. 223.123.98.185
8. 154.198.90.149
9. 154.198.91.227
10. 223.123.88.8
11. 223.123.87.179

### Top Brute Force Attackers (Failed Only)
1. 165.227.132.206 (4,989 attempts)
2. 84.47.134.246 (3,804 attempts)
3. 130.12.181.23 (646 attempts)
4. 165.245.143.140 (635 attempts)
5. 165.245.142.86 (635 attempts)
6. 185.246.128.170 (448 attempts)
7. 103.160.5.123 (412 attempts)
8. 134.122.57.62 (306 attempts)
9. 209.38.91.49 (231 attempts)
10. 170.64.237.251 (231 attempts)
... and 10+ more

---

## 🎯 CONCLUSION

### Summary
- **6 IPs** successfully accessed in last 24 hours (2 currently active)
- **11 IPs** total with successful access in last 7 days
- **20+ IPs** making aggressive brute force attacks
- **13,000+ failed attempts** in last 24 hours
- **All successful IPs from Pakistan**

### Risk Assessment
- **Overall Risk:** ⚠️ **HIGH**
- **Active Sessions:** 2 IPs currently logged in (need immediate verification)
- **Brute Force:** Extremely aggressive (13,000+ attempts)
- **Security:** Weak (password authentication, no IP blocking)

### Immediate Action Required
1. **VERIFY** active sessions (223.123.73.56 and 223.123.96.195)
2. **BLOCK** top attacker IPs immediately
3. **INSTALL** fail2ban for automatic blocking
4. **REVIEW** all successful connections for authorization

---

**Report Generated:** January 16, 2026  
**Status:** Investigation Complete - URGENT ACTION REQUIRED
