---
version: 1
id: top
kind: tui
match: [top]
launch: {title: 系统监视器, requires: [top], argv: [top]}
actions:
  quit: {agent: true, label: 返回终端, when: {mode: main}, run: {type: key, key: q}}
bindings:
  - {trigger: {kind: press, key: B}, action: quit}
---
进程监视器。退出后由宿主重新识别前台进程，不预设返回的应用。
