---
name: oryon-native-code
description: "Use when considering Rust, C++ or Go, or when fixing performance in ORYON."
---

# Native code

Current stack: Python, C#, C++, TypeScript. Each extra language adds a build, a boundary and new bugs.

1. Profile (Unity Profiler, `python -X importtime`, a sampling profiler). Write the number down.
2. Try the cheap fix: algorithm, caching, batching, less work per frame.
3. Still hot: C++ for existing `native/` code; Rust for a new isolated module such as a many-agent
   simulation step, behind a small C ABI.
4. Go only for a separate long-running network service. ORYON does not need one today.

Require: a benchmark before and after, a test that both versions give the same results, safe failure
when the library is missing, and a CI build.
