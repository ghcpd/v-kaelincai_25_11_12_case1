from pathlib import Path
p = Path('Project_A_Monolith/src/tasks_service.py')
s = p.read_text()
# find the last occurrence of 'def _noop_141' that does not contain '->'
idx = s.rfind('def _noop_141()')
if idx == -1:
    print('no incomplete signature found')
else:
    # ensure it's not a typed signature
    typed_idx = s.rfind('def _noop_141() ->')
    if typed_idx == idx:
        print('no incomplete signature')
    else:
        # replace the exact text with typed signature and return
        pre = s[:idx]
        post = s[idx+len('def _noop_141()'):]
        new = pre + 'def _noop_141() -> int:\n    return 141\n' + post
        p.write_text(new)
        print('replaced incomplete signature')
