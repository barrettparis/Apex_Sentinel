
Overview
This document provides an exhaustive reference of penetration testing and security tools, organized into Red Hat (Defensive) and Black Hat (Offensive) categories. Each tool includes descriptions, command structures, and comprehensive option/argument lists.

Quick Navigation
Red Hat Tools (Defensive)
Black Hat Tools (Offensive)
Legal Disclaimers
Red Hat Tools (Defensive Security) DEFENSIVE
Nessus
Vulnerability scanning tool for identifying security issues, misconfigurations, and compliance violations across networks and systems.
Command Structure:
nessus [options]
Options & Arguments:
Option/Argument	Description
-h, --help	Display help information
-v, --version	Show version information
-c, --credentials	Provide credentials for authenticated scanning (username:password)
-p, --port	Specify target port (default: 8834)
--ssl-verify=<yes|no>	Enable/disable SSL certificate verification
-x, --execute	Execute a policy on target
-o, --output=<file>	Output results to specified file format
--format=<nessus|pdf|html|csv>	Specify output format
-t, --timeout=<seconds>	Set scan timeout in seconds
--proxy=<host:port>	Route traffic through proxy
--import=<file>	Import policy from file
--policy=<n>	Use specified policy template
--safe-checks	Only run safe checks, no denial-of-service tests
--full-system-audit	Perform comprehensive system audit
--web-app-tests	Enable web application scanning
Nmap (Network Mapper)
Network exploration and security auditing tool for host discovery, port scanning, version detection, and OS fingerprinting.
Command Structure:
nmap [options] [target(s)]
Scan Types:
Option	Description
-sS	TCP SYN stealth scan
-sT	TCP connect scan
-sU	UDP scan
-sA	TCP ACK scan (firewall testing)
-sW	TCP Window scan
-sM	TCP Maimon scan
-sN	TCP Null scan
-sF	TCP FIN scan
-sX	TCP Xmas scan
-sP	Ping scan (host discovery only)
Port & Discovery Options:
Option	Description
-p <port ranges>	Specify ports to scan (e.g., 1-65535, 22,80,443)
-p-	Scan all 65535 ports
-p U:<ports>	Scan UDP ports
-F	Fast scan of top 100 ports
-r	Scan ports sequentially (no randomization)
-n	Never do DNS resolution
-R	Always do DNS resolution
-Pn	Skip ping discovery
-PS <ports>	TCP SYN ping to specified ports
-PA <ports>	TCP ACK ping to specified ports
Detection & Output Options:
Option	Description
-sV	Version detection
-O	OS detection
-A	Aggressive scan (OS, version, scripts)
-oN <file>	Output in normal format
-oX <file>	Output in XML format
-oG <file>	Output in grepable format
-oA <file>	Output in all formats
--traceroute	Trace hop path to targets
--script <script>	Run specific NSE scripts
--script-args <args>	Pass arguments to scripts
Timing & Performance:
Option	Description
-T<0-5>	Set timing template (0=paranoid, 5=insane)
--min-rate <packets>	Send packets no slower than specified rate
--max-rate <packets>	Send packets no faster than specified rate
-iL <file>	Read targets from input file
-iR <num>	Generate random targets
Wireshark
Network protocol analyzer for capturing and inspecting traffic at granular packet level, useful for network troubleshooting and analysis.
Command Structure:
wireshark [options] [interface]
Options & Arguments:
Option/Argument	Description
-i, --interface	Specify network interface to capture on
-f, --capture-filter	Apply capture filter (tcpdump syntax)
-w, --write-file	Write captured packets to file
-r, --read-file	Read packets from capture file
-p, --no-promiscuous-mode	Don't put interface in promiscuous mode
-x, --export-objects	Export objects from captures
-S	Show captured packets in real-time
-D	List available interfaces
-c <count>	Stop after capturing specified number of packets
-a duration:<secs>	Stop capturing after duration
-a filesize:<megabytes>	Stop capturing at file size limit
--ring-buffer files:<num>	Use ring buffer with specified file count
-b duration:<secs>	Switch files after duration
-b filesize:<megabytes>	Switch files at size limit
Metasploit Framework
Penetration testing framework with extensive exploit and payload database, post-exploitation tools, and reconnaissance modules.
Command Structure:
msfconsole [options]
Options & Arguments:
Option/Argument	Description
-h, --help	Show help information
-v	Show version number
-x, --execute-command	Execute command at startup
-r, --resource	Execute resource file (.rc)
-n, --no-logging	Disable logging
-o, --output	Redirect stdout to file
-d, --debug	Enable debug output
--defer-module-loads	Defer loading of non-required modules
--no-database	Disable database support
-y, --yaml-output	Display output in YAML format
Common Metasploit Commands:
search <term>
Search for exploits or modules
use <module>
Load a module
set <option> <value>
Set module option
show options
Display current options
show payloads
List available payloads
set payload <payload>
Select payload
exploit
Execute the exploit
check
Verify if target is vulnerable
background
Move session to background
sessions -l
List active sessions
Burp Suite
Web application security testing platform with proxy, scanner, repeater, intruder, and other specialized tools.
Command Structure:
burpsuite [options]
Options & Arguments:
Option/Argument	Description
--project-file=<path>	Open specific project file
--config-file=<path>	Use config file for settings
--disable-extensions	Start without loading extensions
--no-browser	Don't open browser on startup
--profile=<n>	Load user profile configuration
--user-config-file=<path>	Specify user config file location
--unpause-spider-at-startup	Auto-start spider
--unpause-scanner-at-startup	Auto-start scanner
OpenVAS (Open Vulnerability Assessment System)
Open-source vulnerability management and assessment tool with scanning, reporting, and remediation capabilities.
Command Structure:
gvmd [options]
Options & Arguments:
Option/Argument	Description
--version	Show version information
--help	Display help message
--create-user=<n>	Create new user account
--delete-user=<n>	Delete user account
--list-users	List all users
--modify-setting=<UUID>=<value>	Modify setting
--get-setting=<UUID>	Get setting value
--role=<role>	Assign user role (Admin/User)
--password=<pass>	Set user password
--allow-insecure	Allow insecure connections
Aircrack-ng
Complete suite for WiFi security auditing including packet capture, WEP/WPA/WPA2 cracking, and replay attacks.
Command Structure:
aircrack-ng [options] <capture file>
Options & Arguments:
Option/Argument	Description
-a <type>	Force attack type (1=WEP, 2=WPA-PSK)
-e <ssid>	Target specific SSID
-b <bssid>	Target specific BSSID
-p <num>	Number of processors to use
-q	Quiet mode (no status)
-w <wordlist>	Dictionary file for WPA/WPA2
-l	List all WEP keys
-i <index>	Index of key to test first
-K	Use indexed key format
-c	Search for ESSID in cpuid
-x	Enable bruteforce of length
-y	Enable bruteforce of length (2)
-t	WPA ASCII passphrase bruteforce
-f <min_length>	Minimum passphrase length
-d <fudge>	Fudge factor for IV bruteforce
-m <mac>	Ignore packets from MAC
-n <length>	Key length (64,128,152,256,etc)
Related: airmon-ng start <interface> [channel] - Enable monitor mode on wireless interface

