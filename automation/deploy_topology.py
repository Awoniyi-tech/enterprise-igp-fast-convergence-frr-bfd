import requests
import time
import sys
import os

GNS3_URL = "http://127.0.0.1:3088/v2"
PROJECT_NAME = "HCIP_Adv_IGP_Lab1"
CUSTOM_PROJECT_PATH = r"C:\Users\User\Desktop\LABO\Advanced Routing & Switching\LAB 1 Advanced IGP Features\HCIP_Adv_IGP_Lab1"

def get_templates():
    r = requests.get(f"{GNS3_URL}/templates")
    r.raise_for_status()
    return r.json()

def create_project(name, custom_path=None):
    r = requests.get(f"{GNS3_URL}/projects")
    r.raise_for_status()
    for p in r.json():
        if p['name'] == name:
            project_id = p['project_id']
            requests.post(f"{GNS3_URL}/projects/{project_id}/open")
            l_res = requests.get(f"{GNS3_URL}/projects/{project_id}/links")
            if l_res.status_code == 200:
                for lk in l_res.json():
                    requests.delete(f"{GNS3_URL}/projects/{project_id}/links/{lk['link_id']}")
            n_res = requests.get(f"{GNS3_URL}/projects/{project_id}/nodes")
            if n_res.status_code == 200:
                for nd in n_res.json():
                    requests.delete(f"{GNS3_URL}/projects/{project_id}/nodes/{nd['node_id']}")
            d_res = requests.get(f"{GNS3_URL}/projects/{project_id}/drawings")
            if d_res.status_code == 200:
                for dw in d_res.json():
                    requests.delete(f"{GNS3_URL}/projects/{project_id}/drawings/{dw['drawing_id']}")
            return project_id

    r = requests.post(f"{GNS3_URL}/projects", json={"name": name})
    r.raise_for_status()
    project_id = r.json()['project_id']
    requests.post(f"{GNS3_URL}/projects/{project_id}/open")
    return project_id

def create_node(project_id, name, template_id, x, y):
    data = {"name": name, "x": x, "y": y}
    r = requests.post(f"{GNS3_URL}/projects/{project_id}/templates/{template_id}", json=data)
    if r.status_code == 404:
        r = requests.post(f"{GNS3_URL}/projects/{project_id}/nodes", json={"name": name, "template_id": template_id, "x": x, "y": y})
    r.raise_for_status()
    return r.json()['node_id']

def create_link(project_id, node1_id, port1, node2_id, port2):
    def parse_port(port_str):
        adapter, port = map(int, port_str.split('/'))
        return adapter, port

    a1, p1 = parse_port(port1)
    a2, p2 = parse_port(port2)

    data = {
        "nodes": [
            {"node_id": node1_id, "adapter_number": a1, "port_number": p1},
            {"node_id": node2_id, "adapter_number": a2, "port_number": p2}
        ]
    }
    r = requests.post(f"{GNS3_URL}/projects/{project_id}/links", json=data)
    r.raise_for_status()

def add_label(project_id, text, x, y, font_size=11, color="#1e293b", bg_color=None):
    padding = 6
    char_width = font_size * 0.62
    width = int(len(text) * char_width + padding * 2)
    height = int(font_size * 1.8 + padding * 2)

    bg_rect = ""
    if bg_color:
        bg_rect = f'<rect width="{width}" height="{height}" fill="{bg_color}" rx="4" ry="4" stroke="#94a3b8" stroke-width="1" />'

    svg = (
        f'<svg width="{width}" height="{height}">'
        f'{bg_rect}'
        f'<text x="{padding}" y="{int(font_size * 1.25) + padding}" '
        f'font-family="Arial, sans-serif" font-size="{font_size}" font-weight="bold" fill="{color}">'
        f'{text}'
        f'</text></svg>'
    )
    data = {
        "x": int(x),
        "y": int(y),
        "z": 1,
        "svg": svg
    }
    requests.post(f"{GNS3_URL}/projects/{project_id}/drawings", json=data)

