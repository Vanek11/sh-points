# -*- coding: utf-8 -*-
import marshal
data = open(r'razlom_research/mp.pyc','rb').read()
code = marshal.loads(data[8:])
found = []
def walk(co):
    for c in co.co_consts:
        if hasattr(c, 'co_consts'):
            walk(c)
        elif isinstance(c, unicode) and 'DOCTYPE' in c:
            found.append(c)
walk(code)
h = found[0]
open(r'razlom_research/check_page.html','wb').write(h.encode('utf-8'))
print('html written', len(h))
