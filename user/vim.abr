---
version: 1
extends: vim
actions:
  user.python:
    label: 运行当前 Python 文件
    when: {mode: normal, filetype: python, saved: true, named: true}
    run: {type: vim.ex, text: "execute '!python ' . shellescape(expand('%:p'), 1)"}
bindings:
  - {trigger: {kind: press, key: A}, action: user.python}
  - {trigger: {kind: press, key: X}, action: insert}
---
