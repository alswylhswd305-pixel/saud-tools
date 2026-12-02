# dis.py RVA_START RVA_END [more ranges...] -- disassemble the local analysis image, addresses shown as RVAs (rXXXXXX).
import re, struct, subprocess, sys
D = r"C:\Users\souds\Documents\Codex\SAUD_WO3U_Unlimited_FPS_Fix\research\private_noship\img.exe"
OBJ = r"C:\Users\souds\Documents\Codex\2026-10-28\task\llvm_portable\unpacked\clang+llvm-23.1.4-x86_64-pc-windows-msvc\bin\llvm-objdump.exe"
b = open(D, 'rb').read(4096); pe = struct.unpack_from('<I', b, 0x3c)[0]; BASE = struct.unpack_from('<Q', b, pe + 24 + 24)[0]
args = sys.argv[1:]
for i in range(0, len(args), 2):
    s, e = int(args[i], 16), int(args[i + 1], 16)
    out = subprocess.run([OBJ, '-d', '--no-show-raw-insn', '--start-address=%#x' % (BASE + s), '--stop-address=%#x' % (BASE + e), D],
                         capture_output=True, text=True).stdout.splitlines()[6:]
    for l in out:
        l = re.sub(r'\b(?:0x)?([0-9a-f]{9,16})\b', lambda m: ('r%x' % (int(m.group(1), 16) - BASE)) if 0 <= int(m.group(1), 16) - BASE < 0x2000000 else m.group(0), l)
        print(l)
    print('----')
