from pathlib import Path
p = Path('Project_A_Monolith/src/tasks_service.py')
s = p.read_text()
lines = s.splitlines(True)
changed = False
for i,l in enumerate(lines):
    if 'def _noop_141' in l:
        print('Found line', i, repr(l))
        if l.strip() == 'def _noop_141()':
            print('Found exact match at', i)
        if l.strip().startswith('def _noop_141'):
            # print following lines to know structure
            for j in range(i, min(i+6, len(lines))):
                print('   next', j, repr(lines[j]))
            if i+1 < len(lines) and 'return' not in lines[i+1] and '->' not in l:
                lines[i] = 'def _noop_141() -> int:\n'
                lines.insert(i+1, '    return 141\n')
                changed = True
                break
if changed:
    p.write_text(''.join(lines))
    print('Fixed def _noop_141()')
else:
    print('No change')
