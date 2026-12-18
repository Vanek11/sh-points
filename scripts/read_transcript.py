# -*- coding: utf-8 -*-
"""Read a ZCode model-io JSONL transcript: print last N user messages + final assistant text."""
import json
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

path = sys.argv[1]
last_n = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 10
only_users = '--users' in sys.argv
show_todos = '--todos' in sys.argv

events = []
with open(path, 'r', encoding='utf-8', errors='replace') as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except Exception:
            pass

def user_texts(ev):
    """Extract user message texts from a model-io event."""
    out = []
    req = ev.get('request') or {}
    body = req.get('body') or {}
    for m in body.get('messages', []):
        if m.get('role') == 'user':
            content = m.get('content')
            if isinstance(content, str):
                out.append(content)
            elif isinstance(content, list):
                parts = []
                for c in content:
                    if isinstance(c, dict) and c.get('type') == 'text':
                        parts.append(c.get('text', ''))
                if parts:
                    out.append('\n'.join(parts))
    return out

def assistant_text(ev):
    resp = ev.get('response') or {}
    body = resp.get('body') or {}
    content = body.get('content')
    if isinstance(content, list):
        parts = []
        for c in content:
            if isinstance(c, dict) and c.get('type') == 'text':
                parts.append(c.get('text', ''))
        return '\n'.join(parts)
    if isinstance(content, str):
        return content
    return ''

# The transcript logs one event per model call; user history accumulates.
# To find NEW user messages, diff consecutive message lists.
prev = []
for i, ev in enumerate(events):
    texts = user_texts(ev)
    # find messages not in prev list (by exact match position walk)
    new = []
    j = 0
    for t in texts:
        if j < len(prev) and t == prev[j]:
            j += 1
        else:
            new.append(t)
    prev = texts
    if new:
        for t in new:
            # skip tool-result-looking payloads and auto-context reminders
            if t.startswith('[{') or '"tool_use_id"' in t[:200] or t.startswith('{"type"'):
                continue
            if "As you answer the user's questions" in t[:300]:
                continue
            print('=== USER MSG (event %d, %s) ===' % (i, ev.get('completedAt', '?')))
            print(t[:1500])
            print()

if show_todos:
    # scan for last TodoWrite tool_use inputs
    todos_found = []
    for ev in events:
        req = ev.get('request') or {}
        body = req.get('body') or {}
        for m in body.get('messages', []):
            content = m.get('content')
            if not isinstance(content, list):
                continue
            for c in content:
                if isinstance(c, dict) and c.get('type') == 'tool_use' and 'todo' in str(c.get('name', '')).lower():
                    todos_found.append((ev.get('completedAt'), c.get('input')))
    if todos_found:
        ts, inp = todos_found[-1]
        print('=== LAST TODO LIST (%s) ===' % ts)
        for t in inp.get('todos', []):
            print('[%s] %s' % (t.get('status', '?'), t.get('content', '')))
    else:
        print('no TodoWrite found')

if not only_users:
    # final assistant text = last event's assistant output
    for ev in reversed(events):
        t = assistant_text(ev)
        if t:
            print('=== LAST ASSISTANT TEXT (event %d, %s) ===' % (len(events) - 1, ev.get('completedAt', '?')))
            print(t[:3000])
            break
