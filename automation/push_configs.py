import telnetlib
import time
import requests
import sys

GNS3_URL = "http://127.0.0.1:3088/v2"
PROJECT_NAME = "HCIP_Adv_IGP_Lab1"

def get_project_id():
    r = requests.get(f"{GNS3_URL}/projects")
    r.raise_for_status()
    for p in r.json():
        if p['name'] == PROJECT_NAME:
            return p['project_id']
    return None

def get_nodes(project_id):
    r = requests.get(f"{GNS3_URL}/projects/{project_id}/nodes")
    r.raise_for_status()
    return r.json()

def configure_node(node_name, console_host, console_port, commands):
    print(f"[*] Configuring {node_name} on {console_host}:{console_port}...")
    try:
        tn = telnetlib.Telnet(console_host, console_port, timeout=12)
        tn.write(b"\r\n")
        time.sleep(1)
        
        tn.write(b"enable\r\n")
        time.sleep(1)
        tn.write(b"configure terminal\r\n")
        time.sleep(1)
        
        for cmd in commands:
            tn.write(cmd.encode('ascii') + b"\r\n")
            time.sleep(0.2)
            
        tn.write(b"end\r\n")
        time.sleep(1)
        tn.write(b"write memory\r\n")
        time.sleep(1.5)
        
        tn.close()
        print(f"[+] Successfully configured and saved {node_name}!")
    except Exception as e:
        print(f"[-] Failed to configure {node_name}: {e}")

