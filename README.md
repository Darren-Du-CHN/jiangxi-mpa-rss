# 江西省药监局「公示公告」RSS

本项目定时读取江西省药监局栏目页面内嵌的 `listData.articleList`，生成标准 RSS 2.0 文件。

## 启用步骤

1. 在 GitHub 新建一个公开仓库，例如 `jiangxi-mpa-rss`。
2. 将本项目中的全部文件上传到仓库（保留 `.github/workflows/update-rss.yml` 路径）。
3. 进入仓库 **Settings → Pages**，将 **Build and deployment → Source** 设为 **Deploy from a branch**，Branch 选 `main`，目录选 `/docs`，保存。
4. 进入 **Actions**，启用工作流；手动运行一次 **Update Jiangxi MPA RSS**。
5. 等待 `docs/rss.xml` 生成，并确认 Pages 部署完成。

## Inoreader 订阅地址

`https://你的GitHub用户名.github.io/jiangxi-mpa-rss/rss.xml`

如果仓库名称不是 `jiangxi-mpa-rss`，请把地址中的仓库名换成实际名称。

## 说明

- 默认每 30 分钟检查一次；GitHub Actions 的定时任务可能有延迟。
- 当前源页面 HTML 内嵌的文章列表为 15 条，因此首次可获取的历史文章数量受源页面限制。
- 本程序不调用站点后台接口，只读取栏目公开页面。
- 如果网站改版或移除 `listData.articleList`，工作流会报错，不会用空内容覆盖旧 RSS。