def main():
    print(f"Connecting to GNS3 at {GNS3_URL}...")
    try:
        templates = get_templates()
    except Exception as e:
        print(f"Error: Unable to connect to GNS3 ({e}). Please ensure GNS3 is running.")
        sys.exit(1)

    # Prioritize Cisco IOU L3 Router and L2 Switch
    l3_template_id = None
    l2_template_id = None

    for t in templates:
        if t.get('template_type') == 'iou' and ('l3' in t['name'].lower() or 'router' in t['name'].lower()):
            l3_template_id = t['template_id']
            print(f"Selected IOU Router template: {t['name']}")
            break

    for t in templates:
        if t.get('template_type') == 'iou' and ('l2' in t['name'].lower() or 'switch' in t['name'].lower()):
            l2_template_id = t['template_id']
            print(f"Selected IOU Switch template: {t['name']}")
            break

    if not l2_template_id:
        for t in templates:
            if 'switch' in t.get('name', '').lower() and t.get('template_type') == 'ethernet_switch':
                l2_template_id = t['template_id']
                print(f"Selected Ethernet Switch template: {t['name']}")
                break

    if not l3_template_id:
        print("Error: No IOU L3 router template found in GNS3.")
        sys.exit(1)

    print(f"Creating project '{PROJECT_NAME}'...")
    project_id = create_project(PROJECT_NAME, CUSTOM_PROJECT_PATH)
    print(f"Project ID: {project_id}")

    # Spawning nodes matching Huawei Figure 1-1 exactly:
    # R1, S5 (Switch), R3, R2, R4, R5
    print("Spawning routers R1, R2, R3, R4, R5 and intermediate switch S5...")
    r1_id = create_node(project_id, "R1", l3_template_id, -300, -100)
    s5_id = create_node(project_id, "S5", l2_template_id, -100, -100)
    r3_id = create_node(project_id, "R3", l3_template_id, 100, -100)
    r2_id = create_node(project_id, "R2", l3_template_id, -100, 60)
    r4_id = create_node(project_id, "R4", l3_template_id, 320, -100)
    r5_id = create_node(project_id, "R5", l3_template_id, 520, -100)

    # Cabling matching Huawei Figure 1-1:
    print("Cabling devices...")
    # 1. R1 e0/1 <-> S5 e0/1 (10.0.13.0/24 link through S5)
    create_link(project_id, r1_id, "0/1", s5_id, "0/1")

    # 2. S5 e0/3 <-> R3 e0/1 (10.0.13.0/24 link through S5)
    create_link(project_id, s5_id, "0/3", r3_id, "0/1")

    # 3. R1 e0/0 <-> R2 e0/1 (10.0.12.0/24)
    create_link(project_id, r1_id, "0/0", r2_id, "0/1")

    # 4. R2 e0/0 <-> R3 e0/0 (10.0.23.0/24)
    create_link(project_id, r2_id, "0/0", r3_id, "0/0")

    # 5. R3 e0/2 <-> R4 e0/0 (10.0.34.0/24)
    create_link(project_id, r3_id, "0/2", r4_id, "0/0")

    # 6. R4 e0/1 <-> R5 e0/0 (10.0.45.0/24)
    create_link(project_id, r4_id, "0/1", r5_id, "0/0")

    # Canvas Visual Annotations
    print("Drawing comprehensive topology labels...")

    # Main Title Banner
    add_label(project_id, "HCIP Lab 1: Advanced IGP Features (OSPF LFA FRR, BFD over S5, Inter-Area Filtering, IS-IS)", -260, -220, font_size=15, color="#0f172a", bg_color="#e2e8f0")

    # Area Banners
    add_label(project_id, "OSPF Area 0 (Backbone Core)", -220, -160, font_size=13, color="#1e40af", bg_color="#dbeafe")
    add_label(project_id, "OSPF Area 1", 260, -160, font_size=13, color="#047857", bg_color="#d1fae5")
    add_label(project_id, "IS-IS Area 49.0001 (Branch)", 460, -160, font_size=13, color="#7c2d12", bg_color="#ffedd5")

    # Node Identifiers
    add_label(project_id, "R1 (Area 0): Lo0 10.0.1.1, Lo2 172.16.2.1 [LFA FRR]", -420, -60, font_size=10, color="#1e40af", bg_color="#dbeafe")
    add_label(project_id, "S5 (Layer 2 Switch - BFD Indirect Link Simulation)", -170, -60, font_size=10, color="#475569", bg_color="#f1f5f9")
    add_label(project_id, "R3 (ABR): Lo0 10.0.3.3 [Area 1 Filter / Max-Paths 1]", 40, -60, font_size=10, color="#047857", bg_color="#d1fae5")
    add_label(project_id, "R2 (Area 0): Lo0 10.0.2.2, Lo2 172.16.2.1 [Backup Next-Hop]", -170, 110, font_size=10, color="#1e40af", bg_color="#dbeafe")
    add_label(project_id, "R4 (ASBR): Lo0 10.0.4.4, Lo3 172.16.3.1 [L1-2 / Default Route]", 260, -60, font_size=10, color="#b45309", bg_color="#fef3c7")
    add_label(project_id, "R5 (Branch): Lo0 10.0.5.5 [IS-IS Level-1]", 480, -60, font_size=10, color="#7c2d12", bg_color="#ffedd5")

    # Subnets & Port Badges
    # 10.0.13.0/24 spanning R1 - S5 - R3
    add_label(project_id, "10.0.13.0/24 (via S5)", -120, -125, font_size=10, color="#334155")
    add_label(project_id, "e0/1 (.1)", -240, -115, font_size=9, color="#2563eb")
    add_label(project_id, "e0/1", -135, -115, font_size=9, color="#64748b")
    add_label(project_id, "e0/3", -60, -115, font_size=9, color="#64748b")
    add_label(project_id, "e0/1 (.3)", 45, -115, font_size=9, color="#2563eb")

    # 10.0.12.0/24 (R1 - R2)
    add_label(project_id, "10.0.12.0/24", -240, -10, font_size=10, color="#334155")
    add_label(project_id, "e0/0 (.1)", -260, -70, font_size=9, color="#2563eb")
    add_label(project_id, "e0/1 (.2)", -150, 40, font_size=9, color="#2563eb")

    # 10.0.23.0/24 (R2 - R3)
    add_label(project_id, "10.0.23.0/24", 0, -10, font_size=10, color="#334155")
    add_label(project_id, "e0/0 (.2)", -50, 40, font_size=9, color="#2563eb")
    add_label(project_id, "e0/0 (.3)", 60, -70, font_size=9, color="#2563eb")

    # 10.0.34.0/24 (R3 - R4)
    add_label(project_id, "10.0.34.0/24", 200, -125, font_size=10, color="#334155")
    add_label(project_id, "e0/2 (.3)", 150, -115, font_size=9, color="#2563eb")
    add_label(project_id, "e0/0 (.4)", 265, -115, font_size=9, color="#2563eb")

    # 10.0.45.0/24 (R4 - R5)
    add_label(project_id, "10.0.45.0/24", 410, -125, font_size=10, color="#334155")
    add_label(project_id, "e0/1 (.4)", 370, -115, font_size=9, color="#2563eb")
    add_label(project_id, "e0/0 (.5)", 470, -115, font_size=9, color="#2563eb")

    # Start all nodes
    print("Starting all virtual routers and switch S5...")
    requests.post(f"{GNS3_URL}/projects/{project_id}/nodes/start")

    print("\n[SUCCESS] Lab 1 topology successfully created with S5, full cabling, and labels!")
    print(f"Topology is ready in project: {PROJECT_NAME}")

if __name__ == "__main__":
    main()
