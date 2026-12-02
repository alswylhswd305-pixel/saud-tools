# scrub_paths.py DIR -- replace local absolute paths (user folder) in text files of a package with placeholders.
import os, re, sys
BS = chr(92)
proj = BS.join(['C:', 'Users', 'souds', 'Documents', 'Codex', 'SAUD_WO3U_Unlimited_FPS_Fix'])
pat = re.compile(re.escape(BS.join(['C:', 'Users', 'souds', ''])) + r'[^"\'\s]*')
for dp, dn, fn in os.walk(sys.argv[1]):
    for f in fn:
        p = os.path.join(dp, f)
        if not f.endswith(('.py', '.ps1', '.c', '.md', '.txt', '.bat', '.ini', '.def')): continue
        s = open(p, encoding='utf-8', errors='replace').read(); o = s
        s = s.replace(proj, '<project folder>'); s = pat.sub('<local path>', s)
        if s != o: open(p, 'w', encoding='utf-8').write(s); print('sanitized', p)