Tcpdump
Command-line packet capture tool for real-time traffic analysis and packet-level network debugging.
Command Structure:
tcpdump [options] [filter expression]
Options & Arguments:
Option/Argument	Description
-i <interface>	Capture on specified interface
-i any	Capture on all interfaces
-w <file>	Write packets to file
-r <file>	Read from file
-n	Don't resolve hostnames
-nn	Don't resolve hostnames or port names
-v	Verbose output
-vv	Very verbose output
-vvv	Most verbose output
-c <count>	Capture specified number of packets
-s <snaplen>	Snapshot length (bytes to capture)
-S	Print absolute packet sequence numbers
-e	Display link-layer headers
-X	Display packet hex and ASCII
-A	Display packet ASCII
-D	List available interfaces
-t	Don't print timestamps
-tt	Print delta timestamp
-F <file>	Read filter expression from file
host <host>	Filter by host
port <port>	Filter by port
tcp	Filter TCP packets
udp	Filter UDP packets
icmp	Filter ICMP packets
↑ Back to Top
Black Hat Tools (Offensive Security) OFFENSIVE
SQLMap
Automated SQL injection detection and exploitation tool for testing database vulnerabilities in web applications.
Command Structure:
sqlmap [options] -u <URL> [payload options]
Options & Arguments:
Option/Argument	Description
-u, --url	Target URL to test (vulnerable parameter required)
-g, --google-dork	Process Google dork results as targets
--direct	Direct database connection string
-l, --log-file	Log file to parse for URLs
-m, --bulkfile	Scan multiple targets from file
--request	Load HTTP request from file
-p, --parameter	Testable parameter(s) comma-separated
-t, --technique	SQL injection technique (B,E,U,S,T,C)
-d, --database	Database name to retrieve
-T, --table	Table name to retrieve
-C, --column	Column name to retrieve
-X, --dump	Dump entire database
-U, --user	Database user to target
--os	Force operating system detection
--tamper	Use tamper script(s) for evasion
--proxy	Route traffic through proxy
--user-agent	Custom User-Agent header
--random-agent	Use random User-Agent
-v, --verbose	Verbosity level (0-6)
--threads	Number of threads
--timeout	Connection timeout seconds
--retries	Number of retries
--batch	Never ask for user input
--flush-session	Clear stored session data
--risk	Risk level (1-3)
--level	Test depth level (1-5)
Metasploit Framework (Exploitation Mode)
Offensive exploitation modules and payload delivery from the Metasploit Framework.
Common Metasploit Exploitation Commands:
search exploit <keyword>
Search for exploits by keyword
use exploit/<module>
Load specific exploit module
search payload <type>
Find available payloads
set RHOST <IP>
Set remote target host IP
set RPORT <port>
Set remote target port
set LHOST <IP>
Set listener/attacker IP
set LPORT <port>
Set listener port
set PAYLOAD <payload>
Select payload (meterpreter, shell, etc)
exploit -j
Run exploit in background
show missing
Show required unset options
generate -f <format>
Generate standalone payload
handler -H <IP> -P <port>
Start handler for reverse shell
Hydra
Parallelized network login cracker supporting multiple protocols for rapid credential brute-forcing attacks.
Command Structure:
hydra [options] -l <username> -p <password> <target> <service>
Options & Arguments:
Option/Argument	Description
-l <login>	Specify single username
-L <file>	Username wordlist file
-p <pass>	Specify single password
-P <file>	Password wordlist file
-C <file>	Colon-separated login:password file
-e nsr	Additional password checks (n=null, s=login, r=reversed)
-x <min>:<max>:<charset>	Bruteforce password generation
-s <port>	Port number
-S	Perform SSL connection
-t <tasks>	Number of parallel tasks
-T <timeout>	Connection timeout seconds
-f	Exit after first successful login
-F	Exit after first successful login per host
-o <file>	Output file for results
-M <file>	Read targets from file
-R	Resume previous attempt
-u	Login with username as password
-m <options>	Module-specific options
-w <seconds>	Connection timeout
-v	Verbose output
-d	Debug output
Supported Services: ssh, ftp, telnet, http[s]-get/post, smtp, pop3, imap, smb, socks5, vncssl, mysql, postgres, mssql, oracle, mongodb, rdp, ncrip

