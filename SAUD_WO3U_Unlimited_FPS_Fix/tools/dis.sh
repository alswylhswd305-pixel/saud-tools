#!/bin/bash
# dis.sh RVA_START RVA_END  -- disassemble the local analysis image (addresses printed as RVAs)
D=/c/Users/souds/Documents/Codex/SAUD_WO3U_Unlimited_FPS_Fix/research/private_noship
OBJ="/c/Users/souds/Documents/Codex/2026-10-28/task/llvm_portable/unpacked/clang+llvm-23.1.4-x86_64-pc-windows-msvc/bin/llvm-objdump.exe"
BASE=$(python -c "import struct;b=open(r'$(cygpath -w $D)img.exe','rb').read(4096);pe=struct.unpack_from('<I',b,0x3c)[0];print(hex(struct.unpack_from('<Q',b,pe+24+24)[0]))")
S=$(printf "0x%x" $((BASE + $1))); E=$(printf "0x%x" $((BASE + $2)))
"$OBJ" -d --no-show-raw-insn --start-address=$S --stop-address=$E $D/img.exe | tail -n +7 | python -c "
import sys,re
base=$BASE
for l in sys.stdin:
    l=re.sub(r'([0-9a-f]{9,16})', lambda m: ('r%x'%(int(m.group(1),16)-base)) if 0<=int(m.group(1),16)-base<0x2000000 else m.group(1), l.rstrip())
    print(l)
"
