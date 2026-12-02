import telnetlib
import time
import requests
import sys

GNS3_URL = "http://127.0.0.1:3088/v2"
PROJECT_NAME = "HCIP_Adv_IGP_Lab1"

def get_nodes():
    r = requests.get(f"{GNS3_URL}/projects")
    r.raise_for_status()
    project_id = None
    for p in r.json():
        if p['name'] == PROJECT_NAME:
            project_id = p['project_id']
            break
    if not project_id:
        print(f"Project {PROJECT_NAME} not found.")
        sys.exit(1)
        
    r = requests.get(f"{GNS3_URL}/projects/{project_id}/nodes")
    r.raise_for_status()
    return {n['name']: (n.get('console_host', '127.0.0.1'), n.get('console')) for n in r.json() if n.get('console')}

def run_commands_on_node(name, host, port, cmd_list):
    print(f"\n==================== [ {name} ] ====================")
    try:
        tn = telnetlib.Telnet(host, port, timeout=10)
        tn.write(b"\r\n")
        time.sleep(1)
        tn.write(b"enable\r\n")
        time.sleep(0.5)
        tn.write(b"terminal length 0\r\n")
        time.sleep(0.5)
        
        for cmd in cmd_list:
            print(f"\n>>> Running: {cmd}")
            tn.write(cmd.encode('ascii') + b"\r\n")
            time.sleep(1.5)
            output = tn.read_very_eager().decode('ascii', errors='ignore')
            print(output.strip())
            
        tn.close()
    except Exception as e:
        print(f"Error communicating with {name}: {e}")

def main():
    print(f"=== Verifying {PROJECT_NAME} ===")
    node_map = get_nodes()

    # 1. R1: Check OSPF neighbors across S5 & R2, BFD sessions, and LFA FRR
    if "R1" in node_map:
        host, port = node_map["R1"]
        run_commands_on_node("R1", host, port, [
            "show ip ospf neighbor",
            "show bfd neighbors",
            "show ip route 10.0.4.4",
            "show ip route 172.16.3.0" # Must be absent (denied by R3 ABR filter)
        ])

    # 2. R3: Check ABR status, ECMP paths to 172.16.2.1
    if "R3" in node_map:
        host, port = node_map["R3"]
        run_commands_on_node("R3", host, port, [
            "show ip ospf neighbor",
            "show ip route 172.16.2.1", # Must show 1 path (maximum-paths 1)
            "show ip prefix-list FILTER_A1"
        ])

    # 3. R4: Check OSPF Area 1 and IS-IS adjacency
    if "R4" in node_map:
        host, port = node_map["R4"]
        run_commands_on_node("R4", host, port, [
            "show ip ospf neighbor",
            "show isis neighbors",
            "show isis database"
        ])

    # 4. R5: Check IS-IS default route and ping
    if "R5" in node_map:
        host, port = node_map["R5"]
        run_commands_on_node("R5", host, port, [
            "show isis neighbors",
            "show ip route isis", # Must show 0.0.0.0/0
            "ping 10.0.4.4",
            "ping 10.0.45.4"
        ])

    # 5. S5 Indirect Link Failure Simulation (Official Lab Step 5)
    print("\n\n========================================================")
    print(">>> SIMULATING INDIRECT LINK FAILURE ACROSS SWITCH S5 <<<")
    print("========================================================")
    if "R3" in node_map and "R1" in node_map:
        r3_h, r3_p = node_map["R3"]
        r1_h, r1_p = node_map["R1"]

        # Step 5a: Shut down R3's connection to S5
        print("\n[*] Shutting down R3 Ethernet0/1 (link to S5)...")
        run_commands_on_node("R3", r3_h, r3_p, [
            "configure terminal",
            "interface Ethernet0/1",
            "shutdown",
            "end"
        ])

        print("\n[*] Waiting 2.5 seconds for BFD to detect failure across S5...")
        time.sleep(2.5)

        # Step 5b: Verify R1 interface remains UP/UP while BFD and OSPF switch to R2
        print("\n[*] Verifying R1 carrier status and fast failover to R2...")
        run_commands_on_node("R1", r1_h, r1_p, [
            "show ip interface brief Ethernet0/1", # MUST be UP/UP (S5 is still connected!)
            "show bfd neighbors",                  # BFD to R3 is DOWN
            "show ip route 10.0.4.4"               # Switched to backup next-hop 10.0.12.2 (R2)!
        ])

        # Step 5c: Restore R3 Ethernet0/1
        print("\n[*] Restoring R3 Ethernet0/1...")
        run_commands_on_node("R3", r3_h, r3_p, [
            "configure terminal",
            "interface Ethernet0/1",
            "no shutdown",
            "end"
        ])

    print("\n[+] Verification suite complete!")

if __name__ == "__main__":
    main()
