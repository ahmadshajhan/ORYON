# What to take from research

Read each paper before you implement it. Use only what a test shows to help.

| Source | Idea | Use in ORYON |
|---|---|---|
| Generative Agents, arXiv:2304.03442 | Memory stream, retrieval, reflection, planning | Per-character memory and daily plans |
| Voyager, arXiv:2305.16291 | A growing library of verified skills | Save an action sequence only after it succeeds |
| Reflexion, arXiv:2303.11366 | Learn from written self-feedback on failures | Retry failed tasks with the lesson attached |
| LeWorldModel, arXiv:2603.19312 | End-to-end JEPA with a regulariser (SIGReg) against collapse | Research track: trained encoder, not a random one |
| Classic AI Scaffolding, arXiv:2609.01167 | LLM role-play can lose obligations and closure | Quests are explicit state machines; the LLM writes lines |
| Remembering Is Not Being Right, arXiv:2612.11030 | Long-running agents rarely check held state against its source | Check memory and PROGRESS.md against the real world and repo |
| Levels of AGI, arXiv:2311.02462 | Grade ability by performance and breadth | Inspiration for tiers. ORYON tiers are game tiers, not AGI |

## Tools
- uLipSync (MIT): audio-driven mouth shapes in Unity. https://github.com/hecomi/uLipSync
- Microsoft Rocketbox (MIT): rigged humans with viseme and ARKit blendshapes. https://github.com/microsoft/Microsoft-Rocketbox
- MPFB for Blender: GPL code, CC0 base assets. https://extensions.blender.org/add-ons/mpfb/
- MCP for Unity (MIT): lets the agent run tests and read the console. https://github.com/CoplayDev/unity-mcp
