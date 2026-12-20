"""Run the report's tracking example on the public starter, in a temporary copy, and keep what ros prints.

    python3 -B docs/figures/capture_tracking.py <public starter root> <new output dir>

Three paths are run in each language: "reconfirm" (only the pinned version is changed), "narrow" (a narrower judgment
J' is admitted and J is kept as history) and "extend" (before any correction, an assistant's judgment carries J to the
case the paper never tested, the target leaving the view and returning, citing the same unchanged note). Logs: <out>/<lang>-<path>.txt.

Fictional example: methods A and B, one paper note with two benchmark groups. Session 1 accepts J; the paper
note is then corrected on group 2; session 2 sees J again, then (observation 3) only the pinned version is
changed and the review closes while the sentence still says "both groups". Terminal answers are typed by this script
on a pseudo-terminal, so the ledger shows the terminal entry, not a person. The date is fixed."""
import sys, shutil, re
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import date
base, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
out.mkdir(parents=True, exist_ok=False)
sys.path.insert(0, str(base / 'scripts'))
import ros, ros_demo as demo

import itertools
for lang, path in itertools.product(('en', 'zh-CN'), ('reconfirm', 'narrow', 'extend')):
    zh = lang == 'zh-CN'
    L = lambda en, cn: cn if zh else en
    with TemporaryDirectory(prefix='tracking-') as t:
        root = Path(t)
        cfg = root / 'config/ros.json'; note = root / '01_knowledge/papers/paper.md'
        port = root / '06_active_context/research-portfolio.md'; card = root / '01_knowledge/projects/tracking.md'
        for p in (cfg, note, port, card): p.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(base / 'examples' / L('scheduler-demo', 'scheduler-demo-zh') / 'config/ros.json', cfg)
        title = L('Comparison of A and B (fictional)', 'A 与 B 的比较（虚构）')
        v1 = (f'---\ntitle: {title}\nid: paper\nsensitivity: internal\n---\n# {title}\n\n' +
              L('## Group 1\nSuccess: A 0.62, B 0.55.\n\n## Group 2\nSuccess: A 0.58, B 0.51.\n',
                '## 第一组\n成功率：A 0.62，B 0.55。\n\n## 第二组\n成功率：A 0.58，B 0.51。\n'))
        v2 = v1.replace(L('A 0.58, B 0.51', 'A 0.58，B 0.51'), L('A 0.52, B 0.53', 'A 0.52，B 0.53'))
        assert v1 != v2
        note.write_text(v1)
        proj = L('Choosing a tracker', '选跟踪方法')
        card.write_text(f'---\ntitle: {proj}\nid: tracking\nsensitivity: internal\n---\n# {proj}\n')
        port.write_text(f"""---
title: {proj}
sensitivity: internal
---
# {proj}

## Responsibility Items

### {proj}

- id: tracking
- responsibility: lead
- accountable_owner: {L('You', '本人')}
- role_summary: {L('Author', '作者')}
- lifecycle_phase: experiment_preparation
- state: mainline
- priority: P0
- question: {L('Should we use A or B?', '用 A 还是 B？')}
- next_step: {L('Plan the target-returns experiment', '设计目标回来情形的实验')}
- last_verified: 2026-09-20
- stale_after_days: 14
- target_date: 2026-12-01
- source_path: 01_knowledge/projects/tracking.md
- judgments: j-a-over-b
""")
        day = date.fromisoformat(demo.TODAY)
        src = '01_knowledge/papers/paper.md'
        pin = ros.Context(root, day).boundary().snapshot.resolve(src)[1][:8]
        claim = L('While the target stays in view, A beats B on both groups.', '目标一直在画面中时，A 在两组上都比 B 好。')
        block = ('\n> [!judgment] j-a-over-b\n> ' + L('Conclusion: ', '结论：') + claim + '\n> ' +
                 L('Conditions: Not the case where the target leaves the view and returns.', '适用条件：不涉及目标离开画面后再回来的情形。') +
                 '\n> ' + L('Basis: ', '依据：') + src + '@' + pin + '\n')
        with port.open('a') as f: f.write(block)
        demo.record_demo_fields(root)
        log = []
        def run(*args, answer=''):
            s = demo.run(root, *args, lang=lang, answer=answer); log.append('$ ros ' + ' '.join(args) + '\n' + s); return s
        def note_(s): log.append('# ' + s + '\n')
        def items():
            c = ros.Context(root, day); st = c.ledger.derive_states()['issues']
            return [(r['rule_id'], st[i]['status']) for i, r in c.ledger.requirements().items() if 'j-a-over-b' in str(r.get('binding'))]
        note_('Session 1'); run('today'); run('admit', '--confirm', 'j-a-over-b', answer='y'); run('close')
        note_('items after session 1: %s' % items())
        if path == 'extend':
            note_('Session 2: the source is unchanged; an assistant drafts a judgment for the untested case.')
            run('today')
            draft = root / 'draft.md'
            draft.write_text('> [!judgment] j-a-over-b-returns\n> ' + L('Conclusion: ', '结论：') +
                L('When the target leaves the view and returns, A also beats B.', '目标离开画面再回来时，A 也比 B 好。') + '\n> ' +
                L('Conditions: Both groups.', '适用条件：两组。') + '\n> ' + L('Basis: ', '依据：') + src + '\n')
            run('propose', 'judgment', '--file', str(draft), '--target', 'commitment:tracking')
            cand = re.search(r'ros admit (c-[0-9a-f]+)', log[-1]).group(1)
            shown = run('admit', cand)
            m = re.search(r'\n\n(> \[!judgment\] j-a-over-b-returns\n(?:> .*\n)+)', shown)
            with port.open('a') as f: f.write('\n' + m.group(1))
            note_('The printed block is pasted after J.')
            run('today'); run('admit', '--confirm', 'j-a-over-b-returns', answer='y'); run('recheck'); run('close')
            note_('items: %s' % items())
            (out / f'{lang}-{path}.txt').write_text('\n'.join(log)); print(lang, path, items()); continue
        note_('The paper note is corrected: group 2 now reads A 0.52, B 0.53.'); note.write_text(v2)
        note_('Session 2'); run('today'); run('recheck'); run('close')
        note_('items after session 2: %s' % items())
        note_('Session 3'); run('today')
        if path == 'narrow':
            draft = root / 'draft.md'
            draft.write_text('> [!judgment] j-a-over-b-group1\n> ' + L('Conclusion: ', '结论：') +
                L('While the target stays in view, A beats B on group 1.', '目标一直在画面中时，A 在第一组上比 B 好。') + '\n> ' +
                L('Conditions: Group 2 no longer shows a lead after the correction; not the case where the target returns.', '适用条件：更正后第二组上不再领先；不涉及目标回来的情形。') +
                '\n> ' + L('Basis: ', '依据：') + src + '\n')
            run('propose', 'judgment', '--file', str(draft), '--target', 'commitment:tracking')
            cand = re.search(r'ros admit (c-[0-9a-f]+)', log[-1]).group(1)
            shown = run('admit', cand)
            m = re.search(r'\n\n(> \[!judgment\] j-a-over-b-group1\n(?:> .*\n)+)', shown)
            with port.open('a') as f: f.write('\n' + m.group(1))
            note_('The printed block for the narrower judgment is pasted after J.')
            run('admit', '--confirm', 'j-a-over-b-group1', answer='y')
            note_('items after the narrower judgment: %s' % items())
            shown = run('admit', '--history', 'j-a-over-b', answer='y')
            m = re.search(r'\n\n(> \[!judgment\] j-a-over-b\n(?:> .*\n)+)', shown)
            if m:
                text = port.read_text(); i = text.index('> [!judgment] j-a-over-b\n'); j = text.find('\n\n', i)
                port.write_text(text[:i] + m.group(1).rstrip('\n') + text[j:])
                note_('The printed block for J is pasted.')
                run('today'); run('admit', '--confirm', 'j-a-over-b', answer='y')
            run('close')
            note_('items: %s' % items())
            (out / f'{lang}-{path}.txt').write_text('\n'.join(log)); print(lang, path, items()); continue
        shown = run('admit', '--reconfirm', 'j-a-over-b')
        note_('items before paste: %s' % items())
        m = re.search(r'\n\n(> \[!judgment\] j-a-over-b\n(?:> .*\n)+)', shown)
        new = bool(m)
        if new:
            text = port.read_text(); i = text.index('> [!judgment] j-a-over-b'); j = text.find('\n\n', i)
            port.write_text(text[:i] + m.group(1).rstrip('\n') + (text[j:] if j > 0 else '\n'))
            assert claim in port.read_text()
            note_('The printed block is pasted as it is; the conclusion line is unchanged.')
            run('today'); note_('items after paste: %s' % items())
            run('admit', '--confirm', 'j-a-over-b', answer='y'); note_('items after terminal confirm: %s' % items())
            run('close')
        (out / f'{lang}-{path}.txt').write_text('\n'.join(log))
        print(lang, 'done', items())
