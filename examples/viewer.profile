---
version: 1
id: viewer
kind: gui
match: [org.example.Viewer]
actions:
  zoom: {agent: true, label: 放大, when: {can_zoom: true}, run: {type: app.action, name: zoom-in}}
bindings:
  - {trigger: {kind: press, key: A}, action: zoom}
---
虚构的原生查看器。应用适配器提供放大动作及其可用状态。
