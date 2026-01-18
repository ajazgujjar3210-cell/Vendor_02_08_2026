# Top 20 Attacker IPs - Permanent Blocking Instructions

**Date:** January 16, 2026  
**Total IPs to Block:** 20

---

## ✅ Haan, In IPs Ko Permanently Block Kar Sakte Hain!

Aap in top 20 attacker IPs ko **permanently block** kar sakte hain. Yahan 3 methods hain:

---

## 🛡️ METHOD 1: Using iptables (Recommended)

### Step 1: Block All IPs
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
sudo iptables -A INPUT -s 156.227.236.171 -j DROP
sudo iptables -A INPUT -s 115.140.161.61 -j DROP
sudo iptables -A INPUT -s 45.135.232.92 -j DROP
sudo iptables -A INPUT -s 78.128.112.74 -j DROP
sudo iptables -A INPUT -s 213.209.159.158 -j DROP
sudo iptables -A INPUT -s 193.32.162.157 -j DROP
sudo iptables -A INPUT -s 82.196.25.62 -j DROP
sudo iptables -A INPUT -s 213.209.159.159 -j DROP
sudo iptables -A INPUT -s 176.120.22.13 -j DROP
sudo iptables -A INPUT -s 176.120.22.47 -j DROP
```

### Step 2: Save Rules (Permanent)
```bash
# Option 1: If netfilter-persistent is installed
sudo netfilter-persistent save

# Option 2: Manual save
sudo iptables-save > /etc/iptables/rules.v4

# Option 3: For Ubuntu/Debian
sudo apt-get install iptables-persistent
sudo netfilter-persistent save
```

---

## 🛡️ METHOD 2: Using fail2ban (Permanent Ban)

```bash
sudo fail2ban-client set sshd banip 165.227.132.206
sudo fail2ban-client set sshd banip 84.47.134.246
sudo fail2ban-client set sshd banip 130.12.181.23
sudo fail2ban-client set sshd banip 165.245.143.140
sudo fail2ban-client set sshd banip 165.245.142.86
sudo fail2ban-client set sshd banip 185.246.128.170
sudo fail2ban-client set sshd banip 103.160.5.123
sudo fail2ban-client set sshd banip 134.122.57.62
sudo fail2ban-client set sshd banip 209.38.91.49
sudo fail2ban-client set sshd banip 170.64.237.251
sudo fail2ban-client set sshd banip 156.227.236.171
sudo fail2ban-client set sshd banip 115.140.161.61
sudo fail2ban-client set sshd banip 45.135.232.92
sudo fail2ban-client set sshd banip 78.128.112.74
sudo fail2ban-client set sshd banip 213.209.159.158
sudo fail2ban-client set sshd banip 193.32.162.157
sudo fail2ban-client set sshd banip 82.196.25.62
sudo fail2ban-client set sshd banip 213.209.159.159
sudo fail2ban-client set sshd banip 176.120.22.13
sudo fail2ban-client set sshd banip 176.120.22.47
```

---

## 🛡️ METHOD 3: Using /etc/hosts.deny (Simple Method)

```bash
sudo bash -c 'cat >> /etc/hosts.deny << EOF
sshd: 165.227.132.206
sshd: 84.47.134.246
sshd: 130.12.181.23
sshd: 165.245.143.140
sshd: 165.245.142.86
sshd: 185.246.128.170
sshd: 103.160.5.123
sshd: 134.122.57.62
sshd: 209.38.91.49
sshd: 170.64.237.251
sshd: 156.227.236.171
sshd: 115.140.161.61
sshd: 45.135.232.92
sshd: 78.128.112.74
sshd: 213.209.159.158
sshd: 193.32.162.157
sshd: 82.196.25.62
sshd: 213.209.159.159
sshd: 176.120.22.13
sshd: 176.120.22.47
EOF'
```

---

## 🚀 QUICK SCRIPT METHOD (Easiest)

Main ne ek script bana di hai jo sab IPs ko automatically block kar degi:

```bash
# Script ko executable banao
chmod +x /home/ubuntu/Vendor-Assessment/block_top_20_attackers.sh

