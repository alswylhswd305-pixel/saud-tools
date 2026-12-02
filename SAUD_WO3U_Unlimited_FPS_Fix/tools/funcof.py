# funcof.py RVA... -- find the function (from .pdata) containing each RVA in the analysis image
import struct, sys
D = r"C:\Users\souds\Documents\Codex\SAUD_WO3U_Unlimited_FPS_Fix\research\private_noship\img.exe"
b = open(D, 'rb').read(); pe = struct.unpack_from('<I', b, 0x3c)[0]
pd_rva, pd_size = struct.unpack_from('<II', b, pe + 24 + 112 + 3 * 8)
ents = [struct.unpack_from('<III', b, pd_rva + i) for i in range(0, pd_size, 12)]
for a in sys.argv[1:]:
    r = int(a, 16)
    for s, e, u in ents:
        if s <= r < e:
            # follow chained unwind info to the primary function
            ui = u; ps = s
            while True:
                flags = b[ui] >> 3; cnt = b[ui + 2]
                if flags & 4:
                    off = ui + 4 + ((cnt + 1) & ~1) * 2; ps, pe2, ui = struct.unpack_from('<III', b, off)
                else: break
            print('%s: chunk %x-%x  primary func %x' % (a, s, e, ps)); break
    else: print(a, 'no pdata')
