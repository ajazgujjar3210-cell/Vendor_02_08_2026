# IP Address Investigation Report
## Successful SSH Access Analysis (Last 24 Hours)

**Date:** January 16, 2026  
**Investigation Period:** Last 24 hours  
**Server:** cixocean  
**Total IPs Investigated:** 4

---

## 🔍 EXECUTIVE SUMMARY

Four IP addresses successfully authenticated via SSH in the last 24 hours. All IPs originate from **Pakistan (PK)**. One IP shows extensive activity with 14 successful connections, while others show minimal activity. All IPs had some failed login attempts before successful authentication, which is normal but worth monitoring.

---

## 📊 DETAILED IP ANALYSIS

### 1. **154.192.99.2** ⚠️ HIGH ACTIVITY

#### Network Information
- **ISP/Organization:** Nayatel Private Limited
- **Network Range:** 154.192.99.0 - 154.192.99.255
- **Country:** Pakistan (PK)
- **City:** Faisalabad, Punjab
- **Coordinates:** 31.3709°N, 73.0336°E
- **Timezone:** Asia/Karachi (UTC+5:00)
- **Postal Code:** 38000
- **Abuse Contact:** abuse@cloudinnovation.org
- **Reverse DNS:** None configured

#### Connection Activity (Last 24 Hours)
- **Successful Connections:** 14
- **Failed Attempts:** 2 (before successful login)
- **Total SSH Events:** 16
- **First Connection:** Jan 16 07:50:24 UTC
- **Last Connection:** Jan 16 15:25:40 UTC
- **Connection Duration:** ~7.5 hours of activity

#### Connection Timeline
```
07:50:24 - Accepted password (port 40005)
09:09:45 - Failed password (2 attempts) (port 40065)
09:09:57 - Accepted password (port 40263)
09:41:19 - Accepted password (port 39878)
11:25:29 - Accepted password (port 40036)
11:37:12 - Accepted password (port 40635)
11:38:17 - Accepted password (port 40720)
11:53:22 - Accepted password (port 39937)
11:56:29 - Accepted password (port 40155)
12:25:38 - Accepted password (port 39862)
12:37:13 - Accepted password (port 40506)
13:14:25 - Accepted password (port 40279)
13:27:51 - Accepted password (port 40887)
14:42:03 - Accepted password (port 40833)
15:25:40 - Accepted password (port 39519)
```

#### Historical Activity
- **Previous Connections Found:** Yes
  - Jan 14 13:14:05 - Successful connection
  - Jan 14 14:13:36 - Successful connection
- **Pattern:** Regular, frequent connections over multiple days

#### Analysis
- **Risk Level:** ⚠️ **MEDIUM-HIGH**
- **Behavior:** Most active IP with 14 successful connections
- **Pattern:** Frequent reconnections (every 1-2 hours)
- **Ports Used:** High port numbers (39xxx-40xxx range), typical of NAT/ISP
- **Authentication:** Password-based (not SSH key)
- **Status:** Currently NOT logged in (last session ended at 14:50)

#### Concerns
1. High frequency of connections (14 in 24 hours)
2. Password authentication (less secure than SSH keys)
3. Regular pattern suggests automated or scripted access
4. Multiple connections from same IP in short timeframes

---

### 2. **149.40.208.28** ⚠️ MODERATE ACTIVITY

#### Network Information
- **ISP/Organization:** Cogent Communications, LLC (COGC)
- **Network Range:** 149.40.0.0/16
- **Country:** Pakistan (PK)
- **City:** Islamabad
- **Coordinates:** 33.72148°N, 73.04329°E
- **Timezone:** Asia/Karachi (UTC+5:00)
- **Postal Code:** 47234
- **Reverse DNS:** None configured

#### Connection Activity (Last 24 Hours)
- **Successful Connections:** 2
- **Failed Attempts:** 2 (before successful login)
- **Total SSH Events:** 4
- **First Connection:** Jan 16 17:51:48 UTC
- **Last Connection:** Jan 16 18:07:51 UTC
- **Connection Duration:** ~16 minutes between connections

#### Connection Timeline
```
17:51:10 - Failed password (port 58441)
17:51:11 - Failed password (port 58441)
17:51:48 - Accepted password (port 58598)
18:07:51 - Accepted password (port 58734)
```

#### Analysis
- **Risk Level:** ⚠️ **MEDIUM**
- **Behavior:** 2 successful connections within 16 minutes
- **Pattern:** Failed attempts followed by successful login (normal pattern)
- **Ports Used:** High port numbers (58xxx range)
- **Authentication:** Password-based
- **Status:** Currently NOT logged in

#### Concerns
1. Failed attempts before success (could indicate password guessing)
2. Short time between connections
3. Cogent Communications is a major transit provider (could be legitimate or compromised)

---

### 3. **223.123.73.56** ⚠️ ACTIVE SESSION

