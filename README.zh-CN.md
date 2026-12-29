# AssayGuard 科研数据体检

**先查数据，再做统计。** 这是一个开源、离线、零第三方 Python 依赖的小工具。它检查长表 CSV 中的技术重复、样本独立性、重复测量、单位混用、缺失对照以及配对不完整等结构问题，提醒审查将非独立测量当作生物学重复的伪重复（pseudoreplication）风险。

![真实数据审计：66 条测量不等于 66 名独立受试者](docs/assayguard-proof.svg)

## 30 秒体验：无需安装 Python

直接[打开中文版在线演示](https://minzhebu0429-max.github.io/assayguard/quick-demo.zh-CN.html) · [English demo](https://minzhebu0429-max.github.io/assayguard/)。无需下载、注册或上传数据。演示回放两份合成案例的真实审计结果，不审计您自己的数据、不追踪用户。两个在线链接均已在桌面 Chrome 实测；完全相同的发布版 HTML 也通过 Chromium 小屏和触屏模拟测试，尚未在实体手机实测。

如无法联网，可在 GitHub 页面点击 Download raw file 下载[中文版 HTML](docs/quick-demo.zh-CN.html)或[英文版 HTML](docs/quick-demo.html)，用浏览器离线打开。

Codex 用户可以安装完整 Skill：

```sh
npx skills add minzhebu0429-max/assayguard --skill assayguard
```

示例指令：**“$assayguard 帮我检查 Excel/CSV 实验数据再做统计和绘图。区分生物学重复和技术重复，检查重复孔、单位、缺失对照和配对缺失。”** 先核对数据映射，确认独立实验单位。Skill 会整理到 CSV；审计程序本身不直接读取 Excel 工作簿。

## 1 分钟上手

1. [下载仓库 ZIP](https://github.com/minzhebu0429-max/assayguard/archive/refs/heads/main.zip) 并完整解压，安装 [Python 3.11 或更新版本](https://www.python.org/downloads/)（已有则不用重复安装；Windows 安装时请启用 Python 启动器或将 Python 加入 PATH）。
2. Windows 双击 `start-windows.bat`；macOS/Linux 运行 `python3 web/serve.py`。
3. 终端会打印本机网址（通常为 http://127.0.0.1:8766）；若浏览器没有自动打开，请手动打开该网址。先点 **Load faulty sample** 体验带错误的合成实验数据；再点 **Audit data**。
4. 用真实数据时，将工作表另存为 UTF-8 CSV 或 TSV，保留原始文件。表头不标准时，使用下方列映射功能；只有确认独立实验单位后才能勾选确认框。
5. 检查报告，必要时下载 JSON 留存。工具不自动删数据、填补缺失值、换算单位、做显著性检验；即使报告通过也不能替代实验设计与统计审查。

若提示 8766 端口被占用，请关闭先前的 AssayGuard 窗口；或在解压后的项目文件夹打开命令提示符（Windows），运行 `start-windows.bat --port 8767`；macOS/Linux 运行 `python3 web/serve.py --port 8767`。按终端打印的实际网址打开浏览器，使用期间保留终端窗口，结束后按 Ctrl-C 停止服务。

数据仅发送给自己电脑上 127.0.0.1 的本地服务；无云上传、无需 API key。报告可能包含样本 ID，请按科研数据保护要求保存，不要公开未发表数据。本地审计界面默认英文，可在顶部 Interface language 中切换简体中文。切换无需重新导入或审计，原始数据、字段名称、报告 JSON 与技术错误详情保持原文。

## 使用已有 Excel 导出的表格

无需手动改每一个表头。上传 UTF-8 CSV/TSV 后，勾选 **Map my original table to the audit schema**；选择分隔符，点 **Read source headers**，在下拉列表中明确选择每个字段对应的真实列，或录入实际确认的常量。勾选映射确认框并点 **Apply confirmed mapping**，即可下载映射后的 CSV 与追溯清单。再单独确认独立实验单位、填写实验设计，最后点击 **Audit data**。原文件不变。首次试用可直接点击 **Try guided TSV mapping (synthetic)**，载入内置[合成 TSV](examples/plate-export.tsv)与[示例映射](examples/plate-mapping.json)，自己核对并确认；工具不会自动确认独立实验单位。也可使用[命令行映射工具](docs/map-table.md)。

## 96 孔板读数矩阵：按孔位转成长表

[下载中英双语 Excel 试用模板](examples/AssayGuard-96well-pilot.xlsx)，合成示例与空白孔板/孔位映射表分开。各数据表单独另存为 UTF-8 逗号分隔 CSV；程序并不直接读取 XLSX。已实际用 LibreOffice 导出 CSV 并复现保留 8、排除 1、未规划空孔 87。仍须单独确认独立实验单位。

[标准 96 孔 CSV/TSV 转换工具](docs/map-plate96.md)及[完整合成矩阵](examples/plate96-matrix.csv)、[孔位映射示例](examples/plate96-map.csv)已提供。明确实际孔位对应的样本、组别和技术重复；每个非空孔必须映射或说明排除理由，保留原始测量值与 96 孔追溯。转表后再审计，绝不把每孔默认当成一个独立样本。本地浏览器已提供独立的96孔板转换面板：选取矩阵和孔映射文件，确认三个实验标识及映射，转换后核查完整清单，再将下载的长表 CSV 手动载入上方审计区。该功能不自动确认独立实验单位；也保留命令行入口。

## CLI / 智能助手

- `python skills/assayguard/scripts/audit.py examples/problem.csv --spec examples/design.json`
- `python -m unittest discover -s tests -v`
- Codex Agent Skill 在 `skills/assayguard`。

如实际设计要求每一批实验同时有各组或对照，可勾选按实验批次核对组别；参见[合成案例](docs/batch-confounding.md)。未确认这样的设计不要勾选。

## 可选：按独立采集计划逐项核对

[采集身份覆盖检查](docs/check-plan.md)适用于已经独立确认完整采集清单的实验。即使总行数、组别人数及技术重复次数一致，也可识别整批漏记录或样本身份被替换。独立命令行工具只核对身份和组别，不替代原审计、不补值、不改变数据；不能从待核对的实测表反推出计划。

## 七个合成实验设计案例

[同一张表，为什么审计结果不同？](docs/synthetic-challenge.md#中文摘要) 七个可复现场景区分技术重复、未确认的独立实验单位、同一样本跨时点测量和配对缺失；展示相同原始数据在不同明确设计约束下的实际结果，不代表真实科研数据准确率。

## 真实公开数据案例

[吲哚美辛药动学示例](docs/indomethacin-case-study.md)：6 名受试者、11 个采样时间点、66 条测量记录，并不是 66 个独立样本。实际运行显示原始映射表通过结构检查，而人为追加一条重复记录后被拦截，候选样本数仍为每时间点 6。代码及出处公开，原始数据需自行获取，不再分发。

[细胞活力案例](docs/cell-viability-case-study.md)：公开 CC0 数据集在 24 小时共 31 条测量记录，16 个候选培养实验单位（每个 pH 组 4 个）。常规审计提示技术重复不均衡；显式要求两次重复时，精确定位仅记录一次测量的培养单位；单独标注的人工重复记录被拦截，候选 n 不增加。不推断缺失原因、不评价原论文科学结论，复现代码及公开数据出处见案例。

项目是初期原型，欢迎通过[双语反馈表单](https://github.com/minzhebu0429-max/assayguard/issues/new/choose)提交合成失败用例、复现步骤和改进建议；不要公开真实患者、实验室或未发表科研数据。
