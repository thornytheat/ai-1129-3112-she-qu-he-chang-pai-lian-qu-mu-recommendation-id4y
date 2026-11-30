> 本地环境准备见 [RUNNING.md](RUNNING.md)。当前执行环境不提供 Docker，不要先尝试 `docker compose`。

# 社区合唱排练曲目推荐

社区合唱指挥通过排练曲目单核对候选。音域覆盖、谱面角色完备、排练分钟与曲风平衡。

## 开始验证

```sh
docker compose up -d --build
docker compose exec -T app pytest -q
docker compose exec -T app python -m choirfolio.cli search primary
```

本地端口为 `18211`。查询接口为 `POST /api/v1/search`，接口清单位于 `/docs`。工作台从 `/` 打开。

```sh
docker compose exec -T app python -m choirfolio.cli cases
docker compose exec -T app python -m choirfolio.cli search exception
docker compose exec -T app python -m choirfolio.cli evaluate --cutoff 5
```

## 输入和复核

- 使用 `GET /api/v1/cases` 获取完整查询样例。将 `request` 对象发送到搜索接口，可修改业务条件进行复盘。
- 若需使用新台账，将文件挂载到容器并执行 `python -m choirfolio.cli inspect 请求.json --ledger 台账.json`。
- `results` 是放行且位于截位内的候选。`alternatives` 保留同一排序中的截位外项。`rejections` 带裁决理由和证据。
- 旧谱名认谱见回执 `legacy_titles`：撞名时可调用 `POST /api/v1/legacy_titles/confirm` 由指挥确认，
  确认仅对同一查询单（请求体指纹）生效，原单重试不改换、换单重新认名。
- [字段及计算](docs/SPEC.md) · [模块与边界测试](docs/DEPTH.md) · [旧谱名认谱设计](docs/LEGACY_TITLES.md)

| 业务模块 | 查询入口 |
|---|---|
| `rehearsal_brief` | `/api/v1/rehearsal_brief` |
| `score_library` | `/api/v1/score_library` |
| `legacy_titles` | `/api/v1/legacy_titles` |
| `repertoire_neighbors` | `/api/v1/repertoire_neighbors` |
| `voice_coverage` | `/api/v1/voice_coverage` |
| `rehearsal_load` | `/api/v1/rehearsal_load` |
| `conductor_notes` | `/api/v1/conductor_notes` |
