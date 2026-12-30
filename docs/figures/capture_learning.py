"""Run the report's example (two learning methods) on the public starter, and keep what ros prints.

    python3 -B capture_learning.py <starter checkout, v1.9.0> <log folder>

Four paths and a restoration control, in Chinese. After the paper is corrected on group 2: "reconfirm" (ros recheck shows the change, then only the
pinned version is changed), "unread" (the same without ros recheck) and "narrow" (J' is admitted, J kept as history).
"extend" is Section 4.6: the source never changes, and an assistant's proposal carries J to the test a week later, which the
paper did not run. Adapted from docs/figures/capture_tracking.py of the starter. The example is fictional, the date is
fixed, and terminal answers are typed by this script on a pseudo-terminal: the ledger shows the terminal entry, not a person.
"""
import re, shutil, sys
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

BASE, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
sys.dont_write_bytecode = True
sys.path.insert(0, str(BASE / 'scripts'))
import ros, ros_demo as demo

SRC = '01_knowledge/papers/paper.md'
J = '即时测验中，A 在两组材料上的平均分都高于 B。'
V1 = '''---
title: A 与 B 的比较（虚构）
id: paper
sensitivity: internal
---
# A 与 B 的比较（虚构）

学完立即测验，没有测一周以后。

## 第一组材料
平均分：A 78，B 72。

## 第二组材料
平均分：A 74，B 68。
'''
V2 = V1.replace('A 74，B 68', 'A 67，B 69')
PORTFOLIO = '''---
title: 选学习方法
sensitivity: internal
---
# 选学习方法

## Responsibility Items

### 选学习方法

- id: learning
- responsibility: lead
- accountable_owner: 本人
- role_summary: 作者
- lifecycle_phase: experiment_preparation
- state: mainline
- priority: P0
- question: 用 A 还是 B？
- next_step: 设计一周后测验的比较
- last_verified: 2026-09-20
- stale_after_days: 14
- target_date: 2026-12-01
- source_path: 01_knowledge/projects/learning.md
- judgments: j-a-over-b
'''


def capture(path):
    with TemporaryDirectory(prefix='learning-') as tmp:
        root, log = Path(tmp), []
        note, port = root / SRC, root / '06_active_context/research-portfolio.md'
        for folder in ('config', '06_active_context', '01_knowledge/papers', '01_knowledge/projects'):
            (root / folder).mkdir(parents=True)
        shutil.copyfile(BASE / 'examples/scheduler-demo-zh/config/ros.json', root / 'config/ros.json')
        (root / '01_knowledge/projects/learning.md').write_text('---\ntitle: 选学习方法\nid: learning\nsensitivity: internal\n---\n# 选学习方法\n')
        note.write_text(V1)
        port.write_text(PORTFOLIO)
        day = date.fromisoformat(demo.TODAY)
        pin = ros.Context(root, day).boundary().snapshot.resolve(SRC)[1][:8]
        port.write_text(port.read_text() + f'\n> [!judgment] j-a-over-b\n> 结论：{J}\n> 适用条件：不涉及一周后的测验。\n> 依据：{SRC}@{pin}\n')
        demo.record_demo_fields(root)

        def run(*args, answer=''):
            shown = demo.run(root, *args, lang='zh-CN', answer=answer).replace(str(root.resolve()), '<root>').replace(str(root), '<root>')
            log.append('$ ros ' + ' '.join(args).replace(str(root), '<root>') + '\n' + shown)
            return shown

        def say(text): log.append('# ' + text + '\n')

        def items():
            context = ros.Context(root, day)
            state = context.ledger.derive_states()['issues']
            return [(r['rule_id'], state[i]['status']) for i, r in context.ledger.requirements().items() if 'j-a-over-b' in str(r.get('binding'))]

        def printed(name, shown): return re.search(rf'\n\n(> \[!judgment\] {name}\n(?:> .*\n)+)', shown).group(1)

        def replace(new):  # the starter prints the block; the user pastes it over the old one
            text = port.read_text(); i = text.index('> [!judgment] j-a-over-b\n'); j = text.find('\n\n', i)
            port.write_text(text[:i] + new.rstrip('\n') + (text[j:] if j > 0 else '\n'))

        def propose(name, conclusion, conditions):
            draft = root / 'draft.md'
            draft.write_text(f'> [!judgment] {name}\n> 结论：{conclusion}\n> 适用条件：{conditions}\n> 依据：{SRC}\n')
            candidate = re.search(r'ros admit (c-[0-9a-f]+)', run('propose', 'judgment', '--file', str(draft), '--target', 'commitment:learning')).group(1)
            port.write_text(port.read_text() + '\n' + printed(name, run('admit', candidate)))
            say(f'The printed block {name} is pasted after j-a-over-b.')
            run('today'); run('admit', '--confirm', name, answer='y')

        say('Session 1'); run('today'); run('admit', '--confirm', 'j-a-over-b', answer='y'); run('close')
        if path == 'extend':
            say('Session 2: the source is unchanged; an assistant drafts a judgment for the test a week later.')
            assert '没有要复核的事项' in run('today')
            propose('j-a-over-b-week', '一周后的测验中，A 的平均分也高于 B。', '两组材料。')
            assert '没有依据已变化的判断' in run('recheck')
            shown = run('close')
            assert '结果：完成（complete）；收尾时待办 0' in shown and '冲突' not in ''.join(log) and '矛盾' not in ''.join(log)
            assert J in port.read_text() and '一周后的测验中，A 的平均分也高于 B。' in port.read_text()
        else:
            note.write_text(V2)
            say('The paper note is corrected: group 2 now reads A 67, B 69. Session 2')
            run('today')
            if path != 'unread': run('recheck')
            assert ('basis_recheck', 'open') in items()
            if path == 'restore':
                before = port.read_bytes()
                note.write_text(V1)
                run('recheck')
                assert ('basis_recheck','resolved') in items()
                assert before == port.read_bytes()
                say(f'restored without reconfirmation: {items()}')
                run('close')
            elif path == 'narrow':
                propose('j-a-over-b-group1', '即时测验中，A 在第一组材料上的平均分高于 B。', '更正后第二组材料上 B 略高；不涉及一周后的测验。')
                say(f'items after the narrower judgment: {items()}')
                replace(printed('j-a-over-b', run('admit', '--history', 'j-a-over-b', answer='y')))
                run('today')
            else:
                before = port.read_text()
                replace(printed('j-a-over-b', run('admit', '--reconfirm', 'j-a-over-b')))
                assert before != port.read_text() and J in port.read_text()
                say('The printed block is pasted as it is; the conclusion line is unchanged.')
                run('today')
                say(f'items after paste: {items()}')
            if path != 'restore':
                run('admit', '--confirm', 'j-a-over-b', answer='y')
                assert '结果：完成（complete）；收尾时待办 0，待答或延期 0' in run('close')
        assert all(status == 'resolved' for _, status in items()), items()
        say(f'items: {items()}')
        card = port.read_text()
        say('the judgments left in the card\n' + card[card.index('> [!judgment]'):])
        (OUT / f'example-{path}.txt').write_text('\n'.join(log))
        return card


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    cards = {path: capture(path) for path in ('reconfirm', 'unread', 'narrow', 'extend', 'restore')}
    assert cards['reconfirm'] == cards['unread'] != cards['narrow']
    print('reconfirm = unread, byte for byte; narrow differs; extend: both judgments stand, no conflict reported')
