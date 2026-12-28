---
version: 1
id: vim
kind: tui
match: [vim, vim.basic]
actions:
  left:  {label: 左移, when: {mode: normal}, run: {type: key, key: h}}
  down:  {label: 下移, when: {mode: normal}, run: {type: key, key: j}}
  up:    {label: 上移, when: {mode: normal}, run: {type: key, key: k}}
  right: {label: 右移, when: {mode: normal}, run: {type: key, key: l}}
  insert: {label: 插入, when: {mode: normal}, run: {type: key, key: i}}
  normal: {label: 退出插入, when: {mode: insert}, run: {type: key, key: Escape}}
  save: {agent: true, label: 保存, when: {mode: normal, named: true}, run: {type: vim.ex, text: write}}
  undo: {label: 撤销, when: {mode: normal}, run: {type: key, key: u}}
  redo: {label: 重做, when: {mode: normal}, run: {type: key, key: Ctrl-r}}
  find: {label: 查找, when: {mode: normal}, run: {type: key, key: /}}
bindings:
  - {trigger: {kind: press, layer: fn, key: A}, action: save}
  - {trigger: {kind: radial, slot: N}, action: save}
  - {trigger: {kind: radial, slot: E}, action: redo}
  - {trigger: {kind: radial, slot: S}, action: find}
  - {trigger: {kind: radial, slot: W}, action: undo}
  - {trigger: {kind: press, key: LEFT}, action: left}
  - {trigger: {kind: press, key: DOWN}, action: down}
  - {trigger: {kind: press, key: UP}, action: up}
  - {trigger: {kind: press, key: RIGHT}, action: right}
  - {trigger: {kind: press, key: A}, action: insert}
  - {trigger: {kind: press, key: B}, action: normal}
---
先确认模式。在插入模式下保护用户正在编辑的文字。运行磁盘上的文件前检查是否已保存。