John the Ripper
Password cracking tool for offline hash cracking with dictionary and brute-force modes supporting numerous hash types.
Command Structure:
john [options] <password file>
Options & Arguments:
Option/Argument	Description
--wordlist=<file>	Specify wordlist for dictionary attack
--rules	Apply word mangling rules
--incremental	Brute-force mode
--incremental=<mode>	Specific brute-force mode
--external=<program>	External word filter program
--single	Single-crack mode
--format=<type>	Hash type (md5, des, ntlm, etc)
--show	Show cracked passwords
--test	Test hashing speed
--pot=<file>	Specify .pot file location
--list=formats	List supported hash formats
--session=<n>	Name for session file
--restore=<session>	Restore previous session
-w, --workload=<level>	CPU workload (1-4)
--node=<N,M>	Process N/M nodes (for parallel)
--fork=<N>	Use N processes
Hashcat
GPU-accelerated password cracking tool supporting 300+ hash types with dictionary, brute-force, and hybrid attack modes.
Command Structure:
hashcat [options] <hash file> <wordlist|mask>
Attack & Core Options:
Option/Argument	Description
-m, --hash-type	Hash type ID (0=MD5, 1=MD4, 3=MD5(sun), etc)
-a, --attack-mode	Attack mode (0=dict, 1=combo, 3=brute, 6=hybrid)
-o, --outfile	Output file for cracked hashes
--outfile-format	Output format (1=hash:pass, 2=plaintext)
-d, --device	GPU device ID to use
--workload-profile	Workload profile (1-4)
--kernel-accel	Kernel acceleration value
--kernel-loops	Kernel loop count
-w, --workload	Workload tuning (1-4)
-c, --segment-size	Segment cache size in MB
-r, --rules-file	Rules file for mangling
-g, --generate-rules	Generate random rules
-1, -2, -3, -4	Custom charsets
?l	Lowercase letters
?u	Uppercase letters
?d	Digits
?s	Special characters
?a	All characters
?b	ASCII 0x00-0xFF
-i, --increment	Enable increment mode
--increment-min	Minimum increment length
--increment-max	Maximum increment length
-v	Verbose output
--show	Display cracked passwords
Masscan
High-speed port scanner capable of scanning Internet-scale networks faster than traditional tools like Nmap.
Command Structure:
masscan <IP/range> [options]
Options & Arguments:
Option/Argument	Description
-p <ports>	Ports to scan (e.g., 22,80,443, or 1-65535)
-iL <file>	Read targets from input list file
-oL <file>	Output in list format
-oG <file>	Output in grepable format
-oX <file>	Output in XML format
-oJ <file>	Output in JSON format
-oB <file>	Output in binary format
-append	Append to output file
-resume <file>	Resume previous scan
--rate <rate>	Transmit rate per second
--ttl <value>	Time-to-live for packets
--wait <milliseconds>	Wait time for responses
--banners	Grab banners from responding ports
--echo	Echo back the configuration
--noopen	Don't report open ports
-Pn	Skip ping discovery
--script-min <rate>	Minimum rate for scripts
--rotate-dir <dir>	Directory for rotated output files
Searchsploit (Exploit-DB CLI)
Command-line interface to Exploit Database for searching known vulnerabilities and accessing exploit code.
Command Structure:
searchsploit [options] <search term>
Options & Arguments:
Option/Argument	Description
-c, --case	Perform case-sensitive search
-e, --exact	Search for exact match
-t, --title	Search only in title
-w, --www	Open results in web browser
-m, --mirror	Mirror exploit code locally
-p <id>	Display specific exploit by ID
-j, --json	Output in JSON format
-x, --exclude	Exclude results
-u, --update	Update Exploit-DB offline database
-v, --version	Display version
-h, --help	Show help information
Responder
Network relay exploitation tool that responds to NBNS, LLMNR, DHCP, MDNS and captures authentication hashes.
Command Structure:
responder -I <interface> [options]
Options & Arguments:
Option/Argument	Description
-I, --interface	Network interface to bind to
-v	Verbose mode
-f	Fingerprint hosts
-w	Start WPAD rogue proxy server
-d	Enable DHCP spoofing
-M	Enable MDNS spoofing
-B	Enable NBNS spoofing
-R	Enable LLMNR spoofing
-S	Enable SMTP spoofing
-A	Enable ACE spoofing
-6	Listen on IPv6
-b	Bind to specific address
-s	Specify WPAD proxy port
-u, --url	Specify WPAD proxy URL
-F	Force answers for all queries
-P	Analyze network traffic
Mimikatz
Windows post-exploitation tool for credential dumping from memory, token manipulation, and privilege escalation.
Command Structure:
mimikatz.exe [command]
Core Commands:
Command	Description
privilege::debug	Enable debug privilege
token::elevate	Elevate to SYSTEM token
lsadump::sam	Dump local SAM hashes
lsadump::lsa /inject	Dump LSA secrets
sekurlsa::logonpasswords	Extract credentials from memory
sekurlsa::tickets	Extract Kerberos tickets from memory
kerberos::list	List Kerberos tickets
kerberos::ptt <ticket>	Pass-the-ticket attack
crypto::certificates	Extract certificates
dpapi::masterkey	Dump DPAPI master keys
vault::list	List Windows vault credentials
token::list	List available tokens
process::run	Execute process with elevated token
powershell	Execute PowerShell commands
shell	Execute system commands
Spray (Password Spraying Tool)
Low and slow password spraying tool designed to avoid account lockouts during credential testing.
Command Structure:
spray.py [options] -U <userlist> -P <passwordlist> <service>
Options & Arguments:
Option/Argument	Description
-U, --userlist	File containing usernames
-P, --passwordlist	File containing passwords
-d, --domain	Domain name for spraying
-s, --service	Service to target (ldap, kerberos, smb, etc)
--interval	Seconds between spray attempts
--lockout	Lockout threshold to avoid
--delay	Delay between attempts
-o, --output	Output file for results
-v	Verbose output
--shuffle	Randomize spray order
--threads	Number of threads
Crunch
Wordlist generator for creating custom password lists based on character sets and patterns.
Command Structure:
crunch <min> <max> [options]
Options & Arguments:
Option/Argument	Description
-o, --output	Output file for wordlist
-p, --pattern	Pattern-based generation
-t, --target	Target format (@=lower, ,=upper, %=digit, ^=special)
-s, --start	Starting position for resume
-e, --end	Ending position
-f, --charset	Charset file to use
-d, --duplication	Number of times to duplicate elements
-c, --combinations	Number of combinations to generate
-b, --size	Wordlist file size limit in MB
-l, --limit	Limit lines per output file
-q, --quiet	Suppress status output
Impacket Suite
Collection of Python tools for SMB/NTLM exploitation, ticket manipulation, and lateral movement.
Key Impacket Tools:
psexec.py <domain/user:pass@target>
Execute commands via SMB (PsExec)
wmiexec.py <domain/user:pass@target>
Execute commands via WMI
smbexec.py <domain/user:pass@target>
Execute commands via SMB shell
atexec.py <domain/user:pass@target>
Execute commands via AT scheduler
secretsdump.py <domain/user:pass@target>
Extract hashes, certs, and keys
getTGT.py <domain/user:pass>
Request Kerberos TGT
getTGS.py <domain/user:pass <spn>
Request Kerberos TGS
ticketer.py <user> <nthash>
Create Kerberos ticket
raiseChild.py <domain/user:pass@dc>
Create trust compromise ticket
addcomputer.py <domain/user:pass@dc>
Add computer to domain
delUser.py <domain/user:pass@dc> <targetuser>
Delete domain user
addUser.py <domain/user:pass@dc> <newuser>
Add domain user
Cobalt Strike Beacon
Commercial command and control framework for post-exploitation with lateral movement and persistence capabilities.
Beacon Commands:
help
Display available commands
shell <command>
Execute system command
powershell <command>
Execute PowerShell
getuid
Get current user
getpid
Get process ID
getenv <var>
Read environment variable
hashdump
Dump local SAM hashes
ps
List processes
kill <pid>
Terminate process
spawn <arch> <shellcode>
Spawn new beacon
inject <pid> <arch> <shellcode>
Inject shellcode to process
steal_token <pid>
Steal process token
elevate <method>
Privilege escalation
runas <user> <pass> <command>
Execute as different user
lateral <target> <listener>
Lateral movement
jump <method> <target>
Jump to target system
Msfvenom
Payload generation tool from Metasploit for creating standalone shellcode and executables with evasion.
Command Structure:
msfvenom -p <payload> [options]
Options & Arguments:
Option/Argument	Description
-p, --payload	Payload to generate
-l, --list	List available payloads
-a, --arch	Architecture (x86, x64, mips, etc)
-e, --encoder	Encoder to use for evasion
-f, --format	Output format (exe, elf, dll, so, raw, etc)
-o, --output	Output file
-b, --bad-chars	Bad characters to avoid (e.g., '\\x00\\x0a')
-i, --iterations	Number of encoding iterations
-n, --nops	Number of NOPs to prepend
-s, --space	Maximum space/size constraint
-c, --platform	Target platform
-v, --var	Variable name
--smallest	Generate smallest possible payload
LHOST=<IP>	Attacker listening host
LPORT=<port>	Attacker listening port
Common Payloads
Popular payload options for exploitation frameworks:
meterpreter/reverse_tcp
Meterpreter reverse shell via TCP
shell_reverse_tcp
Simple reverse shell
shell/bind_tcp
Bind shell listener
windows/meterpreter/reverse_https
HTTPS encrypted meterpreter
linux/x86/meterpreter/reverse_tcp
Linux meterpreter
osx/x86/shell_reverse_tcp
macOS reverse shell
android/meterpreter/reverse_tcp
Android meterpreter
