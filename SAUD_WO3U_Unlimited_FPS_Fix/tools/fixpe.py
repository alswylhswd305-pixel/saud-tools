# Turn an in-memory PE image dump into a file llvm-objdump can read (raw offsets = RVAs). Local analysis only.
import struct, sys
b = bytearray(open(sys.argv[1], 'rb').read())
pe = struct.unpack_from('<I', b, 0x3c)[0]; nsec = struct.unpack_from('<H', b, pe + 6)[0]; opt = struct.unpack_from('<H', b, pe + 20)[0]
sec = pe + 24 + opt
for i in range(nsec):
    o = sec + 40 * i; vs, va = struct.unpack_from('<II', b, o + 8)
    struct.pack_into('<II', b, o + 16, vs, va)
open(sys.argv[2], 'wb').write(b)