# Script run karo (sudo password chahiye hoga)
sudo /home/ubuntu/Vendor-Assessment/block_top_20_attackers.sh
```

Yeh script:
- Sab 20 IPs ko iptables se block karega
- fail2ban mein permanently ban karega
- /etc/hosts.deny mein add karega
- Rules ko save karega (permanent)

---

## ✅ VERIFICATION (Check Karne Ke Liye)

### Check iptables Rules:
```bash
sudo iptables -L INPUT -n | grep DROP
```

### Check fail2ban Status:
```bash
sudo fail2ban-client status sshd
```

### Check hosts.deny:
```bash
cat /etc/hosts.deny | grep -v "^#"
```

---

## 📋 COMPLETE IP LIST

| Rank | IP Address | Failed Attempts | Block Command |
|------|------------|----------------|---------------|
| 1 | 165.227.132.206 | 4,989 | `sudo iptables -A INPUT -s 165.227.132.206 -j DROP` |
| 2 | 84.47.134.246 | 3,793 | `sudo iptables -A INPUT -s 84.47.134.246 -j DROP` |
| 3 | 130.12.181.23 | 646 | `sudo iptables -A INPUT -s 130.12.181.23 -j DROP` |
| 4 | 165.245.143.140 | 635 | `sudo iptables -A INPUT -s 165.245.143.140 -j DROP` |
| 5 | 165.245.142.86 | 635 | `sudo iptables -A INPUT -s 165.245.142.86 -j DROP` |
| 6 | 185.246.128.170 | 448 | `sudo iptables -A INPUT -s 185.246.128.170 -j DROP` |
| 7 | 103.160.5.123 | 412 | `sudo iptables -A INPUT -s 103.160.5.123 -j DROP` |
| 8 | 134.122.57.62 | 306 | `sudo iptables -A INPUT -s 134.122.57.62 -j DROP` |
| 9 | 209.38.91.49 | 231 | `sudo iptables -A INPUT -s 209.38.91.49 -j DROP` |
| 10 | 170.64.237.251 | 231 | `sudo iptables -A INPUT -s 170.64.237.251 -j DROP` |
| 11 | 156.227.236.171 | 163 | `sudo iptables -A INPUT -s 156.227.236.171 -j DROP` |
| 12 | 115.140.161.61 | 158 | `sudo iptables -A INPUT -s 115.140.161.61 -j DROP` |
| 13 | 45.135.232.92 | 105 | `sudo iptables -A INPUT -s 45.135.232.92 -j DROP` |
| 14 | 78.128.112.74 | 100 | `sudo iptables -A INPUT -s 78.128.112.74 -j DROP` |
| 15 | 213.209.159.158 | 75 | `sudo iptables -A INPUT -s 213.209.159.158 -j DROP` |
| 16 | 193.32.162.157 | 75 | `sudo iptables -A INPUT -s 193.32.162.157 -j DROP` |
| 17 | 82.196.25.62 | 65 | `sudo iptables -A INPUT -s 82.196.25.62 -j DROP` |
| 18 | 213.209.159.159 | 60 | `sudo iptables -A INPUT -s 213.209.159.159 -j DROP` |
| 19 | 176.120.22.13 | 49 | `sudo iptables -A INPUT -s 176.120.22.13 -j DROP` |
| 20 | 176.120.22.47 | 44 | `sudo iptables -A INPUT -s 176.120.22.47 -j DROP` |

---

## ⚠️ IMPORTANT NOTES

1. **Permanent Blocking:** In IPs ko permanently block karne ke liye iptables rules ko save karna zaroori hai
2. **Multiple Methods:** Best practice hai ke multiple methods use karein (iptables + fail2ban + hosts.deny)
3. **Verification:** Block karne ke baad verify karein ke IPs actually blocked hain
4. **Backup:** Pehle current iptables rules ka backup le lein:
   ```bash
   sudo iptables-save > ~/iptables_backup_$(date +%Y%m%d).txt
   ```

---

## 🎯 RECOMMENDED APPROACH

**Sabse best approach:**
1. Script use karein (easiest)
2. Ya manually iptables commands run karein
3. Rules ko save karein (permanent ke liye)
4. Verify karein ke sab IPs blocked hain

**Kya aap chahte hain ke main abhi in IPs ko block kar doon?** (Mujhe sudo access chahiye hoga)

---

**Report Generated:** January 16, 2026  
**Status:** Ready to Block - Awaiting Confirmation
