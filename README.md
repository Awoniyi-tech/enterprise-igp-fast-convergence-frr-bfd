# Enterprise Multi-Area OSPF Fast-Convergence (LFA FRR + BFD) & IS-IS Branch Integration

![Architecture](https://img.shields.io/badge/Architecture-Sub--50ms%20IGP%20Fast%20Reroute%20(RFC%205286)-0284c7?style=flat-square)
![Fault Detection](https://img.shields.io/badge/Fault%20Detection-BFD%20%2B%20Loop--Free%20Alternate%20FRR-0ea5e9?style=flat-square)
![Inter-Domain](https://img.shields.io/badge/Inter--Domain-Multi--Area%20OSPF%20ABR%20Filter%20%2B%20IS--IS%20L1%2FL2-6366f1?style=flat-square)
![Multi-Vendor](https://img.shields.io/badge/Multi--Vendor-Cisco%20IOS%20%7C%20Huawei%20VRP-f97316?style=flat-square)
![Automation](https://img.shields.io/badge/Automation-Python%20Zero--Touch%20API-22c55e?style=flat-square)

---

## 1. Executive Business Case & Architectural Overview

Real-time voice, financial trading, and synchronous storage replication across enterprise intranets cannot tolerate legacy IGP convergence windows (30–40 second OSPF dead timers) when an intermediate L2 optical/Ethernet segment fails without triggering physical carrier loss (`line-protocol down`) on adjacent router ports.

This project designs, automates, and validates a **sub-second resilient multi-protocol enterprise IGP architecture** integrating **Multi-Area OSPFv2** across Headquarters (`Area 0` + `Area 1`) with an **IS-IS (`49.0001`)** branch domain:

- **Indirect Layer-2 Failure Detection via BFD (`S5` Transit Segment):** Because `R1` and `R3` interconnect across intermediate L2 switch `S5` (`10.0.13.0/24`), a fiber break between `S5` and `R3` leaves `R1`'s physical interface `UP`. **Bidirectional Forwarding Detection (BFD)** (`500 ms × 4` lightweight UDP control-plane heartbeats) detects forwarding loss rapidly and signals OSPF + CEF immediately.
- **Data-Plane Pre-Computed Backup Next-Hop via OSPF LFA IP FRR (RFC 5286):** `R1` pre-computes and installs `R2` (`10.0.12.2`) as a **Loop-Free Alternate (LFA) Repair Path** in the FIB *before* any failure occurs, achieving **< 50 ms data-plane cutover** without waiting for SPF recalculation.
- **ABR LSDB & Routing Table Scale Control (`R3`):** Prefix-based Type-3 Summary LSA filtering (`area 1 filter-list prefix ... out` / `filter ip-prefix ... export`) prevents non-essential regional prefixes (`172.16.3.0/24`) from polluting the core Area 0 RIB/FIB.
- **Zero-Redistribution Branch Reachability via IS-IS Default Origination (`R4 → R5`):** Instead of redistributing hundreds of HQ OSPF prefixes into the lightweight Level-1 branch router `R5`, boundary L1/L2 router `R4` originates a deterministic default route (`0.0.0.0/0`) into IS-IS while maintaining optimal stub-style forwarding.

---

## 2. Network Topology (GNS3 Production Design)

![Enterprise Multi-Area OSPF FRR BFD & IS-IS Topology](docs/topology.png)

---

## 3. Fast-Reroute & Failure Recovery Mechanics

### 3.1 BFD + OSPF LFA Fast Reroute Cutover Sequence (`R1 → S5 → R3` Failure)

```mermaid
sequenceDiagram
    autonumber
    participant R1 as R1 (HQ Edge)<br/>LFA FRR + BFD
    participant S5 as S5 (L2 Transit Switch)<br/>10.0.13.0/24
    participant R2 as R2 (LFA Repair Node)<br/>10.0.12.2
    participant R3 as R3 (Core ABR)<br/>10.0.13.3

    Note over R1,R3: Steady State: Primary Path R1 -> S5 -> R3 | Pre-Installed LFA Repair Path via R2
    R1->>R3: BFD Control Echo/Async (10.0.13.1 <-> 10.0.13.3) UP
    Note right of S5: Link S5 <-> R3 Fails!<br/>R1 Et0/1 stays Physically UP
    R1--xR3: BFD Missed Multipliers -> Session DOWN (< 2s / Sub-50ms Hardware)
    Note over R1: FIB Instantly Switches Active Pointer to Pre-Computed LFA Backup (10.0.12.2)
    R1->>R2: Forward Traffic Zero-Loss via LFA Repair Path (10.0.12.0/24)
    R2->>R3: Deliver Traffic via 10.0.23.0/24 (Inequality: Dist(R2,R3) < Dist(R2,R1) + Dist(R1,R3))
    Note over R1,R3: Background OSPF SPF Converges Cleanly Without Packet Blackholing
```

### 3.2 LFA Loop-Free Inequality Proof (RFC 5286)
For neighbor $N$ (`R2`) to qualify as a valid Loop-Free Alternate from source $S$ (`R1`) toward destination $D$ (`R3` / `Area 1`):
$$\text{Distance}_{opt}(N, D) < \text{Distance}_{opt}(N, S) + \text{Distance}_{opt}(S, D)$$
With uniform Ethernet OSPF cost $10$:
$$\text{Cost}(R2 \to R3) = 10 < \text{Cost}(R2 \to R1) + \text{Cost}(R1 \to R3) = 10 + 10 = 20 \quad \checkmark$$
Therefore `R2` is guaranteed never to loop repaired packets back to `R1`.

---

## 4. IP Addressing & Protocol Domain Plan

| Device | Role | Cisco IOS Port | Huawei VRP Port | IPv4 Subnet | Routing Domain & Feature |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **R1** | Core Edge | `Loopback0` | `LoopBack1` | `10.0.1.1/24` | OSPF Area 0 (`router-id 10.0.1.1`) |
| | | `Ethernet0/1` | `GE0/0/1` | `10.0.13.1/24` | OSPF Area 0 + BFD + LFA Primary (via `S5`) |
| | | `Ethernet0/0` | `GE0/0/2` | `10.0.12.1/24` | OSPF Area 0 + BFD + LFA Repair Link (to `R2`) |
| **S5** | L2 Transit | `Et0/1`, `Et0/3` | `GE0/0/1`, `GE0/0/3` | Layer 2 VLAN 1 | Simulates switched metro fiber segment |
| **R2** | LFA Transit | `Loopback0` | `LoopBack0` | `10.0.2.2/24` | OSPF Area 0 |
| | | `Ethernet0/1` | `GE0/0/3` | `10.0.12.2/24` | OSPF Area 0 + BFD (to `R1`) |
| | | `Ethernet0/0` | `GE0/0/2` | `10.0.23.2/24` | OSPF Area 0 + BFD (to `R3`) |
| **R3** | Core ABR | `Loopback0` | `LoopBack0` | `10.0.3.3/24` | OSPF Area 0 |
| | | `Ethernet0/1` | `GE0/0/1` | `10.0.13.3/24` | OSPF Area 0 + BFD (via `S5`) |
| | | `Ethernet0/0` | `GE0/0/3` | `10.0.23.3/24` | OSPF Area 0 + BFD (to `R2`) |
| | | `Ethernet0/2` | `GE0/0/2` | `10.0.34.3/24` | OSPF Area 1 + ABR Type-3 Prefix Filter |
| **R4** | OSPF/IS-IS Boundary | `Loopback0` | `LoopBack0` | `10.0.4.4/24` | OSPF Area 1 |
| | | `Loopback3` | `LoopBack3` | `172.16.3.1/24` | OSPF Area 1 *(Filtered at ABR `R3`)* |
| | | `Ethernet0/0` | `GE0/0/3` | `10.0.34.4/24` | OSPF Area 1 + BFD (to `R3`) |
| | | `Ethernet0/1` | `GE0/0/2` | `10.0.45.4/24` | IS-IS `49.0001` (`L1-2`, Default Originate) |
| **R5** | Branch Router | `Loopback0` | `LoopBack0` | `10.0.5.5/24` | IS-IS `49.0001` (`Level-1` Only) |
| | | `Ethernet0/0` | `GE0/0/3` | `10.0.45.5/24` | IS-IS `49.0001` (`Level-1` Only) |

---

## 5. Multi-Vendor Implementation Reference (Cisco IOS ↔ Huawei VRP)

Full configurations are located in [`configs/cisco-ios/`](configs/cisco-ios/) and [`configs/huawei-vrp/`](configs/huawei-vrp/).

| Feature | Cisco IOS (`15.x`) | Huawei VRP (`AR-Series`) |
| :--- | :--- | :--- |
| **OSPF + BFD Binding** | `bfd interval 500 min_rx 500 multiplier 4` *(int)*<br>`bfd all-interfaces` *(router ospf)* | `bfd` *(global)*<br>`bfd all-interfaces enable` *(ospf)*<br>`ospf bfd min-tx-interval 500 min-rx-interval 500 detect-multiplier 4` |
| **OSPF LFA IP FRR** | `fast-reroute per-prefix enable prefix-priority low` | `ospf 1` → `frr` → `loop-free-alternate` |
| **ABR Type-3 Route Filter** | `ip prefix-list FILTER_A1 deny 172.16.3.0/24`<br>`area 1 filter-list prefix FILTER_A1 out` | `ip ip-prefix 1 deny 172.16.3.0 24`<br>`area 0.0.0.1` → `filter ip-prefix 1 export` |
| **IS-IS Default Route Originate** | `router isis 1`<br>` is-type level-1-2`<br>` default-information originate` | `isis 1`<br>` default-route-advertise always level-1-2` |

---

## 6. Repository Structure & Zero-Touch Automation

```text
enterprise-igp-fast-convergence-frr-bfd/
├── README.md
├── docs/
│   ├── topology.png                   # High-DPI rendered GNS3 architecture diagram
│   └── topology.svg                   # Scalable vector topology source
├── topology/
│   └── enterprise_igp_frr_bfd.gns3    # Portable GNS3 project file
├── configs/
│   ├── cisco-ios/                     # Production Cisco IOS configs (R1-R5, S5)
│   └── huawei-vrp/                    # Equivalent Huawei VRP configs (R1-R5)
└── automation/
    ├── deploy_topology.py             # Automated GNS3 REST API topology builder
    ├── push_configs.py                # Zero-touch Telnet control-plane provisioning
    ├── verify_network.py              # Automated BFD, LFA FRR, ABR filter & IS-IS test suite
    └── requirements.txt
```

---

## 7. Production Validation Highlights

1. **Pre-Computed LFA Backup Path Installed in FIB (`R1`):**
   - `show ip cef 10.0.3.3 detail` / `show ip route repair-paths` confirms primary path `10.0.13.3` (`Ethernet0/1`) and pre-installed `[R]` repair path `10.0.12.2` (`Ethernet0/0` via `R2`).
2. **BFD Session Health Across `S5` L2 Domain (`R1`, `R2`, `R3`, `R4`):**
   - `show bfd neighbors` confirms `Up` state across all four OSPF links (`10.0.13.0/24`, `10.0.12.0/24`, `10.0.23.0/24`, `10.0.34.0/24`) registered to client `OSPF` + `CEF`.
3. **ABR Prefix Filtering Enforcement (`R1` vs `R4`):**
   - `172.16.3.0/24` exists in `Area 1` (`R4`), is blocked by `R3`'s outbound ABR filter-list, and is absent from `R1`/`R2`'s Area 0 RIB while `10.0.4.0/24` passes cleanly as `O IA`.
4. **IS-IS Default Route Delivery (`R5`):**
   - `R5` learns `i*L1 0.0.0.0/0 [115/10] via 10.0.45.4` from `R4` without importing HQ OSPF routes into the branch IS-IS LSDB.
