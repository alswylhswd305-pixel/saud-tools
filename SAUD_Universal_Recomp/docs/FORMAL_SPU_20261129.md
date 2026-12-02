# SAUD Formal Validator: SPU helper semantics (2026-11-29 21:03)

Proof = for ALL inputs (and all immediate field values), the compiled x86-64 code of the helper equals the independent SPU ISA model (Z3 over angr's symbolic execution of the DLL built with the game's SPU flags). Only the mnemonics marked PROVEN are proven; the rest are not claimed. Floating point, memory, branches and channels are out of scope and remain covered only by the randomized equivalence harness.

Summary: {'PROVEN': 0, 'COUNTEREXAMPLE': 0, 'CONTRACT-MISMATCH': 0, 'UNPROVEN': 8}

| op | result | immediate contract | paths | seconds | detail |
|---|---|---|---|---|---|
| a | UNPROVEN |  |  |  | ModuleNotFoundError: No module named 'claripy' |
| ai | UNPROVEN |  |  |  | ModuleNotFoundError: No module named 'claripy' |
| and | UNPROVEN |  |  |  | ModuleNotFoundError: No module named 'claripy' |
| andbi | UNPROVEN |  |  |  | ModuleNotFoundError: No module named 'claripy' |
| il | UNPROVEN |  |  |  | ModuleNotFoundError: No module named 'claripy' |
| selb | UNPROVEN |  |  |  | ModuleNotFoundError: No module named 'claripy' |
| sf | UNPROVEN |  |  |  | ModuleNotFoundError: No module named 'claripy' |
| shli | UNPROVEN |  |  |  | ModuleNotFoundError: No module named 'claripy' |
