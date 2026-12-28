---
version: 1
id: bash
kind: tui
match: [bash]
actions:
  history.previous:
    label: 上一条历史
    when: {mode: prompt}
    run: {type: key, key: Up}
bindings:
  - {trigger: {kind: press, key: UP}, action: history.previous}
---
当前是 Bash。区分编辑命令行、查询、执行与听写。用户要求完成一件事时，理解目标；只有明确要输入文字时才原样听写。不要把未知主机或用户名补成猜测的地址。