#### Network Information
- **ISP/Organization:** CMPak Limited (Zong Mobile Network)
- **Network Range:** 223.123.64.0 - 223.123.127.255
- **Country:** Pakistan (PK)
- **City:** Islamabad
- **Coordinates:** 33.7215°N, 73.0433°E
- **Timezone:** Asia/Karachi (UTC+5:00)
- **Postal Code:** 44800
- **Abuse Contact:** complaint.ip@zong.com.pk
- **Reverse DNS:** None configured

#### Connection Activity (Last 24 Hours)
- **Successful Connections:** 1
- **Failed Attempts:** 2 (before successful login)
- **Total SSH Events:** 3
- **Connection Time:** Jan 16 18:51:53 UTC
- **Port Used:** 2249 (unusually low port number)

#### Connection Timeline
```
18:50:33 - Failed password (port 2249)
18:51:26 - Failed password (port 2249)
18:51:53 - Accepted password (port 2249)
```

#### Current Status
- **Status:** ✅ **CURRENTLY LOGGED IN** (since 18:51:53 UTC)
- **Session Duration:** ~57+ minutes (as of report time)
- **TTY:** pts/0
- **User:** ubuntu

#### Analysis
- **Risk Level:** ⚠️ **MEDIUM-HIGH**
- **Behavior:** Failed attempts followed by successful login
- **Pattern:** Mobile network IP (CMPak/Zong)
- **Port Used:** Low port number (2249) - unusual, may indicate direct connection or port forwarding
- **Authentication:** Password-based
- **Status:** **ACTIVE SESSION** - User is currently connected

#### Concerns
1. **ACTIVE SESSION** - Currently logged in
2. Failed attempts before success
3. Mobile network IP (could be legitimate user or compromised device)
4. Low port number (2249) is unusual

---

### 4. **223.123.93.47** ✅ LOW ACTIVITY

#### Network Information
- **ISP/Organization:** CMPak Limited (Zong Mobile Network)
- **Network Range:** 223.123.80.0/20
- **Country:** Pakistan (PK)
- **City:** Islamabad
- **Coordinates:** 33.7233°N, 73.0435°E
- **Timezone:** Asia/Karachi (UTC+5:00)
- **Postal Code:** 44000
- **Abuse Contact:** complaint.ip@zong.com.pk
- **Reverse DNS:** None configured

#### Connection Activity (Last 24 Hours)
- **Successful Connections:** 1
- **Failed Attempts:** 0
- **Total SSH Events:** 1
- **Connection Time:** Jan 16 18:55:43 UTC
- **Port Used:** 14297

#### Connection Timeline
```
18:55:43 - Accepted password (port 14297)
```

#### Analysis
- **Risk Level:** ✅ **LOW-MEDIUM**
- **Behavior:** Single successful connection, no failed attempts
- **Pattern:** Clean connection (no failed attempts)
- **Ports Used:** High port number (14xxx range)
- **Authentication:** Password-based
- **Status:** Currently NOT logged in

#### Concerns
1. Minimal activity (only 1 connection)
2. No failed attempts (clean connection)
3. Same ISP as IP #3 (CMPak/Zong)

---

## 🌍 GEOGRAPHIC ANALYSIS

### All IPs Location Summary
- **Country:** All 4 IPs from **Pakistan (PK)**
- **Cities:** 
  - Faisalabad (1 IP)
  - Islamabad (3 IPs)
- **ISPs:**
  - Nayatel Private Limited (1 IP)
  - Cogent Communications (1 IP)
  - CMPak/Zong Mobile (2 IPs)

### Geographic Clustering
- 3 out of 4 IPs are from **Islamabad** (same city)
- 2 IPs from same ISP (CMPak/Zong)
- All within same timezone (Asia/Karachi, UTC+5:00)

---

## 📈 CONNECTION PATTERNS ANALYSIS

### Overall Statistics
- **Total Successful Connections:** 18
- **Total Failed Attempts:** 6
- **Success Rate:** 75% (18 successful / 24 total attempts)
- **Active Sessions:** 1 (223.123.73.56)

### Connection Frequency
1. **154.192.99.2:** Very frequent (14 connections in 7.5 hours = ~1.9/hour)
2. **149.40.208.28:** Moderate (2 connections in 16 minutes)
3. **223.123.73.56:** Single connection (currently active)
4. **223.123.93.47:** Single connection

### Authentication Method
- **All connections:** Password-based authentication
- **No SSH key authentication detected**
- **Security Risk:** ⚠️ Password auth is less secure than SSH keys

### Port Patterns
- **154.192.99.2:** Ports 39xxx-40xxx (typical NAT/ISP range)
- **149.40.208.28:** Ports 58xxx (typical NAT/ISP range)
- **223.123.73.56:** Port 2249 (unusually low - may indicate port forwarding)
- **223.123.93.47:** Port 14297 (typical NAT/ISP range)

---

## ⚠️ SECURITY CONCERNS

### High Priority Concerns
1. **Password Authentication:** All connections use password auth (not SSH keys)
2. **Active Session:** One IP (223.123.73.56) is currently logged in
3. **High Frequency Access:** IP 154.192.99.2 has 14 connections in 24 hours
4. **Failed Attempts:** 3 out of 4 IPs had failed attempts before success

