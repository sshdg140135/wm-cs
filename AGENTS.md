# AGENTS.md — wm-cs 项目规则

## 文件职责

- 本文件是项目规则的唯一来源；规则相关的修改与新增都在本文件完成。
- 根目录 `CLAUDE.md` 只路由到本文件，不承载任何具体规则内容。

## Git 自动提交

- 每当一轮任务的验收确认通过（用户确认通过，或按 `.docs/dev-tasks.md` §0.3 收工流程验收通过）时，必须由 Claude 主动执行 git 提交，不要等用户提醒。
- 提交前先 `git add` 相关文件并检查 `git status`，确认无误后提交；提交信息用中文概括本轮改动（类型前缀可用 feat/fix/chore/docs 等），并带上约定的 Co-Authored-By 行。
- 提交信息注明任务 ID（如 `feat(T0.2): CI 流水线`），只提交本轮相关文件，不提交未验收的改动。
- 若目录尚未初始化为 git 仓库，先 `git init`（默认分支 main）。
- 仓库不启用 PR 强制，允许直推 `main`；每轮验收以「push 后 GitHub Actions CI 全绿」为准，不以 PR 合并为流程依赖。

## 开发流程

- 逐任务开发以 `.docs/dev-tasks.md` 为唯一入口：开工读 §0 + §1，找第一个 ☐/🔨 任务；收工标记状态、追加进度日志、更新当前状态表。
- 只按任务所属里程碑的「前置阅读」清单加载文档章节，禁止整文件加载 design.md / mvp-development-plan.md（防上下文溢出）。
- 设计问题或范围变更记入台账 §5，未经人工确认不修改 design.md / mvp-development-plan.md。

## staging 与部署

- 本地 Docker VM 即 staging：`bash deploy/staging/up.sh`（或 `make staging`）一键部署，验收 `bash deploy/staging/verify.sh`；与 `deploy/k8s/` 清单同镜像、同环境变量契约，切生产只换编排。
- 镜像构建/重建后必须 `--no-build` 以外路径重跑 up.sh 或显式 `docker build` 三个镜像（cs-server / ai-python / web），不可只重启容器。
- 涉及部署清单（compose/k8s）的改动必须过 `kubectl kustomize deploy/k8s` 渲染校验（CI k8s job 同口径）。