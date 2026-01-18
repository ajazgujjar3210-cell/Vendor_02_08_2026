#!/bin/bash
# Script to permanently block top 20 attacker IPs
# Date: January 16, 2026

echo "Blocking Top 20 Attacker IPs..."

# Top 20 Attacker IPs to block
IPS_TO_BLOCK=(
    "165.227.132.206"  # 4,989 attempts
    "84.47.134.246"    # 3,793 attempts
    "130.12.181.23"    # 646 attempts
    "165.245.143.140"  # 635 attempts
    "165.245.142.86"   # 635 attempts
    "185.246.128.170"  # 448 attempts
    "103.160.5.123"    # 412 attempts
    "134.122.57.62"    # 306 attempts
    "209.38.91.49"     # 231 attempts
    "170.64.237.251"   # 231 attempts
    "156.227.236.171"  # 163 attempts
    "115.140.161.61"   # 158 attempts
    "45.135.232.92"    # 105 attempts
    "78.128.112.74"    # 100 attempts
    "213.209.159.158"  # 75 attempts
    "193.32.162.157"   # 75 attempts
    "82.196.25.62"     # 65 attempts
    "213.209.159.159"  # 60 attempts
    "176.120.22.13"    # 49 attempts
    "176.120.22.47"    # 44 attempts
)

echo "Total IPs to block: ${#IPS_TO_BLOCK[@]}"
echo ""

# Method 1: Using iptables (Permanent - requires saving rules)
echo "=== Method 1: Blocking using iptables ==="
for ip in "${IPS_TO_BLOCK[@]}"; do
    echo "Blocking $ip..."
    sudo iptables -A INPUT -s $ip -j DROP
    if [ $? -eq 0 ]; then
        echo "✓ Blocked: $ip"
    else
        echo "✗ Failed to block: $ip"
    fi
done

# Save iptables rules to make them persistent
echo ""
echo "Saving iptables rules..."
if [ -d /etc/iptables ]; then
    sudo iptables-save > /etc/iptables/rules.v4
    echo "✓ Rules saved to /etc/iptables/rules.v4"
elif command -v netfilter-persistent &> /dev/null; then
    sudo netfilter-persistent save
    echo "✓ Rules saved using netfilter-persistent"
else
    echo "⚠ Warning: Could not save rules automatically"
    echo "Please run manually: sudo iptables-save > /etc/iptables/rules.v4"
fi

# Method 2: Using fail2ban (Permanent ban)
echo ""
echo "=== Method 2: Permanently banning using fail2ban ==="
for ip in "${IPS_TO_BLOCK[@]}"; do
    echo "Permanently banning $ip in fail2ban..."
    sudo fail2ban-client set sshd banip $ip
    if [ $? -eq 0 ]; then
        echo "✓ Banned in fail2ban: $ip"
    else
        echo "✗ Failed to ban in fail2ban: $ip"
    fi
done

# Method 3: Add to /etc/hosts.deny (Alternative method)
echo ""
echo "=== Method 3: Adding to /etc/hosts.deny ==="
for ip in "${IPS_TO_BLOCK[@]}"; do
    if ! grep -q "$ip" /etc/hosts.deny 2>/dev/null; then
        echo "sshd: $ip" | sudo tee -a /etc/hosts.deny > /dev/null
        echo "✓ Added to hosts.deny: $ip"
    else
        echo "⚠ Already in hosts.deny: $ip"
    fi
done

echo ""
echo "=== Blocking Complete ==="
echo "Total IPs blocked: ${#IPS_TO_BLOCK[@]}"
echo ""
echo "To verify blocked IPs, run:"
echo "  sudo iptables -L INPUT -n | grep DROP"
echo "  sudo fail2ban-client status sshd"
