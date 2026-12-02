# Third-party notices

## ps3recomp (MIT)

The files in `patches/` are modifications of files from ps3recomp v0.20.0 (commit d81c393), and `port/*.inc` are built
against its runtime and project template. ps3recomp's notice:

```
MIT License

Copyright (c) 2026 Ned Heller / sp00nznet

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## RPCS3 (GPL-2.0)

RPCS3 (https://github.com/RPCS3/rpcs3) is used only as a separate program for reference runs. Its public source was read to
understand data layouts and the NID scheme. No RPCS3 source code is included in this repository.

## rapidhash (MIT)

`tools/diagnostics/hashtool.cpp` includes `rapidhash.h` from https://github.com/Nicoshev/rapidhash. That header is not bundled;
fetch it yourself and keep its license notice.