### Medium Priority Concerns
1. **Geographic Clustering:** All IPs from Pakistan (could be legitimate or coordinated)
2. **Mobile Network IPs:** 2 IPs from mobile network (CMPak/Zong)
3. **No Reverse DNS:** None of the IPs have reverse DNS configured
4. **Regular Pattern:** IP 154.192.99.2 shows automated/scripted pattern

### Low Priority Concerns
1. **ISP Diversity:** Multiple ISPs (could indicate legitimate users)
2. **Port Numbers:** Mostly high ports (typical of NAT/ISP)

---

## 🔐 RECOMMENDATIONS

### Immediate Actions
1. **Verify Legitimacy:** Contact system administrator to verify if these IPs are authorized
2. **Monitor Active Session:** Check what user from 223.123.73.56 is doing (currently logged in)
3. **Review Access Logs:** Check what commands/files were accessed by these IPs
4. **Check for Unauthorized Access:** Verify if these are legitimate users or potential breaches

### Security Hardening
1. **Implement SSH Key Authentication:**
   - Disable password authentication
   - Require SSH keys for all users
   - Edit `/etc/ssh/sshd_config`:
     ```
     PasswordAuthentication no
     PubkeyAuthentication yes
     ```

2. **Install fail2ban:**
   - Automatically block IPs after failed attempts
   - Configure for SSH service

3. **Implement IP Whitelisting:**
   - If these are legitimate users, whitelist their IPs
   - If not, block them immediately

4. **Enable SSH Logging:**
   - Log all commands executed via SSH
   - Monitor for suspicious activity

### Monitoring
1. **Set up Alerts:** Alert on new successful SSH connections
2. **Regular Audits:** Review SSH access logs weekly
3. **Track Active Sessions:** Monitor who is currently logged in
4. **Geographic Monitoring:** Alert on connections from new countries/regions

---

## 📋 DETAILED LOG ENTRIES

### Successful Connections (All IPs)
```
Jan 16 07:50:24 - 154.192.99.2:40005 - Accepted password for ubuntu
Jan 16 09:09:57 - 154.192.99.2:40263 - Accepted password for ubuntu
Jan 16 09:41:19 - 154.192.99.2:39878 - Accepted password for ubuntu
Jan 16 11:25:29 - 154.192.99.2:40036 - Accepted password for ubuntu
Jan 16 11:37:12 - 154.192.99.2:40635 - Accepted password for ubuntu
Jan 16 11:38:17 - 154.192.99.2:40720 - Accepted password for ubuntu
Jan 16 11:53:22 - 154.192.99.2:39937 - Accepted password for ubuntu
Jan 16 11:56:29 - 154.192.99.2:40155 - Accepted password for ubuntu
Jan 16 12:25:38 - 154.192.99.2:39862 - Accepted password for ubuntu
Jan 16 12:37:13 - 154.192.99.2:40506 - Accepted password for ubuntu
Jan 16 13:14:25 - 154.192.99.2:40279 - Accepted password for ubuntu
Jan 16 13:27:51 - 154.192.99.2:40887 - Accepted password for ubuntu
Jan 16 14:42:03 - 154.192.99.2:40833 - Accepted password for ubuntu
Jan 16 15:25:40 - 154.192.99.2:39519 - Accepted password for ubuntu
Jan 16 17:51:48 - 149.40.208.28:58598 - Accepted password for ubuntu
Jan 16 18:07:51 - 149.40.208.28:58734 - Accepted password for ubuntu
Jan 16 18:51:53 - 223.123.73.56:2249 - Accepted password for ubuntu (ACTIVE)
Jan 16 18:55:43 - 223.123.93.47:14297 - Accepted password for ubuntu
```

### Failed Attempts
```
Jan 16 09:09:45 - 154.192.99.2:40065 - Failed password (2 attempts)
Jan 16 17:51:10 - 149.40.208.28:58441 - Failed password (2 attempts)
Jan 16 18:50:33 - 223.123.73.56:2249 - Failed password (2 attempts)
```

---

## 🎯 CONCLUSION

### Summary
- **4 IP addresses** successfully accessed the server via SSH in the last 24 hours
- **All IPs originate from Pakistan**
- **18 successful connections** total
- **1 active session** currently (223.123.73.56)
- **All use password authentication** (security concern)

### Risk Assessment
- **Overall Risk:** ⚠️ **MEDIUM-HIGH**
- **Primary Concern:** High frequency access from 154.192.99.2 and active session from 223.123.73.56
- **Authentication Risk:** All connections use passwords (should use SSH keys)

### Next Steps
1. **IMMEDIATE:** Verify if these are authorized users
2. **IMMEDIATE:** Check active session activity (223.123.73.56)
3. **URGENT:** Implement SSH key authentication
4. **URGENT:** Install and configure fail2ban
5. **ONGOING:** Monitor and log all SSH activity

---

**Report Generated:** January 16, 2026  
**Investigation Period:** Last 24 hours  
**Analyst:** Security Log Analysis  
**Status:** Investigation Complete - Action Required