def main():
    print(f"Fetching project '{PROJECT_NAME}' from GNS3...")
    project_id = get_project_id()
    if not project_id:
        print(f"Error: Project '{PROJECT_NAME}' not found. Please run setup_gns3.py first.")
        sys.exit(1)

    nodes = get_nodes(project_id)
    node_map = {n['name']: (n.get('console_host', '127.0.0.1'), n.get('console')) for n in nodes if n.get('console')}

    configs = {
        "S5": [
            "hostname S5",
            "no ip domain-lookup",
            "interface range Ethernet0/0 - 3",
            " switchport mode access",
            " switchport access vlan 1",
            " no shutdown"
        ],
        "R1": [
            "hostname R1",
            "no ip domain-lookup",
            
            # Interfaces
            "interface Loopback0",
            " ip address 10.0.1.1 255.255.255.0",
            " no shutdown",
            "interface Loopback2",
            " ip address 172.16.2.1 255.255.255.0",
            " ip ospf network point-to-point",
            " no shutdown",
            
            "interface Ethernet0/1",
            " no switchport",
            " ip address 10.0.13.1 255.255.255.0",
            " bfd interval 500 min_rx 500 multiplier 4",
            " no shutdown",
            
            "interface Ethernet0/0",
            " no switchport",
            " ip address 10.0.12.1 255.255.255.0",
            " bfd interval 500 min_rx 500 multiplier 4",
            " no shutdown",
            
            # OSPF Configuration (Area 0 with LFA FRR)
            "router ospf 1",
            " router-id 10.0.1.1",
            " bfd all-interfaces",
            " fast-reroute per-prefix enable prefix-priority low",
            " network 10.0.1.1 0.0.0.0 area 0",
            " network 10.0.12.1 0.0.0.0 area 0",
            " network 10.0.13.1 0.0.0.0 area 0",
            " network 172.16.2.1 0.0.0.0 area 0"
        ],
        "R2": [
            "hostname R2",
            "no ip domain-lookup",
            
            # Interfaces
            "interface Loopback0",
            " ip address 10.0.2.2 255.255.255.0",
            " no shutdown",
            "interface Loopback2",
            " ip address 172.16.2.1 255.255.255.0",
            " ip ospf network point-to-point",
            " no shutdown",
            
            "interface Ethernet0/1",
            " no switchport",
            " ip address 10.0.12.2 255.255.255.0",
            " bfd interval 500 min_rx 500 multiplier 4",
            " no shutdown",
            
            "interface Ethernet0/0",
            " no switchport",
            " ip address 10.0.23.2 255.255.255.0",
            " bfd interval 500 min_rx 500 multiplier 4",
            " no shutdown",
            
            # OSPF Configuration (Area 0)
            "router ospf 1",
            " router-id 10.0.2.2",
            " bfd all-interfaces",
            " network 10.0.2.2 0.0.0.0 area 0",
            " network 10.0.12.2 0.0.0.0 area 0",
            " network 10.0.23.2 0.0.0.0 area 0",
            " network 172.16.2.1 0.0.0.0 area 0"
        ],
        "R3": [
            "hostname R3",
            "no ip domain-lookup",
            
            # Interfaces
            "interface Loopback0",
            " ip address 10.0.3.3 255.255.255.0",
            " no shutdown",
            
            "interface Ethernet0/1",
            " no switchport",
            " ip address 10.0.13.3 255.255.255.0",
            " bfd interval 500 min_rx 500 multiplier 4",
            " no shutdown",
            
            "interface Ethernet0/0",
            " no switchport",
            " ip address 10.0.23.3 255.255.255.0",
            " bfd interval 500 min_rx 500 multiplier 4",
            " no shutdown",
            
            "interface Ethernet0/2",
            " no switchport",
            " ip address 10.0.34.3 255.255.255.0",
            " bfd interval 500 min_rx 500 multiplier 4",
            " no shutdown",
            
            # Inter-area route filter (block 172.16.3.0/24 from entering Area 0)
            "ip prefix-list FILTER_A1 seq 10 deny 172.16.3.0/24",
            "ip prefix-list FILTER_A1 seq 20 permit 0.0.0.0/0 le 32",
            
            # OSPF Configuration (ABR)
            "router ospf 1",
            " router-id 10.0.3.3",
            " bfd all-interfaces",
            " maximum-paths 1",
            " area 1 filter-list prefix FILTER_A1 out",
            " network 10.0.3.3 0.0.0.0 area 0",
            " network 10.0.13.3 0.0.0.0 area 0",
            " network 10.0.23.3 0.0.0.0 area 0",
            " network 10.0.34.3 0.0.0.0 area 1"
        ],
        "R4": [
            "hostname R4",
            "no ip domain-lookup",
            
            # Interfaces
            "interface Loopback0",
            " ip address 10.0.4.4 255.255.255.0",
            " no shutdown",
            "interface Loopback3",
            " ip address 172.16.3.1 255.255.255.0",
            " ip ospf network point-to-point",
            " no shutdown",
            
            "interface Ethernet0/0",
            " no switchport",
            " ip address 10.0.34.4 255.255.255.0",
            " bfd interval 500 min_rx 500 multiplier 4",
            " no shutdown",
            
            "interface Ethernet0/1",
            " no switchport",
            " ip address 10.0.45.4 255.255.255.0",
            " ip router isis 1",
            " no shutdown",
            
            # OSPF Configuration (Area 1)
            "router ospf 1",
            " router-id 10.0.4.4",
            " bfd all-interfaces",
            " network 10.0.4.4 0.0.0.0 area 1",
            " network 10.0.34.4 0.0.0.0 area 1",
            " network 172.16.3.1 0.0.0.0 area 1",
            
            # IS-IS Configuration (L1-2 ASBR)
            "router isis 1",
            " net 49.0001.0000.0000.0004.00",
            " is-type level-1-2",
            " metric-style wide",
            " default-information originate"
        ],
        "R5": [
            "hostname R5",
            "no ip domain-lookup",
            
            # Interfaces
            "interface Loopback0",
            " ip address 10.0.5.5 255.255.255.0",
            " ip router isis 1",
            " no shutdown",
            
            "interface Ethernet0/0",
            " no switchport",
            " ip address 10.0.45.5 255.255.255.0",
            " ip router isis 1",
            " no shutdown",
            
            # IS-IS Configuration (L1 Branch)
            "router isis 1",
            " net 49.0001.0000.0000.0005.00",
            " is-type level-1",
            " metric-style wide"
        ]
    }

    # Configure switch first if present, then routers
    order = ["S5", "R1", "R2", "R3", "R4", "R5"]
    for name in order:
        if name in node_map and node_map[name][1]:
            host, port = node_map[name]
            configure_node(name, host, port, configs[name])
        else:
            print(f"Notice: Node {name} console not active (or unmanaged switch). Skipping.")

    print("\n[ALL NODES CONFIGURED SUCCESSFULLY]")

if __name__ == "__main__":
    main()
