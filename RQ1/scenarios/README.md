# A — Semantic enforcement scenarios

| Case | Requirement |
|---|---|
| A1 | Source IP restriction at the edge firewall |
| A2 | Destination IP and TCP port restriction at a firewall |
| A3 | Inbound URL/path restriction at the WAF |
| A4 | Outbound URL restriction at both proxies |
| A5 | Inbound User-Agent restriction at the WAF |
| A6 | Outbound User-Agent restriction at both proxies |
| A7 | Outbound domain restriction at both proxies |

Each case provides the HSPL, case-specific model/knowledge YAML files, independent expectations, native configurations and observed traffic before, during and after enforcement. A6 uses the explicit knowledge/capability extension documented in its input fixture and recorded verdict; the original frozen baseline was not claimed to support it without that extension. All application-layer tests concern HTTP traffic.
