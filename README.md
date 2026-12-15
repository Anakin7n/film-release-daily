# Film Release Daily

电影发行日报工作台，支持猫眼专业版取数、分时场次截图识别、发行动作勾选和 Word 导出。双击应用后，可在默认浏览器里编辑映前或映后日报。

## 下载

| 平台 | 下载 |
| --- | --- |
| Windows x64 | [Windows EXE](https://github.com/Anakin7n/film-release-daily/releases/latest/download/Film-Release-Daily-Windows-x64.exe) |
| macOS 14 或以上，Apple 芯片（M 系列） | [Apple 芯片版](https://github.com/Anakin7n/film-release-daily/releases/latest/download/Film-Release-Daily-macOS-Apple-Silicon.zip) |
| macOS 14 或以上，Intel 芯片 | [Intel 版](https://github.com/Anakin7n/film-release-daily/releases/latest/download/Film-Release-Daily-macOS-Intel.zip) |

Windows 上双击 EXE。Mac 上解压后双击「发行日报.app」，可在「关于本机」查看芯片类型。Mac 包经过交叉打包和完整性校验，目前待真机验证。应用尚未做 Apple 公证，首次打开时可能需要系统确认。[Apple 的说明](https://support.apple.com/zh-cn/102445)

## 使用

1. 选择「映前」或「映后」，填写片名和日报日期，并为每张数据卡选择放映日期。
2. 点击「获取猫眼数据」，再勾选本期要写进日报的指标。网页数据缺项时可以手填。截止时间用于日报文案，自动取数以查询时猫眼公开的数据为准。
3. 在「分时开场 → 截图识别」上传、拖入或粘贴 JPG 或 PNG。可输入特殊场徽标名称筛选对应行。日期可从截图读取，也可手动补选。核对后写入日报。
4. 在发行动作里勾选今日和明日的工作，按需新增或调序。完成后复制日报，或下载 Word。

截图识别在本机运行，草稿保存在当前浏览器。Windows 版使用 Edge 或 Chrome 读取票房榜，截图识别使用 Windows 本机文字识别。关闭最后一个日报标签页，或点击右上角「退出程序」，可结束本地服务。

## 从源码打包

Windows 上安装 Python，再在项目目录的 PowerShell 中执行打包命令。

```powershell
.\build.ps1
```

macOS 包支持交叉打包。打包机需要 Python 和 Go。

```sh
python -m pip install requests
python build-macos.py
```

安装包输出到 `dist/`。

## 许可证

[MIT License](LICENSE)
