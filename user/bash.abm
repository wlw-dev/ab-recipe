---
version: 1
extends: bash
actions:
  user.monitor:
    label: 查看进程和 CPU 占用
    when: {mode: prompt, line_empty: true}
    run: {type: shell.line, text: top}
    agent: true
bindings:
  - {trigger: {kind: press, key: A}, action: user.monitor}
---
