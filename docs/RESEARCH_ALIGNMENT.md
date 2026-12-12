# Academic alignment
## Evidence from the presentation
Slides 4–7 motivate centralized management, access control, activity visibility, unauthorized-operation detection and validation. Slides 8–9 provide a five-paper survey and a research-to-implementation mapping. Slide 10 proposes registration, permission-based access, runtime validation, logging, alerts and an administrator dashboard. Slide 11 illustrates the approved and blocked branches. Slide 12 names Alaa Khamis as the architectural reference for agent interactions and evaluation. Slides 13–17 establish the technology constraints and local prototype objectives. Slide 18 supplies the bibliography below.

## Bibliography as supplied
1. L. Yashwanth, S. U. Rishwanth and R. M. Shiny, “Agentic AI Frameworks: Orchestration Architectures and Autonomous LLM-Based Reasoning Systems,” IEEE ICIICS, 2026.
2. S. AlZu'bi and A. Mughaid, “From Chatbots to Agentic AI: Digital Agents Transforming FinTech,” IEEE ComManTel, 2025.
3. X. Li, P. Wang and E. Nakahara, “Harness Engineering for Multi-Agent Data Visualization with Small Language Models,” IEEE MIPR, 2026.
4. P. Petrovič et al., “LLM Agents in Software Development: A Systematic Mapping Study of Capabilities, Failure Modes, and Governance Guardrails,” IEEE INES, 2026.
5. A. Khamis, “Agentic AI Systems: Architecture and Evaluation Using a Frictionless Parking Scenario,” IEEE Access, Vol. 13, pp. 126052–126069, 2025. [DOI](https://doi.org/10.1109/ACCESS.2025.3590264)

## Themes and engineering interpretations
| Reference | Theme in the presentation | Engineering interpretation | Observable experiment |
|---|---|---|---|
| R1 | Orchestration and reasoning | Bounded model/tool iterations | E01 and E12 |
| R2 | Specialized roles and governance | Narrow grants and action recording | E03–E05 |
| R3 | Multi-agent harness and visibility | Parent/child correlation and recipient tools | E09 |
| R4 | Failure modes and guardrails | Independent typed validation, denial and terminal errors | E06–E08 and E11 |
| R5 | Agent interactions, coordination and evaluation | Delegation with return-to-caller and a repeatable lab | E09, E10, latency and trace metrics |

The parking paper's abstract and DOI identify a scenario for evaluating specialized cooperating agents. The AVX Store dataset, tool gateway, workflow ceiling, scoring rules and deterministic protocol fixtures are local design choices. The build does not replicate the parking experiment. Full-text verification of all five papers remains outstanding. Entries R1–R4 follow the college deck. The R2 title and conference also match the [IEEE publication record](https://ieeexplore.ieee.org/abstract/document/11368345). The R4 title and venue match the [indexed proceedings record](https://eurekamag.com/research/110/382/110382876.php). [Base paper record](https://www.researchgate.net/publication/393786978_Agentic_AI_Systems_Architecture_and_Evaluation_using_a_Frictionless_Parking_Scenario)

## Measurements
Only local measurements are reported in VERIFICATION_REPORT.md. Offline trials establish implementation behavior for the supplied synthetic inputs. Each live experiment requires its own provider, model, settings, date, sample count and evidence. The dashboard illustrations on slide 11 supply no experimental observations.

Final live E09 produced one passing Groq coordination trial. This observation concerns the local fixture only; cross-provider performance is unmeasured. See [final audit](../FINAL_AUDIT.md).
